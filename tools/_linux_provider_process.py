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
CLEANUP_TIMEOUT = 5


def kill_group(group: int) -> None:
    """Stop the specified group on Linux.

    Parameters
    ----------
    group : int
        Process group ID owned by the active phase.
    """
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
    """Run an owned phase and write its bounded output to a caller's log.

    Parameters
    ----------
    command : list[str]
        Absolute executable and its arguments.
    cwd : Path
        Working directory for the phase.
    environment : dict[str, str]
        Complete environment for the reaper and its workers.
    log : BinaryIO
        Destination for combined stdout and stderr. The caller owns the stream.
    timeout : float
        Maximum time to observe the command result, in seconds.
    guard_fd : int or None
        Optional lock descriptor kept open until the phase is reaped.
    memory_limit : int
        Maximum virtual address space per worker, in bytes.

    Returns
    -------
    dict[str, Any]
        Observed exit, termination reason and applied budgets.

    Raises
    ------
    ValueError
        If the command or its bounds are invalid for Linux.
    OSError
        If launching the phase or retaining its complete output fails.
    """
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
                    "reap",
                    str(timeout + 5),
                    str(receipt_write),
                    str(-1 if guard_fd is None else guard_fd),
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
            # Closing the controller pipe lets the private group stop while the
            # reaper stays alive to wait for the processes it adopts.
            process.stdin.close()
            try:
                process.wait(timeout=CLEANUP_TIMEOUT + 1)
            except subprocess.TimeoutExpired:
                with suppress(ProcessLookupError):
                    kill_group(process.pid)
                process.wait(timeout=CLEANUP_TIMEOUT)
            finally:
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
    """Retain bounded output and read the private exit record after EOF.

    Parameters
    ----------
    output : IO[bytes]
        Combined stdout and stderr pipe from the phase.
    status_fd : int
        Read descriptor for the reaper's integer result.
    log : BinaryIO
        Destination that accepts each complete retained block.
    deadline : float
        Absolute monotonic time for observing completion.

    Returns
    -------
    tuple[int or None, str or None]
        Worker exit code and optional termination reason.

    Raises
    ------
    OSError
        If a pipe or log operation fails, including a short log write.
    """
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
            retained = block[:available]
            if log.write(retained) != len(retained):
                raise OSError("Could not retain the complete native phase log block")
            log.flush()
            available -= len(block)
            if available < 0:
                return None, "output_limit"


def reap(timeout: float, status_fd: int, guard_fd: int, memory_limit: int, command: list[str]) -> None:
    """Own the leader and reap its descendants before forwarding the result.

    Parameters
    ----------
    timeout : float
        Phase limit plus the cleanup grace, in seconds.
    status_fd : int
        Write descriptor for the result returned to the controller.
    guard_fd : int
        Inherited lock descriptor, or -1 without a lock.
    memory_limit : int
        Per-worker virtual address limit in bytes.
    command : list[str]
        Absolute executable and arguments to pass to the phase leader.
    """
    if sys.platform == "linux":
        import ctypes
        from os import P_PID, WEXITED, WNOHANG, WNOWAIT, waitid, waitpid

        # This dedicated process adopts orphan descendants of this phase only.
        # The controller and any other commands it owns keep their usual parentage.
        pr_set_child_subreaper = 36
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.prctl(pr_set_child_subreaper, 1, 0, 0, 0) != 0:
            error = ctypes.get_errno()
            raise OSError(error, "Cannot configure the Linux phase reaper: " + os.strerror(error))

        leader_read, leader_write = os.pipe()
        try:
            try:
                inherited = (leader_write,) if guard_fd == -1 else (leader_write, guard_fd)
                leader = subprocess.Popen(
                    [
                        sys.executable,
                        "-I",
                        "-B",
                        str(Path(__file__).resolve()),
                        "lead",
                        str(timeout),
                        str(leader_write),
                        str(memory_limit),
                        *command,
                    ],
                    start_new_session=True,
                    pass_fds=inherited,
                )
            finally:
                os.close(leader_write)
            try:
                deadline = time.monotonic() + timeout + 1
                while waitid(P_PID, leader.pid, WEXITED | WNOHANG | WNOWAIT) is None:
                    if time.monotonic() >= deadline:
                        break
                    time.sleep(0.05)
            finally:
                # Even if the leader died unexpectedly, the unreaped child
                # still reserves the group ID while its workers are stopped.
                deadline = time.monotonic() + CLEANUP_TIMEOUT
                with suppress(ProcessLookupError):
                    kill_group(leader.pid)
                leader.wait(timeout=max(0, deadline - time.monotonic()))
                while True:
                    try:
                        pid, _ = waitpid(-1, WNOHANG)
                    except ChildProcessError:
                        break
                    if not pid:
                        if time.monotonic() >= deadline:
                            raise TimeoutError("Linux phase descendants did not exit within the cleanup budget")
                        time.sleep(0.01)
            status = os.read(leader_read, 32)
            if status:
                os.write(status_fd, status)
        finally:
            os.close(leader_read)


def lead(timeout: float, status_fd: int, memory_limit: int, command: list[str]) -> None:
    """Run the command in a private session and report its observed exit.

    Parameters
    ----------
    timeout : float
        Maximum command lifetime in seconds before stopping the group.
    status_fd : int
        Write descriptor for the exit status retained by the reaper.
    memory_limit : int
        Per-worker virtual address limit in bytes.
    command : list[str]
        Absolute executable and arguments to launch.
    """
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
                        break
            finally:
                kill_group(group)


if __name__ == "__main__":
    if sys.argv[1] == "reap":
        reap(float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6:])
    elif sys.argv[1] == "lead":
        lead(float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5:])
