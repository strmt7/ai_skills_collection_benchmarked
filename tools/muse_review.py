"""Compare one isolated Muse review of identical drafts with and without a frozen repair guide."""

from __future__ import annotations

import argparse
import tarfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import _muse_draft_feedback as feedback
import _muse_examples as examples
import _muse_lookup_evidence as evidence
import capture_muse_submissions as submissions
import muse_installed as study
import muse_repair as repair
from _muse_installed import REVIEW, Repair
from _muse_pair import ARMS, encode, options, pinned, read_model, save, sha256
from _native_benchmark_runtime import write_json
from _swebench_controls import export_sources
from _swebench_editor import select, sources
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path
from report_muse_installed import PLANS

INPUTS = "c58d04971a1bb22dd139ebf4412fe853a8d16264bdfd0e2e51fd6f059b96a2c4"
DIRECTORY = study.PROTOCOL.parent.parent / "muse-review"
MODULES = (
    *study.MODULES,
    "muse_review",
    "_muse_draft_feedback",
    "_muse_examples",
    "qualify_muse_feedback",
    "capture_muse_submissions",
    "_muse_lookup_evidence",
    "_native_benchmark_runtime",
)


@dataclass(frozen=True)
class Case:
    task: Repair
    history: tuple[bytes, bytes]
    order: tuple[str, str]
    request: bytes


def behavior(check: examples.Check, baseline: bytes, draft: bytes) -> str:
    """Summarize observed behavior without copying test output or the reference implementation."""
    lines = ["Public issue checks on your draft. These cover only the listed examples."]
    original = examples.inspect(baseline, check)
    changed = examples.inspect(draft, check)
    for i, (case, before, after) in enumerate(zip(check.examples, original, changed, strict=True), 1):
        bug = case.reported is not None
        if before["outcome"] != ("reported" if bug else "expected"):
            raise ValueError("Unverified baseline")
        label = f"Reported example {i}" if bug else "Neighboring case"
        result = {
            "reported": "same reported failure",
            "expected": "matched expected output",
            "other": "different unexpected output",
            "incomplete": "execution incomplete",
        }[str(after["outcome"])]
        lines.append(f"{label} | {result}")
    return "\n".join(lines)


def insert(request: bytes, report: str) -> bytes:
    payload = strict_json(request)
    (message,) = payload["messages"]
    text = message["content"]
    if message["role"] != "user" or not text.endswith(REVIEW):
        raise ValueError("Unexpected review request")
    message["content"] = text.removesuffix(REVIEW) + report + "\n\n" + REVIEW
    return encode(payload)


def prepare(task: Repair, row: dict[str, Any], data: dict[str, bytes]) -> Case:
    """Use only the original unguided navigation and draft. Never read a previous review."""
    history = (data["navigation"], data["draft"])
    base = task.request("default", list(history))
    if sha256(base) != row["base_review_sha256"]:
        raise ValueError("Changed original request")
    _, shown, _ = task.context("default", history[0])
    draft, _ = feedback.prepare(history[1], task.files, shown)
    if draft is None or draft.record() != row["draft"]:
        raise ValueError("Changed draft")
    tested, _ = feedback.review_request(base, draft, data["project_unchanged"], data["project_edited"])
    report = behavior(examples.project(task.issue), data["public_unchanged"], data["public_edited"])
    order = ("default", "collection") if row["first"] == "default" else ("collection", "default")
    return Case(task, history, order, insert(tested, report))


def build(args: argparse.Namespace) -> tuple[dict[str, Any], list[bytes], dict[str, Case], dict[str, Any]]:
    rows = strict_json((DIRECTORY / "inputs.json").read_bytes())
    if sha256(encode(rows)) != INPUTS:
        raise ValueError("Changed input inventory")
    protocol, assignments, cases = study.cohort(PLANS)
    original = strict_json(pinned(study.transfer.MANIFEST, study.PRIOR))
    guide = pinned(study.transfer.GUIDE, original["guide_sha256"]).decode()
    settings = options(read_model(args.model_file))
    if list(rows) != list(protocol["plans"]):
        raise ValueError("Incomplete assignments")
    trials = {}
    schedule = []
    requests = []
    for key, row in rows.items():
        case = cases[key]
        if row["first"] != assignments[key]["first"]:
            raise ValueError("Changed order")
        issue = repair.project_issue(args.parquet, key, case["inputs"]["base_commit"], case["issue_sha256"])
        files = sources(checked_path(args.archives / (key + ".tar.gz")), case["source_sha256"])
        data = {name: pinned(args.inputs / key / name, h) for name, h in row["files"].items()}
        trials[key] = trial = prepare(Repair(issue, files, {}, settings), row, data)
        for arm in trial.order:
            body = trial.request
            if arm == "collection":
                payload = strict_json(body)
                message = payload["messages"][0]
                message["content"] = guide + "\n\n" + message["content"]
                body = encode(payload)
            requests.append(body)
            schedule.append({"position": len(requests), "task": key, "condition": arm, "request_sha256": sha256(body)})
    plan = {
        "scope": "exposed_common_draft_review",
        "inputs_sha256": INPUTS,
        "prior_protocol_sha256": PLANS,
        "guide_sha256": sha256(guide.encode()),
        "implementation": {name: sha256(Path(__file__).with_name(name + ".py").read_bytes()) for name in MODULES},
        "options": settings,
        "schedule": schedule,
        "attempts_per_review": 1,
        "primary": "submitted_and_publisher_resolved",
    }
    return plan, requests, trials, cases


def paired(trial: Case, reviews: list[bytes]) -> tuple[study.Study, list[bytes]]:
    """Reuse the original editor with two identical prefixes and one answer per condition."""
    schedule = [{"condition": arm} for arm in trial.order for _ in study.STAGES]
    answers = [reply for review in reviews for reply in (*trial.history, review)]
    return study.Study({"schedule": schedule}, trial.task), answers


def collect(
    args: argparse.Namespace, trials: dict[str, Case], cases: dict[str, Any], replies: list[bytes]
) -> dict[str, Any]:
    """Collect both submissions for every issue before interpreting any model outcome."""
    if len(replies) != 2 * len(trials):
        raise ValueError("Incomplete review inventory")
    for i, (key, trial) in enumerate(trials.items()):
        root = args.output / key
        case = cases[key]
        engine = repair.environment(root, checked_path(args.runtimes / key / "runtime.json"), case)
        base = case["inputs"]["base_commit"]
        pinned(export_sources(engine("base"), base), case["source_sha256"])
        files = trial.task.files
        shown = select(trial.task.issue, files)
        spec, controls = repair.recheck(engine, args.parquet, key, case, files, shown)
        runner, answers = paired(trial, replies[2 * i : 2 * i + 2])
        records = submissions.capture(engine, spec, base, runner, answers)
        evidence.verify_jobs(root, {k for k, v in records.items() if v["submitted"]})
        write_json(root / "capture.json", {"controls": controls, "executions": records})
    return {"captured": len(replies)}


def interpret(
    args: argparse.Namespace, trials: dict[str, Case], cases: dict[str, Any], replies: list[bytes]
) -> dict[str, Any]:
    """Recover exact candidate bytes and preserve all publisher failures and incomplete records."""
    results = {}
    for i, (key, trial) in enumerate(trials.items()):
        root = checked_path(args.output / key)
        original = evidence.read(root / "capture.json")
        records = original["executions"]
        if set(records) != set(ARMS):
            raise ValueError("Incomplete review records")
        evidence.verify_jobs(root, {k for k, v in records.items() if v["submitted"]})
        case = cases[key]
        spec, reference = study.publisher.load_task(args.parquet, key, case["inputs"])
        native = evidence.Native(spec, case, trial.task.files, reference)
        evidence.require(original["controls"], native.controls(root, trial.task.issue))
        arms = {}
        for arm, review in zip(trial.order, replies[2 * i : 2 * i + 2], strict=True):
            answer, shown, info = trial.task.submission(arm, [*trial.history, review])
            outcome, groups = native.submission(root / arm, "Muse", answer, shown, capture=records[arm])
            arms[arm] = {"kept": info["kept"], **outcome, **groups}
        results[key] = arms
    return {"results": results}


def execute(args: argparse.Namespace) -> dict[str, Any]:
    plan, requests, trials, cases = build(args)
    digest = sha256(encode(plan))
    if args.operation == "plan":
        return {"plan_sha256": digest, "schedule": plan["schedule"], "implementation": plan["implementation"]}
    if args.expect_plan != digest:
        raise ValueError("Unreviewed comparison")
    run = checked_path(args.run)
    directory = run / "paired"
    if args.operation == "freeze":
        if run.exists() or run.is_relative_to(study.publisher.ROOT):
            raise ValueError("Expected a fresh private destination outside the checkout")
        return save(plan, requests, directory)
    replies, audit = repair.serial(directory, run, plan, len(requests), lambda i, _: requests[i])
    result = {"plan_sha256": digest, "isolation": audit}
    if args.operation == "audit":
        return result
    if args.expect_records != audit["records_sha256"]:
        raise ValueError("Unreviewed results")
    if args.operation == "capture":
        if args.output.exists():
            raise ValueError("Capture already exists")
        return {**result, **collect(args, trials, cases, replies)}
    return {**result, **interpret(args, trials, cases, replies)}


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    for name in ("inputs", "archives", "model-file", "parquet"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--json", action="store_true")
    commands = parser.add_subparsers(dest="operation", required=True, parser_class=ReportParser)
    commands.add_parser("plan")
    for op in ("freeze", "audit", "capture", "score"):
        sub = commands.add_parser(op)
        sub.add_argument("--run", type=Path, required=True)
        sub.add_argument("--expect-plan", required=True)
        if op in ("capture", "score"):
            sub.add_argument("--output", type=Path, required=True)
            sub.add_argument("--expect-records", required=True)
        if op == "capture":
            sub.add_argument("--runtimes", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = execute(args)
    except (*REPORT_ERRORS, RuntimeError, AttributeError, tarfile.TarError):
        print('{"ok":false}' if args.json else "Review comparison could not be verified.")
        return 1
    print(encode({"ok": True, **result} if args.json else result).decode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
