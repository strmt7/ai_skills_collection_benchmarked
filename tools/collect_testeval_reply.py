"""Send an exact native final message to the sealed public TestEval grader."""

from __future__ import annotations

import argparse
import json
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from _native_benchmark_runtime import write_json
from _testeval_subject import prepare_subject, stopped_execution
from _trial_collection import capture_owned
from _trial_transcript import parse_events
from _windows_appcontainer import checked_path
from collect_testeval_submission import (
    ROOT,
    capture_directory,
    collect_handoff,
    grade_complete,
    object_from,
    read_asset,
)
from grade_testeval_submission import TEST_SUBMISSION, load_test_snippets, sha256
from transfer_benchmark_submission import plan_handoff, seal
from validate_testeval_calibration import read_evidence

TRANSCRIPT_LIMIT = 8 * 1024**2


def observe_completed_reply(
    execution: Path, prompt_sha256: str, *, turn_output_budget: int | None = None
) -> tuple[bytes | None, dict[str, Any]]:
    """Inspect an owned completed turn and verify any final message export.

    Parameters
    ----------
    execution : Path
        Directory with the native process receipt, request, transcript and export.
    prompt_sha256 : str
        Frozen SHA-256 digest of the request bytes.
    turn_output_budget : int or None
        Optional positive output token budget for the usage observation.

    Returns
    -------
    tuple
        Verified message bytes if delivered, and the turn and delivery evidence.
    """
    if turn_output_budget is not None and (type(turn_output_budget) is not int or turn_output_budget < 1):
        raise ValueError("The declared turn output budget must be a positive token count")
    process = read_evidence(execution / "process.json")
    if not stopped_execution(object_from(process)):
        raise ValueError("The owned native subject did not finish successfully")
    if sha256(read_evidence(execution / "input.native")) != prompt_sha256:
        raise ValueError("The native request differs from the frozen prompt")

    with checked_path(execution / "transcript.jsonl").open("rb") as stream:
        transcript = stream.read(TRANSCRIPT_LIMIT + 1)
    if len(transcript) > TRANSCRIPT_LIMIT:
        raise ValueError("The native transcript exceeds the TestEval limit")
    events = parse_events(transcript)
    types = [event["type"] for event in events]
    if (
        types.count("thread.started") != 1
        or types.count("turn.started") != 1
        or types.count("turn.completed") != 1
        or types[0] != "thread.started"
        or types[-1] != "turn.completed"
        or "turn.failed" in types
    ):
        raise ValueError("One complete native client turn is required")
    evidence: dict[str, Any] = {
        "delivery": "native_final_message",
        "native_process_sha256": sha256(process),
        "native_transcript_sha256": sha256(transcript),
        "prompt_sha256": prompt_sha256,
        "usage": events[-1].get("usage"),
        "reply_status": "missing",
    }
    thread = events[0].get("thread_id")
    if isinstance(thread, str) and thread and thread == thread.strip():
        evidence["native_thread_sha256"] = sha256(thread.encode("utf-8"))
    if turn_output_budget is not None:
        evidence["turn_output_budget"] = turn_output_budget
        usage = evidence["usage"]
        evidence["budget_status"] = (
            "usage_unavailable" if usage is None else budget_status(usage["output_tokens"], turn_output_budget)
        )

    items = [
        event["item"] for event in events[types.index("turn.started") + 1 : -1] if event["type"] == "item.completed"
    ]
    reply = items[-1] if items else {}
    identifier, message = reply.get("id"), reply.get("text")
    if reply.get("type") != "agent_message":
        return None, evidence
    if (
        not isinstance(identifier, str)
        or not identifier
        or sum(item.get("id") == identifier for item in items) != 1
        or not isinstance(message, str)
        or not message.strip()
    ):
        evidence["reply_status"] = "invalid_message"
        return None, evidence
    exported = read_evidence(execution / "last-message.native")
    if exported != message.encode("utf-8"):
        raise ValueError("The native last-message export differs from the completed transcript")
    evidence.update(reply_status="verified", message_item_id=identifier, message_sha256=sha256(exported))
    return exported, evidence


def budget_status(observed: int, declared: int) -> str:
    """Compare observed and declared output token counts.

    Parameters
    ----------
    observed : int
        Output tokens reported by the native turn.
    declared : int
        Scheduled maximum output tokens.

    Returns
    -------
    str
        Below-budget, at-budget or above-budget status label.
    """
    if observed < declared:
        return "below_budget"
    return "at_budget" if observed == declared else "above_budget"


def extract_reply(execution: Path, prompt_sha256: str) -> tuple[bytes, dict[str, Any]]:
    """Require a verified final message before sealing and grading.

    Parameters
    ----------
    execution : Path
        Completed native execution directory.
    prompt_sha256 : str
        Frozen SHA-256 digest of the request bytes.

    Returns
    -------
    tuple
        Exact message bytes and the delivery evidence.

    Raises
    ------
    ValueError
        If the turn cannot be verified or has no final assistant message.
    """
    exported, evidence = observe_completed_reply(execution, prompt_sha256)
    if exported is None:
        raise ValueError("The completed native turn has no final assistant message")
    return exported, evidence


def collect_reply(
    plan: Path,
    baseline: Path,
    execution: Path,
    prompt_sha256: str,
    defects: Path,
    assets: Path,
    runtime: Path,
    output: Path,
) -> dict[str, Any]:
    """Seal and grade the exact final message as one publisher test string.

    Parameters
    ----------
    plan : Path
        Frozen TestEval task plan.
    baseline : Path
        Sealed starting workspace for the task.
    execution : Path
        Owned directory holding the completed native client records.
    prompt_sha256 : str
        Frozen SHA-256 digest of the native request.
    defects : Path
        Directory of prepared defect programs.
    assets : Path
        Directory of frozen evaluator inputs and wheels.
    runtime : Path
        Admitted runtime declaration.
    output : Path
        New controller-owned directory under the checkout's ignored state.

    Returns
    -------
    dict
        Publisher and independent grades with the observed stage outcomes.
    """
    execution, output = checked_path(execution), checked_path(output)
    if not execution.is_relative_to(ROOT / ".venv") or output.is_relative_to(execution):
        raise ValueError("Native execution and grading evidence require disjoint controller-owned paths")
    reply, evidence = extract_reply(execution, prompt_sha256)
    return grade_export(plan, baseline, reply, evidence, defects, assets, runtime, output)


def grade_export(
    plan: Path,
    baseline: Path,
    reply: bytes,
    evidence: dict[str, Any],
    defects: Path,
    assets: Path,
    runtime: Path,
    output: Path,
    *,
    followup: bool = False,
) -> dict[str, Any]:
    """Seal and grade one exact, independently verified UTF-8 reply.

    The controller must qualify the transport and bind the reply to its
    request first. This operation neither launches nor attests a subject.
    """
    output = capture_directory(checked_path(output))
    if evidence.get("message_sha256") != sha256(reply):
        raise ValueError("The reply differs from its recorded message digest")
    if any(output.is_relative_to(checked_path(path)) for path in (plan, baseline, defects, assets, runtime)):
        raise ValueError("Grading evidence must be separate from the frozen inputs")
    snippet = reply.decode("utf-8")
    tests = (json.dumps([snippet], ensure_ascii=False) + "\n").encode("utf-8")
    load_test_snippets(tests)
    output.mkdir(parents=True)
    write_json(output / "reply-evidence.json", evidence)

    with TemporaryDirectory(prefix="testeval-reply-") as temporary:
        workspace = Path(temporary) / "envelope"
        prepared = prepare_subject(plan, baseline, workspace, output / "envelope", Path(sys.executable))
        (workspace / TEST_SUBMISSION).write_bytes(tests)
        captured, observation = output / "captured-envelope", output / "envelope-collection"
        initial = plan_handoff(prepared.baseline_bytes, prepared.baseline_bytes)
        report = capture_owned(workspace, captured, observation, prepared.python, initial.baseline["policy"])
        if report["status"] != "collected":
            raise ValueError("The native collector could not attest the reply envelope")

    submission = read_asset(observation / "stdout.native")
    transfer = plan_handoff(prepared.baseline_bytes, submission)
    (prepared.handoff / "submission.collection.json").write_bytes(submission)
    archive = seal(transfer, captured, prepared.handoff / "submission.tar")
    if read_asset(captured / TEST_SUBMISSION) != tests:
        raise ValueError("The sealed reply envelope differs from the verified export")
    write_json(output / "delivery.json", {**evidence, "archive_sha256": archive["archive_sha256"]})
    return collect_handoff(
        prepared.task_plan,
        prepared.handoff,
        archive["archive_sha256"],
        defects,
        assets,
        runtime,
        output / "grade",
        followup=followup,
    )


def build_parser() -> argparse.ArgumentParser:
    """Define arguments for grading one final native message.

    Returns
    -------
    argparse.ArgumentParser
        Configured parser with the required controller paths and request digest.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True, help="Frozen TestEval task plan")
    parser.add_argument("--baseline", type=Path, required=True, help="Sealed starting workspace")
    parser.add_argument("--execution", type=Path, required=True, help="Owned native CLI execution records")
    parser.add_argument("--prompt-sha256", required=True, help="Frozen request digest")
    parser.add_argument("--defects", type=Path, required=True)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Print the grading result and indicate whether all stages were measured.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments. None reads the process argument list.

    Returns
    -------
    int
        Zero when all planned stages completed. One for incomplete grading or a
        collection error. The JSON result distinguishes these outcomes.
    """
    args = build_parser().parse_args(argv)
    try:
        result = collect_reply(
            args.plan,
            args.baseline,
            args.execution,
            args.prompt_sha256,
            args.defects,
            args.assets,
            args.runtime,
            args.output,
        )
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, tarfile.TarError) as error:
        print(json.dumps({"ok": False, "error": str(error)}))
        return 1
    print(json.dumps({"ok": True, "result": result}))
    return 0 if grade_complete(result) else 1


if __name__ == "__main__":
    raise SystemExit(main())
