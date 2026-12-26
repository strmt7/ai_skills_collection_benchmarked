"""Bind the last tested TestEval workspace to a private, sealed follow-up grade."""

from __future__ import annotations

import argparse
import json
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import collect_testeval_submission as collector
import testeval_workspace as worker
from _native_benchmark_runtime import write_json
from _trial_collection import capture_owned
from _trial_collection_policy import default_collection_policy
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _windows_appcontainer import checked_path
from grade_testeval_submission import (
    EVIDENCE_ERRORS,
    TEST_SUBMISSION,
    grade,
    is_digest,
    load_test_snippets,
    sha256,
    validate_task_plan,
)
from transfer_benchmark_submission import plan_handoff, restore, seal

OBSERVATIONS = collector.ROOT / "artifacts/research/2026-12-26/testeval-followup/observations.json"
OBSERVATIONS_SHA256 = "db7150de408b6b8dd0e5ba9796b20b72e74f02d01201de4a2e407f34b1a7d01f"


def assignment(source: bytes, assets: Path) -> dict[str, Any]:
    """Reuse only an assignment shared by all three arms of the exposed pilot."""
    task = collector.object_from(source)
    validate_task_plan(task)
    pilot = collector.object_from(collector.read_asset(OBSERVATIONS, OBSERVATIONS_SHA256))
    hashes = [row["task_plan_sha256"] for row in pilot["observations"] if row["task_id"] == task["task_id"]]
    if hashes != [sha256(source)] * 3:
        raise ValueError("Unrecognized pilot assignment")
    _, profile, selection = collector.load_profile(followup=True)
    collector.publisher_inputs(profile, selection, task, assets)
    return task


def destination(target: Path, *inputs: Path) -> Path:
    """Reserve new controller evidence outside the immutable sources."""
    target = collector.capture_directory(checked_path(target))
    if any(target.is_relative_to(checked_path(path)) for path in inputs):
        raise ValueError("Overlapping evidence and input directories")
    return target


def snapshot(folder: Path, target: Path) -> bytes:
    """Collect stopped files in an owned process and reject any omitted entries."""
    evidence = target.with_name(target.name + "-collection")
    result = capture_owned(folder, target, evidence, Path(sys.executable), default_collection_policy())
    if result["status"] != "collected" or result["excluded"] or result["directories"]:
        raise ValueError("Incomplete workspace capture")
    return worker.read_file(evidence / "stdout.native")


def check_files(folder: Path, manifest: dict[str, Any]) -> None:
    """Verify all three retained files against an admitted native inventory."""
    expected = manifest["files"]
    if set(expected) != {worker.MODULE, "task.txt", "under_test.py"}:
        raise ValueError("Unexpected TestEval file inventory")
    remaining = set(expected)
    for path in checked_path(folder).iterdir():
        if path.name not in remaining or sha256(worker.read_file(path)) != expected[path.name]["sha256"]:
            raise ValueError("Captured workspace has changed")
        remaining.remove(path.name)
    if remaining:
        raise ValueError("Captured workspace is incomplete")


def start(plan: Path, assets: Path, workspace: Path, packet: Path) -> dict[str, str]:
    """Freeze the actual public workspace before releasing it to the worker."""
    packet = destination(packet, plan, assets)
    source = worker.read_file(plan)
    task = assignment(source, assets)
    files = worker.prepare(task["task_id"], assets, workspace)
    packet.mkdir(parents=True)
    before = snapshot(workspace, packet / "baseline")
    initial = plan_handoff(before, before)
    if {name: entry["sha256"] for name, entry in initial.baseline["files"].items()} != files:
        raise ValueError("Workspace changed before its initial capture")
    (packet / "assignment.json").write_bytes(source)
    (packet / "baseline.collection.json").write_bytes(before)
    # The prompt and files have changed. Never reuse the pilot's prompt-only baseline digest.
    task["baseline_manifest_sha256"] = sha256(before)
    write_json(packet / "task-plan.json", task)
    return {"plan_sha256": sha256(worker.read_file(packet / "task-plan.json"))}


def frozen_plan(packet: Path, digest: str, assets: Path) -> tuple[bytes, dict[str, Any], bytes]:
    """Validate both the old assignment and the new, independently retained plan identity."""
    if not is_digest(digest):
        raise ValueError("Missing frozen plan identity")
    raw = collector.read_asset(checked_path(packet / "task-plan.json"), digest)
    task = assignment(worker.read_file(packet / "assignment.json"), assets)
    before = worker.read_file(packet / "baseline.collection.json")
    task["baseline_manifest_sha256"] = sha256(before)
    if collector.object_from(raw) != task:
        raise ValueError("Workspace plan differs from its assignment or initial inventory")
    check_files(packet / "baseline", plan_handoff(before, before).baseline)
    return raw, task, before


def deliver(task_id: int, assets: Path, before: bytes, tests: bytes, output: Path) -> tuple[Path, str]:
    """Rebuild the pristine baseline and add only the exact submission accepted by the v2 grader."""
    handoff = output / "handoff"
    handoff.mkdir()
    with TemporaryDirectory(prefix="testeval-delivery-") as directory:
        envelope = Path(directory) / "workspace"
        worker.prepare(task_id, assets, envelope)
        pristine = snapshot(envelope, handoff / "baseline")
        if pristine != before:
            raise ValueError("Cannot reproduce the frozen public workspace")
        (envelope / TEST_SUBMISSION).write_bytes(tests)
        after = snapshot(envelope, output / "delivery")
    (handoff / "baseline.collection.json").write_bytes(before)
    (handoff / "submission.collection.json").write_bytes(after)
    transfer = plan_handoff(before, after)
    if transfer.delta["writes"] != {TEST_SUBMISSION: {"bytes": len(tests), "sha256": sha256(tests)}}:
        raise ValueError("Sealed delivery differs from the observed submission")
    archive = seal(transfer, output / "delivery", handoff / "submission.tar")
    return handoff, archive["archive_sha256"]


def verify_final(before: bytes, tests: bytes, output: Path) -> bytes:
    """Prove that the tested module was the sole change to the captured workspace."""
    final = worker.read_file(output / "final-collection" / "stdout.native")
    transfer = plan_handoff(before, final)
    if transfer.submission["excluded"] or transfer.submission["directories"] or transfer.delta["deletes"]:
        raise ValueError("Unexpected workspace inventory")
    (snippet,) = load_test_snippets(tests)
    module = collector.TEST_PREAMBLE + snippet.encode()
    if transfer.delta["writes"] != {worker.MODULE: {"bytes": len(module), "sha256": sha256(module)}}:
        raise ValueError("Final manifest does not identify the tested module")
    check_files(output / "final", transfer.submission)
    return final


def receipt_for(
    packet: Path, plan_sha256: str, assets: Path, attempt: Path, capture_sha256: str, output: Path
) -> dict[str, Any]:
    """Reconstruct the binding from the public observation through the private grade."""
    raw, task, before = frozen_plan(packet, plan_sha256, assets)
    task_id = task["task_id"]
    public = worker.check(task_id, assets, attempt, capture_sha256)
    folder = checked_path(output / "grade")
    tests = collector.read_asset(folder / TEST_SUBMISSION, public["tests_sha256"])
    final = verify_final(before, tests, output)
    result = grade(worker.read_file(folder / "plan.json"), folder / "capture.json", require_plugin=True)
    saved = worker.read_file(folder / "grade.json")
    if (
        worker.read_file(output / "task-plan.json") != raw
        or result["task_plan_sha256"] != plan_sha256
        or collector.object_from(saved) != {"ok": True, "result": result}
    ):
        raise ValueError("Private grade did not reproduce from the admitted submission")
    archive = result["archive_sha256"]
    handoff = output / "handoff"
    if worker.read_file(handoff / "baseline.collection.json") != before:
        raise ValueError("Grader baseline differs from initial capture")
    transfer = plan_handoff(before, worker.read_file(handoff / "submission.collection.json"))
    with TemporaryDirectory(prefix="testeval-verify-") as directory:
        tree = Path(directory) / "restored"
        rebuilt = restore(transfer, handoff / "baseline", handoff / "submission.tar", archive, tree)
        if worker.read_file(tree / TEST_SUBMISSION) != tests or rebuilt != collector.object_from(
            worker.read_file(folder / "handoff.json")
        ):
            raise ValueError("Restored tests or handoff differ from grade")
    # Equal statuses and totals can conceal a substituted case or a different failing test.
    consistent = (
        public["feedback"]["status"] == result["reference"]["status"]
        and result["reference"]["counts"] is not None
        and worker.reference_trace(attempt / "reference", capture_sha256).cases
        == worker.reference_trace(folder, result["capture_sha256"], graded=True).cases
    )
    return {
        "schema_version": 1,
        "task_id": task_id,
        "plan_sha256": plan_sha256,
        "final_manifest_sha256": sha256(final),
        "public_capture_sha256": capture_sha256,
        "tests_sha256": sha256(tests),
        "archive_sha256": archive,
        "grade_sha256": sha256(saved),
        "reference_consistent": consistent,
        "complete": collector.grade_complete(result) and consistent,
    }


def verify(packet: Path, assets: Path, attempt: Path, output: Path, check: str) -> dict[str, Any]:
    """Check a separately retained receipt digest without running any submitted code."""
    if not is_digest(check):
        raise ValueError("Missing controller receipt identity")
    saved = collector.object_from(collector.read_asset(checked_path(output / "receipt.json"), check))
    result = receipt_for(packet, saved["plan_sha256"], assets, attempt, saved["public_capture_sha256"], output)
    if result != saved:
        raise ValueError("Replayed receipt differs from the original")
    return {"receipt_sha256": check, "complete": result["complete"]}


def finish(
    packet: Path,
    plan_sha256: str,
    assets: Path,
    workspace: Path,
    attempt: Path,
    capture_sha256: str,
    defects: Path,
    runtime: Path,
    output: Path,
) -> dict[str, Any]:
    """Require matching final worker, observed module and graded submission, regardless of pass or fail."""
    output = destination(output, packet, assets, attempt, defects, runtime)
    raw, task, before = frozen_plan(packet, plan_sha256, assets)
    task_id = task["task_id"]
    evidence = worker.check(task_id, assets, attempt, capture_sha256)
    tests = worker.submission(task_id, assets, workspace)
    if sha256(tests) != evidence["tests_sha256"]:
        raise ValueError("Last public run does not match the final workspace")
    output.mkdir(parents=True)
    snapshot(workspace, output / "final")
    verify_final(before, tests, output)
    (output / "task-plan.json").write_bytes(raw)
    handoff, archive = deliver(task_id, assets, before, tests, output)
    collector.collect_handoff(
        output / "task-plan.json", handoff, archive, defects, assets, runtime, output / "grade", followup=True
    )
    receipt = receipt_for(packet, plan_sha256, assets, attempt, capture_sha256, output)
    if receipt["archive_sha256"] != archive:
        raise ValueError("Unexpected graded archive")
    write_json(output / "receipt.json", receipt)
    return {"receipt_sha256": sha256(worker.read_file(output / "receipt.json")), "complete": receipt["complete"]}


def build_parser() -> argparse.ArgumentParser:
    """Separate public preparation from controller-only grading."""
    parser = ReportParser(description=__doc__)
    modes = parser.add_subparsers(dest="action", required=True)
    for name in ("start", "finish", "verify"):
        mode = modes.add_parser(name)
        for option in ("assets", "packet"):
            mode.add_argument("--" + option, type=Path, required=True)
        if name != "verify":
            mode.add_argument("--workspace", type=Path, required=True)
        if name == "start":
            mode.add_argument("--plan", type=Path, required=True, help="Original follow-up task plan")
        else:
            for option in ("attempt", "output"):
                mode.add_argument("--" + option, type=Path, required=True)
        if name == "finish":
            mode.add_argument("--defects", type=Path, required=True)
            mode.add_argument("--runtime", type=Path, required=True)
            mode.add_argument("--plan-sha256", required=True)
            mode.add_argument("--capture-sha256", required=True)
        elif name == "verify":
            mode.add_argument("--check", required=True, help="Original controller receipt SHA-256")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Print controller identities without any private outcome or worker content."""
    args = vars(build_parser().parse_args(argv))
    action = args.pop("action")
    try:
        if action == "start":
            result = start(**args)
        elif action == "finish":
            result = finish(**args)
        else:
            result = verify(**args)
    except (*REPORT_ERRORS, *EVIDENCE_ERRORS, RuntimeError, tarfile.TarError):
        print(json.dumps({"ok": False, "error": f"TestEval workspace {action} failed"}))
        return 1
    print(json.dumps({"ok": True, **result}))
    return 0 if result.get("complete", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
