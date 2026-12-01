"""Run trusted Linux provider setup phases under an owned process group."""

from __future__ import annotations

import math
import os
import selectors
import signal
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path
from typing import IO, Any, BinaryIO

MEMORY_LIMIT = 4 * 1024**3
OUTPUT_LIMIT = 4 * 1024**2


def kill_group(group: int) -> None:
    if sys.platform == "linux":
        from os import killpg

        killpg(group, signal.SIGKILL)


def run(
    command: list[str],
    cwd: Path,
    environment: dict[str, str],
    log: BinaryIO,
    *,
    timeout: float = 600,
    guard_fd: int | None = None,
    memory_limit: int = MEMORY_LIMIT,
) -> dict[str, Any]:
    if sys.platform != "linux" or not command or not Path(command[0]).is_absolute() or not 0 < timeout < math.inf:
        raise ValueError("An owned Linux phase requires an absolute executable and a positive timeout")
    if type(memory_limit) is not int or memory_limit <= 0:
        raise ValueError("An owned Linux phase requires a positive memory limit")
    started = time.monotonic()
    receipt_read, receipt_write = os.pipe()
    try:
        try:
            inherited = (receipt_write,) if guard_fd is None else (receipt_write, guard_fd)
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(Path(__file__).resolve()),
                    str(timeout + 5),
                    str(receipt_write),
                    str(memory_limit),
                    *command,
                ],
                cwd=cwd,
                env=environment,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                pass_fds=inherited,
            )
        finally:
            os.close(receipt_write)
        assert process.stdout is not None and process.stdin is not None
        try:
            exit_code, reason = collect(process.stdout, receipt_read, log, started + timeout)
        finally:
            # The unreaped leader keeps the group ID reserved for cleanup.
            try:
                with suppress(ProcessLookupError):
                    kill_group(process.pid)
                process.wait(timeout=5)
            finally:
                process.stdin.close()
                process.stdout.close()
    finally:
        os.close(receipt_read)
    return {
        "exit_code": exit_code,
        "termination_reason": reason,
        "output_limit_bytes": OUTPUT_LIMIT,
        "per_process_memory_limit_bytes": memory_limit,
        "timeout_seconds": timeout,
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }


def collect(output: IO[bytes], status_fd: int, log: BinaryIO, deadline: float) -> tuple[int | None, str | None]:
    available = OUTPUT_LIMIT
    with selectors.DefaultSelector() as selector:
        selector.register(output, selectors.EVENT_READ)
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not selector.select(remaining):
                return None, "timeout"
            block = os.read(output.fileno(), min(65536, available + 1))
            if not block:
                status = os.read(status_fd, 32)
                return (int(status), None) if status else (None, "missing_status")
            log.write(block[:available])
            log.flush()
            available -= len(block)
            if available < 0:
                return None, "output_limit"


def lead(timeout: float, status_fd: int, memory_limit: int, command: list[str]) -> None:
    if sys.platform == "linux":
        import resource
        from os import getpgrp, getsid

        group = os.getpid()
        if group != getpgrp() or group != getsid(0):
            raise ValueError("The phase leader requires a private session")
        with selectors.DefaultSelector() as selector:
            # Only the controller owns the other end. EOF signals controller exit,
            # even if it dies before the phase is able to report a status.
            selector.register(sys.stdin, selectors.EVENT_READ)
            deadline = time.monotonic() + timeout
            try:
                resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
                _, hard = resource.getrlimit(resource.RLIMIT_AS)
                limit = memory_limit if hard == resource.RLIM_INFINITY else min(memory_limit, hard)
                resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
                child = subprocess.Popen(command, stdin=subprocess.DEVNULL)
                while time.monotonic() < deadline and not selector.select(0.05):
                    if (status := child.poll()) is not None:
                        os.write(status_fd, str(status).encode("ascii"))
                        os.close(status_fd)
                        os.close(sys.stdout.fileno())
                        os.close(sys.stderr.fileno())
                        # Preserve the group ID for the live controller's cleanup.
                        selector.select(max(0, deadline - time.monotonic()))
                        break
            finally:
                kill_group(group)


if __name__ == "__main__":
    lead(float(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
