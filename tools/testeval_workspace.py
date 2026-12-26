"""Rehearse file-based test generation on the exposed TestEval follow-up cohort."""

from __future__ import annotations

import argparse
import json
import stat
from pathlib import Path
from typing import Any

import collect_testeval_submission as collector
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _windows_appcontainer import checked_path
from grade_testeval_submission import EVIDENCE_ERRORS, TEST_SUBMISSION, load_test_snippets, sha256, snippet_module
from observe_testeval_reference import observe, replay
from validate_testeval_calibration import LIMIT, read_evidence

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


def build_parser() -> argparse.ArgumentParser:
    """Define separate preparation, public execution and offline verification commands."""
    parser = ReportParser(description=__doc__)
    modes = parser.add_subparsers(dest="action", required=True)
    for name in ("prepare", "run", "replay"):
        mode = modes.add_parser(name)
        mode.add_argument("--task-id", type=int, required=True)
        mode.add_argument("--assets", type=Path, required=True)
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
        else:
            result = check(args.task_id, args.assets, args.output, args.check)
    except (*REPORT_ERRORS, *EVIDENCE_ERRORS, RuntimeError):
        print(json.dumps({"ok": False, "error": f"TestEval workspace {args.action} failed"}))
        return 1
    print(json.dumps({"ok": True, **result}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
