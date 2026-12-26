"""Rehearse file-based test generation on the exposed TestEval follow-up cohort."""

from __future__ import annotations

import argparse
import json
import stat
from collections import Counter
from pathlib import Path
from typing import Any, NamedTuple

import collect_testeval_submission as collector
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _windows_appcontainer import checked_path
from grade_testeval_submission import (
    EVIDENCE_ERRORS,
    TEST_SUBMISSION,
    load_test_snippets,
    sha256,
    snippet_module,
    verify_capture,
)
from observe_testeval_reference import case_observations, observe, replay
from validate_testeval_calibration import LIMIT, PytestCase, pytest_case_report, read_evidence

MODULE = snippet_module(1) + ".py"


def public_files(task_id: int, assets: Path) -> dict[str, bytes]:
    """Expose one verified component and the publisher's test entry point."""
    _, profile, selection = collector.load_profile(followup=True)
    task = collector.reference_task(profile, selection, task_id, assets)
    method = task["func_name"]
    if not method.isidentifier():
        raise ValueError("Invalid public method")
    request = (
        f"Read under_test.py. Write def test_{method}(): in {MODULE}.\n"
        f"Keep the supplied import. Use solution = Solution() and call solution.{method} in the test.\n"
        "Check the behavior with assertions. Edit only this test file. Leave the final test in place.\n"
        f"Test command in the isolated worker: python -B -m pytest -q -p no:cacheprovider {MODULE}\n"
    )
    return {"under_test.py": task["code"].encode(), "task.txt": request.encode()}


def workspace_path(workspace: Path, assets: Path) -> Path:
    """Keep the worker outside the controller checkout and frozen assets."""
    folder = checked_path(workspace)
    if folder.is_relative_to(collector.ROOT) or folder.is_relative_to(checked_path(assets)):
        raise ValueError("Use a separate worker directory")
    return folder


def prepare(task_id: int, assets: Path, workspace: Path) -> dict[str, str]:
    """Create a fresh public workspace without any evaluator or model state."""
    folder = workspace_path(workspace, assets)
    files = {**public_files(task_id, assets), MODULE: collector.TEST_PREAMBLE}
    folder.mkdir()
    for name, data in files.items():
        with (folder / name).open("xb") as stream:
            stream.write(data)
    return {name: sha256(data) for name, data in files.items()}


def read_file(path: Path) -> bytes:
    """Read only bounded, unlinked regular files after the worker has stopped."""
    info = checked_path(path).lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("Expected a single regular file")
    return read_evidence(path)


def submission(task_id: int, assets: Path, workspace: Path) -> bytes:
    """Remove only the controller's import. Preserve all submitted UTF-8 bytes."""
    folder = workspace_path(workspace, assets)
    fixed = public_files(task_id, assets)
    expected = {*fixed, MODULE}
    for path in folder.iterdir():
        if path.name not in expected:
            raise ValueError("Unexpected workspace entry")
        expected.remove(path.name)
    if expected or any(read_file(folder / name) != data for name, data in fixed.items()):
        raise ValueError("Incomplete or changed public workspace")
    module = read_file(folder / MODULE)
    if not module.startswith(collector.TEST_PREAMBLE):
        raise ValueError("Changed test import")
    body = module[len(collector.TEST_PREAMBLE) :].decode()
    tests = (json.dumps([body], ensure_ascii=False) + "\n").encode()
    if not body.strip() or len(tests) > LIMIT:
        raise ValueError("Empty or oversized submission")
    return tests


def run(task_id: int, assets: Path, workspace: Path, runtime: Path, output: Path) -> dict[str, Any]:
    """Save one attempt in private state and execute only its public reference stage."""
    output = collector.capture_directory(checked_path(output))
    if any(output.is_relative_to(checked_path(path)) for path in (assets, runtime)):
        raise ValueError("Keep observations separate from frozen inputs")
    tests = submission(task_id, assets, workspace)
    output.mkdir(parents=True)
    path = output / TEST_SUBMISSION
    path.write_bytes(tests)
    digest = sha256(tests)
    result = observe(task_id, path, digest, assets, runtime, output / "reference", followup=True)
    return {"tests_sha256": digest, **result}


def check(task_id: int, assets: Path, output: Path, digest: str) -> dict[str, Any]:
    """Reconstruct one attempt after the worker has moved on, without running code."""
    tests = read_file(checked_path(output) / TEST_SUBMISSION)
    if len(load_test_snippets(tests)) != 1:
        raise ValueError("Expected one workspace test")
    tests_digest = sha256(tests)
    result = replay(task_id, tests_digest, assets, output / "reference", digest, followup=True)
    return {"tests_sha256": tests_digest, **result}


class ReferenceTrace(NamedTuple):
    """Target-call observations exist only for the public instrumented run."""

    cases: tuple[PytestCase, ...]
    observations: tuple[str, ...]

    def public_states(self) -> dict[tuple[str, str], tuple[str, str, str]]:
        """Associate each public case with its result, pytest call and target observation."""
        return {
            case.identity: (case.outcome, case.call or "no_call", mark)
            for case, mark in zip(self.cases, self.observations, strict=True)
        }


def reference_trace(folder: Path, digest: str, *, graded: bool = False) -> ReferenceTrace:
    """Recover the ordered case outcomes from a previously verified reference capture."""
    root = checked_path(folder)
    capture = collector.object_from(collector.read_asset(checked_path(root / "capture.json"), digest))
    stage = capture["variants"]["reference"] if graded else capture["stage"]
    termination, code, xml = verify_capture(root, stage, "junit")
    if termination != "completed" or code not in (0, 1) or xml is None:
        raise ValueError("Reference case inventory unavailable")
    cases = pytest_case_report(xml, str(code).encode("ascii"), require_plugin=True)[1]
    return ReferenceTrace(cases, () if graded else case_observations(xml))


def compare_cases(before: ReferenceTrace, after: ReferenceTrace) -> dict[str, Any]:
    """Summarize revisions without disclosing case names, messages, file paths or submitted code."""
    first, last = before.public_states(), after.public_states()
    changes: Counter[str] = Counter()
    lost_passes = lost_calls = 0
    for key in first.keys() | last.keys():
        old, new = first.get(key), last.get(key)
        if old != new:
            origin = "/".join(old) if old else "absent"
            target = "/".join(new) if new else "absent"
            changes[f"{origin} -> {target}"] += 1
        if old and old[0] == "passed" and (not new or new[0] != "passed"):
            lost_passes += 1
        if old and old[2] == "observed" and (not new or new[2] != "observed"):
            lost_calls += 1
    return {
        "before": len(first),
        "after": len(last),
        "added": len(last.keys() - first.keys()),
        "removed": len(first.keys() - last.keys()),
        "reordered": [key for key in first if key in last] != [key for key in last if key in first],
        "lost_passes": lost_passes,
        "lost_observed_calls": lost_calls,
        "changes": dict(sorted(changes.items())),
    }


def compare(task_id: int, assets: Path, before: list[str], after: list[str]) -> dict[str, Any]:
    """Admit both frozen attempts for the same task before comparing their public reports."""

    def checked_attempt(pair: list[str]) -> ReferenceTrace:
        folder, digest = Path(pair[0]), pair[1]
        check(task_id, assets, folder, digest)
        return reference_trace(folder / "reference", digest)

    return compare_cases(checked_attempt(before), checked_attempt(after))


def build_parser() -> argparse.ArgumentParser:
    """Define separate preparation, public execution and offline verification commands."""
    parser = ReportParser(description=__doc__)
    modes = parser.add_subparsers(dest="action", required=True)
    for name in ("prepare", "run", "replay", "compare"):
        mode = modes.add_parser(name)
        mode.add_argument("--task-id", type=int, required=True)
        mode.add_argument("--assets", type=Path, required=True)
        if name == "compare":
            for flag in ("--before", "--after"):
                mode.add_argument(flag, nargs=2, metavar=("ATTEMPT", "CAPTURE_SHA256"), required=True)
            continue
        if name != "replay":
            mode.add_argument("--workspace", type=Path, required=True)
        if name != "prepare":
            mode.add_argument("--output", type=Path, required=True)
        if name == "run":
            mode.add_argument("--runtime", type=Path, required=True)
        if name == "replay":
            mode.add_argument("--check", required=True, help="Independently retained capture SHA-256")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Return bounded controller evidence. Never echo test content or paths."""
    args = build_parser().parse_args(argv)
    try:
        if args.action == "prepare":
            result: dict[str, Any] = {"files": prepare(args.task_id, args.assets, args.workspace)}
        elif args.action == "run":
            result = run(args.task_id, args.assets, args.workspace, args.runtime, args.output)
        elif args.action == "compare":
            result = compare(args.task_id, args.assets, args.before, args.after)
        else:
            result = check(args.task_id, args.assets, args.output, args.check)
    except (*REPORT_ERRORS, *EVIDENCE_ERRORS, RuntimeError):
        print(json.dumps({"ok": False, "error": f"TestEval workspace {args.action} failed"}))
        return 1
    print(json.dumps({"ok": True, **result}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
