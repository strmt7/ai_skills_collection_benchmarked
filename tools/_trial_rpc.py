"""Run bounded, model-free command controls through the native Codex protocol."""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

from _lib_b.io_utils import write_json
from _trial_context import TrialContext, options
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path
from _windows_trial_process import run_owned


def response(path: Path, identifier: int, worker: threading.Thread, deadline: float) -> dict[str, Any]:
    while time.monotonic() < deadline:
        stopped = not worker.is_alive()
        raw = path.read_bytes() if path.exists() else b""
        if len(raw) > 8 * 1024 * 1024:
            raise ValueError("Native protocol output exceeds the control limit")
        for line in raw.splitlines(keepends=True):
            if line.endswith(b"\n"):
                row = strict_json(line.decode("utf-8"))
                if isinstance(row, dict) and row.get("id") == identifier:
                    return row
        if stopped:
            raise RuntimeError("Native control exited before its response")
        time.sleep(0.02)
    raise TimeoutError("Native protocol response deadline exceeded")


def command_control(
    context: TrialContext,
    command: list[str],
    output: Path,
    *,
    environment_overrides: dict[str, str] | None = None,
    timeout_seconds: int = 5,
    output_bytes: int = 16384,
) -> dict[str, Any]:
    """Initialize one private server, execute one bounded command, then close it.

    Only initialize and command/exec are sent. No thread, turn, model inference,
    login, MCP tool, or unrestricted thread/shellCommand request is permitted.
    """
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 300:
        raise ValueError("Native command timeout must be an integer from 1 to 300 seconds")
    if type(output_bytes) is not int or not 1 <= output_bytes <= 1024**2:
        raise ValueError("Native command output must be an integer from 1 byte to one MiB")
    return _exchange(
        context,
        output,
        options(context, "gpt-6.1-sol", "high"),
        timeout_seconds,
        {
            "id": 2,
            "method": "command/exec",
            "params": {
                "command": command,
                "cwd": str(context.workspace),
                "timeoutMs": timeout_seconds * 1000,
                "outputBytesCap": output_bytes,
                "env": environment_overrides or {},
            },
        },
    )


def disabled_skills(names: tuple[str, ...]) -> list[str]:
    """Build deterministic, process-local name rules for anonymous controls."""
    if not names:
        return []
    if any(not isinstance(n, str) or not n.strip() or not n.isprintable() for n in names):
        raise ValueError("Invalid skill name in native inventory")
    rules = ",".join("{name=" + json.dumps(n, ensure_ascii=False) + ",enabled=false}" for n in sorted(set(names)))
    return ["-c", "skills.config=[" + rules + "]"]


def skill_control_options(context: TrialContext, names: tuple[str, ...]) -> list[str]:
    """Route mutable SQLite state outside the anonymous instruction directory."""
    state = json.dumps(str(context.home / "sqlite"), ensure_ascii=False)
    return ["-c", f"sqlite_home={state}", *disabled_skills(names)]


def check_invocation(arguments: list[str]) -> None:
    """Check the complete quoted Windows command including the terminating NUL."""
    if len(subprocess.list2cmdline(arguments).encode("utf-16-le")) // 2 + 1 > 32767:
        raise ValueError("Skill controls exceed the Windows command line budget")


def skill_inventory_control(
    context: TrialContext, output: Path, model: str, effort: str, names: tuple[str, ...]
) -> dict[str, Any]:
    """Force fresh discovery in the anonymous workspace without starting a turn."""
    return _exchange(
        context,
        output,
        [*options(context, model, effort), *skill_control_options(context, names)],
        5,
        {"id": 2, "method": "skills/list", "params": {"cwds": [str(context.workspace)], "forceReload": True}},
    )


def _exchange(
    context: TrialContext, output: Path, arguments: list[str], timeout_seconds: int, request: dict[str, Any]
) -> dict[str, Any]:
    """Wait for initialization before sending one request to an owned native process."""
    if context.signin is not None:
        raise ValueError("Model-free RPC controls require a separate credential-free profile")
    invocation = [str(context.cli), *arguments, "app-server", "--stdio"]
    check_invocation(invocation)
    output = checked_path(output)
    if any(
        output.is_relative_to(root) or root.is_relative_to(output)
        for root in (context.workspace, context.home, *context.readable_roots)
    ):
        raise ValueError("Control observations must be separate from runtime, controller and subject paths")
    output.mkdir(parents=True, exist_ok=False)
    requests = [
        {"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "trial-qualification", "version": "1"}}},
        {"method": "initialized", "params": {}},
        request,
    ]
    write_json(output / "requests.json", requests)
    result_key = "inventory" if request["method"] == "skills/list" else "command"
    read_fd, write_fd = os.pipe()
    observed: dict[str, Any] = {}

    def execute() -> None:
        try:
            with (
                os.fdopen(read_fd, "rb", buffering=0) as stdin,
                (output / "stdout.native").open("xb", buffering=0) as stdout,
                (output / "stderr.native").open("xb", buffering=0) as stderr,
            ):
                observed["process"] = run_owned(
                    invocation,
                    cwd=context.workspace,
                    stdin=stdin,
                    stdout=stdout,
                    stderr=stderr,
                    timeout=timeout_seconds + 35,
                    output_limit=8 * 1024 * 1024,
                    environment=context.controller_environment,
                    memory_limit=2 * 1024**3,
                    process_limit=32,
                )
        except (OSError, RuntimeError, ValueError) as exc:
            observed["process_error"] = {"type": type(exc).__name__, "message": str(exc)}

    worker = threading.Thread(target=execute)
    try:
        worker.start()
    except BaseException:
        os.close(read_fd)
        os.close(write_fd)
        raise
    deadline = time.monotonic() + timeout_seconds + 25
    try:
        with os.fdopen(write_fd, "wb", buffering=0) as writer:
            writer.write((json.dumps(requests[0]) + "\n").encode("utf-8"))
            observed["initialize"] = response(output / "stdout.native", 1, worker, deadline)
            if "error" in observed["initialize"]:
                raise ValueError("Native control rejected initialization")
            for message in requests[1:]:
                writer.write((json.dumps(message) + "\n").encode("utf-8"))
            observed[result_key] = response(output / "stdout.native", 2, worker, deadline)
    except (OSError, RuntimeError, ValueError, TimeoutError) as exc:
        observed["client_error"] = {"type": type(exc).__name__, "message": str(exc)}
    except BaseException as exc:
        observed["client_aborted"] = {"type": type(exc).__name__}
        raise
    finally:
        worker.join(timeout=timeout_seconds + 40)
        observed["worker_stopped"] = not worker.is_alive()
        write_json(output / "observations.json", observed)
        if worker.is_alive():
            raise RuntimeError("Native control did not stop within its ownership deadline")
    return observed
