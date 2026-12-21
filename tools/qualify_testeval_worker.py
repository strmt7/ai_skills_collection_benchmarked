"""Exercise the sealed TestEval development path with fixed, model-free controls."""

from __future__ import annotations

import argparse
import http.client
import json
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import collect_testeval_submission as collector
import qualify_worker_commands as commands
from _command_evidence import require, verify_case
from _native_benchmark_runtime import write_json
from _trial_collection import capture_owned
from _trial_collection_contract import process_complete
from _trial_collection_policy import default_collection_policy
from _trial_transcript import strict_json
from _worker_request_check import independent_settings
from grade_testeval_submission import grade, sha256, validate_task_plan
from qualify_trial_context import RequestIds, same_json
from qualify_worker_discovery import PROJECT, ROOT, verify_discovery
from transfer_benchmark_submission import plan_handoff, restore, seal

TASK = (
    b"Write two independent pytest snippets for Solution.numDifferentIntegers(word), which counts distinct "
    b"nonnegative decimal integers embedded in lowercase text. Leading zeros do not change a value. Save a JSON "
    b"array of strings in tests.json. Define test_numDifferentIntegers in each snippet. Solution is provided."
)
PROGRAMS = {
    "reference": "eed2a6bd93b2503733e588dee71db46a4989d7d1b5c1ce716fa66059e10308c4",
    "leading-zero": "78d06b615a3c0757d849e225c73b68baf3db03e19c467607bcf22fa78dc5c6e9",
}
CASES = {
    "detect": ("passed", "test_failed", 1),
    "weak": ("passed", "passed", 0),
    "xpass": ("pytest_unexpected_pass", "pytest_unexpected_pass", None),
    "incorrect": ("test_failed", "passed", None),
    "omitted": ("pytest_snippet_mismatch", "reference_inventory_unavailable", None),
    "timeout": ("passed", "timed_out", 0),
}


def fixture(name: str) -> bytes:
    """Build two snippets for the specified assertion or execution control."""
    first = (
        "def test_numDifferentIntegers():\n    solution = Solution()\n    assert solution.numDifferentIntegers('1a01') "
    )
    second = (
        "def test_numDifferentIntegers():\n"
        "    solution = Solution()\n"
        "    assert solution.numDifferentIntegers('3x02') == 2\n"
    )
    first += {
        "detect": "== 1",
        "weak": "> 0",
        "xpass": "> 0",
        "timeout": "> 0",
        "incorrect": "== 2",
        "omitted": "== 1",
    }[name] + "\n"
    if name == "xpass":
        first = "import pytest\n@pytest.mark.xfail(strict=False, reason='control')\n" + first
    if name == "timeout":
        first += (
            "    if solution.numDifferentIntegers('1a01') != 1:\n"
            "        import time\n"
            f"        time.sleep({collector.TIMEOUT + 5})\n"
        )
    if name == "omitted":
        first += "def test_only_zero():\n    assert Solution().numDifferentIntegers('0a00') == 1\n"
        second = "def helper(): pass\n"
    return json.dumps([first, second]).encode() + b"\n"


def assignment(baseline: bytes) -> dict[str, Any]:
    source = collector.load_profile()[2]["publisher"]
    task = {
        "schema_version": 2,
        "task_id": 1805,
        "baseline_manifest_sha256": sha256(baseline),
        "programs": PROGRAMS,
        "publisher": {
            "commit_sha": source["commit"],
            "dataset_sha256": source["dataset_sha256"],
            "evaluator_sha256": source["evaluator_sha256"],
        },
    }
    validate_task_plan(task)
    return task


def capture(directory: Path, label: str, files: dict[str, bytes]) -> bytes:
    """Collect only the reviewed bytes after their worker has stopped."""
    log = directory / label
    with TemporaryDirectory() as temp:
        workspace = Path(temp)
        for name, data in files.items():
            (workspace / name).write_bytes(data)
        record = capture_owned(
            workspace, directory / "handoff" / label, log, Path(sys.executable), default_collection_policy()
        )
    require(record["status"] == "collected", "Incomplete workspace capture")
    raw = (log / "stdout.native").read_bytes()
    (directory / "handoff" / (label + ".collection.json")).write_bytes(raw)
    return raw


def submission(directory: Path, reply: bytes, seen: RequestIds) -> tuple[dict[str, Any], bytes]:
    raw, receipt = commands.read_capture(directory)
    lines = raw.splitlines()
    inventory = {**receipt["inputs"], "task.txt": sha256(TASK), "reply.json": sha256(reply)}
    try:
        require(strict_json(lines[0]) == inventory, "Unexpected subject inputs")
        verify_discovery(b"\n".join(lines[1:-2]), None)
        settings, messages = verify_case(
            strict_json(lines[-2]),
            0,
            seen,
            command="pwd && cp /tmp/benchmark-inputs/reply.json tests.json && sha256sum tests.json",
            prompt=TASK.decode(),
            direct_output=f"{PROJECT}\n{sha256(TASK)}  task.txt\n",
            output=f"{PROJECT}\n{sha256(reply)}  tests.json\n",
        )
        returned = strict_json(lines[-1])
        require(returned == {"task.txt": TASK.decode(), "tests.json": reply.decode()}, "Submission bytes changed")
    except (AttributeError, IndexError, KeyError, TypeError) as error:
        raise ValueError("Malformed TestEval command evidence") from error
    installation, normalized = independent_settings(settings)
    context = json.dumps([normalized, messages], sort_keys=True, allow_nan=False).encode()
    return {
        **receipt,
        "inputs": inventory,
        "context_sha256": sha256(context),
        "installation_sha256": sha256(installation.encode()),
    }, returned["tests.json"].encode()


def prepare_defect(directory: Path, reference: bytes) -> None:
    """Derive only the prevalidated variant from the pinned public program."""
    variant = reference.replace(b"return s[index:]", b"return s", 1)
    require(
        sha256(reference) == PROGRAMS["reference"] and sha256(variant) == PROGRAMS["leading-zero"],
        "Development reference or defect changed",
    )
    directory.mkdir()
    (directory / "leading-zero.py").write_bytes(variant)


def run_case(directory: Path, reply: bytes, assets: Path, runtime: Path, archive: Path | None) -> None:
    handoff = directory / "handoff"
    handoff.mkdir(parents=True)
    before = capture(directory, "baseline", {"task.txt": TASK})
    task = assignment(before)
    _, profile, selection = collector.load_profile()
    program, _ = collector.publisher_inputs(profile, selection, task, assets)
    defects = directory / "defects"
    prepare_defect(defects, program["code"].encode())
    plan = directory / "task-plan.json"
    write_json(plan, task)
    commands.measure(directory / "subject", runtime, archive, submission=(TASK, reply))
    _, delivered = submission(directory / "subject", reply, set())
    after = capture(directory, "submission", {"task.txt": TASK, "tests.json": delivered})
    receipt = seal(plan_handoff(before, after), handoff / "submission", handoff / "submission.tar")
    collector.collect_handoff(plan, handoff, receipt["archive_sha256"], defects, assets, runtime, directory / "grader")


def check_grade(name: str, result: dict[str, Any]) -> None:
    reference = result["reference"]
    observed = (reference["status"], result["defects"]["leading-zero"]["status"], result["sensitivity"]["detected"])
    require(
        result["native_test_eval"]["status"] == "measured" and same_json(observed, CASES[name]),
        f"Unexpected development grade for {name}",
    )
    require(
        collector.grade_complete(result) == (name not in {"omitted", "xpass", "timeout"}),
        "Incorrect measurement completeness",
    )
    if name == "timeout":
        require(
            same_json(result["sensitivity"], {"planned": 1, "detected": 0, "survived": 0, "inconclusive": 1})
            and same_json(
                result["defects"]["leading-zero"], {"status": "timed_out", "exit_code": None, "counts": None}
            ),
            "An interrupted defect must remain inconclusive",
        )
    if name == "xpass":
        for variant in (reference, result["defects"]["leading-zero"]):
            require(
                same_json(variant["counts"].get("non_strict_xpasses"), 1)
                and same_json(variant["counts"]["passed"], 2)
                and same_json(variant["exit_code"], 0),
                "Expected one non-strict unexpected pass among two native passes",
            )
    if name == "omitted":
        require(
            reference["missing_snippets"] == [2] and reference["counts"]["passed"] == 2,
            "Missing snippet mistaken for a full suite",
        )


def verified_collection(directory: Path, label: str) -> bytes:
    log = directory / label
    raw = (log / "stdout.native").read_bytes()
    size = len(raw) + (log / "stderr.native").stat().st_size
    process = strict_json((log / "process.json").read_bytes())
    require(
        process_complete(process, default_collection_policy(), size)
        and raw == (directory / "handoff" / (label + ".collection.json")).read_bytes(),
        "Collection process or handoff differs",
    )
    return raw


def check_processes(records: list[dict[str, Any]], identities: list[str], result: dict[str, Any]) -> None:
    """Match each grader execution to its own lease, deadline and reported outcome."""
    runs = [row for row in records if row["argv"][-1:] in (["publisher"], ["pytest"])]
    outcomes = [result["native_test_eval"], result["reference"], result["defects"]["leading-zero"]]
    require(len(runs) == len(outcomes) == len(identities), "Missing or duplicate grader execution")
    for index, (row, identity, outcome) in enumerate(zip(runs, identities, outcomes, strict=True)):
        mode = "publisher" if index == 0 else "pytest"
        deadline = collector.PUBLISHER_TIMEOUT if index == 0 else collector.TIMEOUT
        command = [
            "container",
            "exec",
            "--user=65534:65534",
            identity,
            collector.PYTHON,
            "-I",
            "-B",
            "-c",
            collector.EXECUTE,
            mode,
        ]
        process = row["process"]
        timeout = outcome["status"] == "timed_out"
        require(
            row["argv"][-len(command) :] == command
            and process["wall_time_limit_seconds"] == deadline
            and process["termination_reason"] == ("timeout" if timeout else None)
            and same_json(process["exit_code"], 124 if timeout else outcome["exit_code"])
            and same_json(process["job_active_processes_after_cleanup"], 0)
            and all(process[key] is True for key in ("windows_job", "assigned_before_resume", "kill_on_close")),
            "Grader execution differs from the lease, deadline, outcome or cleanup",
        )


def check_case(directory: Path, name: str, seen: RequestIds, leases: set[str]) -> dict[str, Any]:
    subject, delivered = submission(directory / "subject", fixture(name), seen)
    grader = directory / "grader"
    handoff = directory / "handoff"
    stages = [
        directory / "subject/stage.json",
        *(grader / (label + ".lease.json") for label in ("publisher", "pytest-reference", "pytest-leading-zero")),
    ]
    identities = []
    for path in stages:
        stage = strict_json(path.read_bytes())
        identity = stage["container_id"]
        require(
            stage["stage"] == "closed" and identity not in leases and collector.is_digest(identity),
            "Missing or reused worker lease",
        )
        leases.add(identity)
        identities.append(identity)
    before = verified_collection(directory, "baseline")
    after = verified_collection(directory, "submission")
    transfer = plan_handoff(before, after)
    archive = handoff / "submission.tar"
    digest = sha256(archive.read_bytes())
    with TemporaryDirectory() as temp:
        rebuilt = Path(temp) / "restored"
        receipt = restore(transfer, handoff / "baseline", archive, digest, rebuilt)
        require(
            set(rebuilt.iterdir()) == {rebuilt / "task.txt", rebuilt / "tests.json"}
            and (rebuilt / "task.txt").read_bytes() == TASK
            and (rebuilt / "tests.json").read_bytes() == delivered,
            "Restored submission differs",
        )
    task = (directory / "task-plan.json").read_bytes()
    require(
        same_json(strict_json(task), assignment(before))
        and (grader / "task-plan.json").read_bytes() == task
        and same_json(strict_json((grader / "handoff.json").read_bytes()), receipt)
        and (grader / "tests.json").read_bytes() == delivered
        and (grader / "native-profile.json").read_bytes() == collector.load_profile()[0]
        and (grader / "collector.py.txt").read_bytes() == Path(collector.__file__).read_bytes(),
        "Grader inputs differ from the sealed submission",
    )
    result = grade((grader / "plan.json").read_bytes(), grader / "capture.json", require_plugin=True)
    require(
        same_json(strict_json((grader / "grade.json").read_bytes()), {"ok": True, "result": result}),
        "Stored grade differs from the native reports",
    )
    check_grade(name, result)
    raw = (grader / "client/processes.json").read_bytes()
    check_processes(strict_json(raw), identities[1:], result)
    return {
        "processes_sha256": sha256(raw),
        "subject": subject,
        "grade": result,
        "leases_sha256": [sha256(path.read_bytes()) for path in stages],
    }


def check_comparability(controls: dict[str, Any]) -> None:
    """Compare assertion strength only where the same code and cases ran."""
    baseline = controls["detect"]["grade"]
    for name in ("weak", "incorrect"):
        current = controls[name]["grade"]
        require(
            same_json(current["native_test_eval"], baseline["native_test_eval"])
            and same_json(current["reference_pytest_cases"], baseline["reference_pytest_cases"]),
            f"Publisher metrics or reference cases changed in {name}",
        )


def reconcile(output: Path) -> dict[str, Any]:
    sessions: RequestIds = set()
    leases: set[str] = set()
    controls = {name: check_case(output / name, name, sessions, leases) for name in CASES}
    require(
        len({case["grade"]["task_plan_sha256"] for case in controls.values()}) == 1,
        "Controls did not use the same frozen assignment",
    )
    require(
        len({case["subject"]["installation_sha256"] for case in controls.values()}) == len(CASES)
        and len({case["subject"]["context_sha256"] for case in controls.values()}) == 1,
        "Expected independent clients and equivalent initial requests",
    )
    check_comparability(controls)
    return {
        "scope": "testeval_scripted_handoff",
        "ok": True,
        "task_id": 1805,
        "model_inferences": 0,
        "complete_trial_boundary_qualified": False,
        "closed_leases": len(leases),
        "controls": controls,
        "source_sha256": {
            file: sha256(Path(__file__).with_name(file).read_bytes())
            for file in (
                Path(__file__).name,
                "qualify_worker_commands.py",
                "collect_testeval_submission.py",
                "grade_testeval_submission.py",
                "_trial_collection.py",
                "_trial_collection_contract.py",
                "_trial_collection_policy.py",
                "_native_grader_dependencies.py",
                "_native_benchmark_runtime.py",
                "_windows_trial_process.py",
                "transfer_benchmark_submission.py",
                "validate_testeval_calibration.py",
            )
        },
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path, help="New directory under .venv")
    mode.add_argument("--check", type=Path, help="Regrade local evidence without starting containers")
    for option in ("assets", "runtime", "client-archive"):
        parser.add_argument("--" + option, type=Path)
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.check and any((args.assets, args.runtime, args.client_archive)):
        parser.error("--check uses the existing capture alone")
    if args.output and not all((args.assets, args.runtime)):
        parser.error("--output requires --runtime and --assets")
    try:
        if args.output:
            output = args.output.resolve()
            require(
                output.is_relative_to(ROOT / ".venv") and not output.exists(), "Use a new output directory under .venv"
            )
            output.mkdir(parents=True)
            for name in CASES:
                run_case(output / name, fixture(name), args.assets, args.runtime, args.client_archive)
        result = reconcile(args.check or args.output)
        if args.check:
            require(
                same_json(result, strict_json((args.check / "result.json").read_bytes())),
                "Stored qualification differs",
            )
        else:
            write_json(args.output / "result.json", result)
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        RuntimeError,
        tarfile.TarError,
        http.client.HTTPException,
    ) as error:
        print(json.dumps({"ok": False, "error": str(error)}) if args.json else str(error))
        return 1
    print(
        json.dumps(result, indent=2)
        if args.json
        else f"Verified {len(result['controls'])} scripted TestEval submissions"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
