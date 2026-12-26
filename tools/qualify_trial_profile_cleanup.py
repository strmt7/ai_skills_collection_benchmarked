"""Observe Windows trial profile cleanup with and without a surviving file handle."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import shutil
import sys
from contextlib import ExitStack
from pathlib import Path
from typing import Any
from unittest.mock import patch

import _trial_context as trial_context
from _trial_context import TrialContext, create_context, temporary_trial_paths
from _windows_trial_process import run_owned

HOLD_FILE = """\
import sys
import time

with open(sys.argv[1], 'rb') as fixture:
    assert fixture.read() == b'fixture'
    print('fixture opened', flush=True)
    time.sleep(60)
"""
SOURCE_PATHS = (
    ".github/workflows/appcontainer-controls.yml",
    "tools/_trial_context.py",
    "tools/_windows_appcontainer.py",
    "tools/_windows_owned_python.py",
    "tools/_windows_trial_process.py",
    "tools/qualify_trial_profile_cleanup.py",
)


def stage_profile(workspace: Path, controller: Path) -> tuple[TrialContext, Path]:
    workspace.mkdir()
    python = Path(sys.executable).resolve()
    context = create_context(controller, workspace, python, python, (python.parent,))
    fixture = Path(context.controller_environment["LOCALAPPDATA"]) / "fixture.bin"
    fixture.write_bytes(b"fixture")
    return context, fixture


def run_child(context: TrialContext, script: str, *arguments: str) -> dict[str, Any]:
    with (
        (context.workspace / "fixture.stdin").open("x+b") as stdin,
        (context.workspace / "fixture.stdout").open("x+b") as stdout,
        (context.workspace / "fixture.stderr").open("x+b") as stderr,
    ):
        result = run_owned(
            [str(context.python), "-I", "-B", "-S", "-c", script, *arguments],
            cwd=context.workspace,
            stdin=stdin,
            stdout=stdout,
            stderr=stderr,
            timeout=5,
            output_limit=4096,
            process_limit=2,
            environment=context.tool_environment,
        )
        stdout.seek(0)
        stderr.seek(0)
        result["stdout"] = stdout.read().decode("utf-8", errors="replace").strip()
        result["stderr"] = stderr.read().decode("utf-8", errors="replace").strip()
        return result


def run_exiting_child(context: TrialContext) -> dict[str, Any]:
    process = run_child(context, "print('fixture exited')")
    if (
        process["exit_code"] != 0
        or process["termination_reason"] is not None
        or process["job_active_processes_after_cleanup"] != 0
    ):
        raise RuntimeError("The job did not close normally before profile cleanup")
    return process


def observe_released_handle(observation: dict[str, Any]) -> None:
    root: Path | None = None
    try:
        with (
            ExitStack() as handles,
            patch.object(trial_context, "sleep") as retry_wait,
            temporary_trial_paths() as (workspace, controller),
        ):
            root = workspace.parent
            context, fixture = stage_profile(workspace, controller)
            handle = handles.enter_context(fixture.open("rb"))
            observation["process"] = run_exiting_child(context)

            def release(delay: float) -> None:
                if handle.closed or handle.read() != b"fixture":
                    raise RuntimeError("The expected profile handle was unavailable at the first retry")
                observation["retry_delay_seconds"] = delay
                handle.close()

            retry_wait.side_effect = release
        if retry_wait.call_count != 1 or root is None or root.exists():
            raise RuntimeError("The retry did not remove the profile after the original handle closed")
        observation["profile_removed_after_retry"] = True
    finally:
        if root is not None and root.exists():
            shutil.rmtree(root)


def is_fixture_lock(error: PermissionError, fixture: Path) -> bool:
    """Match only the held fixture, including Windows short names returned by cleanup."""
    if getattr(error, "winerror", None) != 32 or not error.filename:
        return False
    try:
        return Path(error.filename).resolve(strict=True) == fixture.resolve(strict=True)
    except OSError:
        return False


def observe(controls: dict[str, Any]) -> None:
    owned: dict[str, Any] = {}
    controls["job_owned_handle"] = owned
    with temporary_trial_paths() as (workspace, controller):
        owned_root = workspace.parent
        context, fixture = stage_profile(workspace, controller)
        process = owned["process"] = run_child(context, HOLD_FILE, str(fixture))
        if (
            process["termination_reason"] != "timeout"
            or process["job_active_processes_after_cleanup"] != 0
            or process["stdout"] != "fixture opened"
        ):
            raise RuntimeError("The job-owned fixture did not hold and release its file during timeout cleanup")
    owned["profile_removed"] = not owned_root.exists()
    if not owned["profile_removed"]:
        raise RuntimeError("The job-owned profile remained after cleanup")

    external: dict[str, Any] = {}
    controls["controller_owned_handle"] = external
    external_root: Path | None = None
    locked_file: Path | None = None
    try:
        with ExitStack() as handles:
            try:
                with temporary_trial_paths() as (workspace, controller):
                    external_root = workspace.parent
                    context, locked_file = stage_profile(workspace, controller)
                    handles.enter_context(locked_file.open("rb"))
                    external["process"] = run_exiting_child(context)
            except PermissionError as error:
                if locked_file is None or "process" not in external or not is_fixture_lock(error, locked_file):
                    raise
                external["profile_cleanup_winerror"] = 32
                external["locked_file_present"] = locked_file.is_file()
                if not external["locked_file_present"]:
                    raise RuntimeError("The open fixture did not remain after the sharing violation") from error
            else:
                raise RuntimeError("The retained handle did not block deletion of the Windows fixture")
    finally:
        if external_root is not None and external_root.exists():
            shutil.rmtree(external_root)
    external["profile_removed_after_handle_closed"] = external_root is not None and not external_root.exists()
    if not external["profile_removed_after_handle_closed"]:
        raise RuntimeError("The controller-owned profile remained after its handle was closed")
    recovered: dict[str, Any] = {}
    controls["transient_controller_owned_handle"] = recovered
    observe_released_handle(recovered)


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser without running the command.

    Returns
    -------
    argparse.ArgumentParser
        A fresh parser for ``qualify_trial_profile_cleanup.py``.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if sys.platform != "win32" or not re.fullmatch(r"[a-f0-9]{40}", args.revision):
        parser.error("The control requires native Windows and a full lowercase Git revision")

    root = Path(__file__).resolve().parents[1]
    report: dict[str, Any] = {
        "schema_version": 1,
        "revision": args.revision,
        "python_version": platform.python_version(),
        "windows_version": platform.version(),
        "source_sha256": {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in SOURCE_PATHS},
        "controls": {},
        "model_invocations": 0,
        "errors": [],
    }
    try:
        observe(report["controls"])
    except (OSError, RuntimeError, ValueError) as error:
        report["errors"].append({"type": type(error).__name__, "message": str(error)})
    report["ok"] = not report["errors"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"ok": report["ok"], "output": str(args.output), "errors": report["errors"]}))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
