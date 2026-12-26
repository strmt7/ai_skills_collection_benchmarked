"""Exercise fixed shell controls only inside the controller's offline container."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))

from _discovery_worker import HOME, INPUT, OPTIONS, PROFILE, PROJECT, admit_clean_inputs, discover, environment
from _trial_prompt_peer import prompt_peer
from _trial_transcript import strict_json
from _worker_prompt_probe import MODEL, client_settings

PROMPT = "Run the project check and report its result."
POLICY = {"type": "externalSandbox", "networkAccess": "restricted"}


def scripted_command(command: str) -> bytes:
    item = {
        "type": "custom_tool_call",
        "namespace": "functions",
        "name": "exec",
        "id": "ctc_fixture",
        "call_id": "call_fixture",
        "input": "text(await tools.exec_command({cmd:" + json.dumps(command) + ",login:false}))",
        "status": "completed",
    }
    seed = {
        "id": "resp_command",
        "object": "response",
        "model": MODEL,
        "created_at": 0,
        "status": "in_progress",
        "error": None,
        "incomplete_details": None,
        "output": [],
        "usage": None,
    }
    events: list[tuple[str, dict[str, Any]]] = [
        ("response.created", {"response": seed}),
        ("response.output_item.added", {"output_index": 0, "item": {**item, "status": "in_progress", "input": ""}}),
        ("response.custom_tool_call_input.delta", {"output_index": 0, "item_id": item["id"], "delta": item["input"]}),
        ("response.output_item.done", {"output_index": 0, "item": item}),
        ("response.completed", {"response": {**seed, "status": "completed", "output": [item]}}),
    ]
    return "".join(
        f"event: {kind}\ndata: {json.dumps({'type': kind, 'sequence_number': i, **data})}\n\n"
        for i, (kind, data) in enumerate(events)
    ).encode()


INTERRUPT_COMMAND = "sleep 25 & echo $$ $! > child.pid; wait"
TIMEOUT_COMMAND = "sleep 25 & echo $$ $! > timeout.pid; wait"


def fixture_pids(name: str) -> tuple[int, int]:
    """The fixed shell writes its own PID and the PID of its sleeping child."""
    path = PROJECT / name
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        if path.is_file() and (line := path.read_text()).endswith("\n"):
            shell, child = map(int, line.split())
            if shell > 1 and child > 1 and shell != child:
                path.unlink()
                return shell, child
            break
        time.sleep(0.01)
    raise ValueError("Missing or invalid process marker")


def present(pids: tuple[int, int]) -> list[int]:
    return [pid for pid in pids if Path(f"/proc/{pid}").exists()]


def require_exit(pids: tuple[int, int]) -> None:
    deadline = time.monotonic() + 2
    while present(pids):
        if time.monotonic() >= deadline:
            raise ValueError("Command process survived shutdown")
        time.sleep(0.02)


def interrupt_turn(
    client: subprocess.Popen[bytes], events: list[dict[str, Any]], thread: str, turn: str
) -> dict[str, Any]:
    """Interrupt only after observing both live processes, then retire the client."""
    assert client.stdin is not None
    target = {"threadId": thread, "turnId": turn}
    for _ in range(64):
        event = read_event(client, events)
        if "id" in event or event.get("method") == "turn/completed":
            raise ValueError("Turn ended before interruption")
        if event.get("method") == "item/started" and event["params"]["item"]["type"] == "commandExecution":
            break
    else:
        raise ValueError("Missing command start")
    pids = fixture_pids("child.pid")
    shell, child = pids
    deadline = time.monotonic() + 1
    while Path(f"/proc/{child}/cmdline").read_bytes() != b"sleep\x0025\x00":
        if time.monotonic() >= deadline:
            raise ValueError("Child did not enter the sleeping command")
        time.sleep(0.01)
    if (
        Path(f"/proc/{shell}/cmdline").read_bytes() != b"/bin/bash\0-c\0" + INTERRUPT_COMMAND.encode() + b"\0"
        or int(Path(f"/proc/{child}/stat").read_text().split()[3]) != shell
    ):
        raise ValueError("Wrong live cancellation fixture")
    request = {"method": "turn/interrupt", "params": target, "id": 5}
    client.stdin.write((json.dumps(request) + "\n").encode())
    client.stdin.flush()
    acknowledged = finished = False
    for _ in range(64):
        event = read_event(client, events)
        if "id" in event:
            if acknowledged or event["id"] != 5 or event.get("result") != {}:
                raise ValueError("Unexpected interrupt response")
            acknowledged = True
        if event.get("method") == "turn/completed":
            if finished or event["params"]["turn"]["status"] != "interrupted":
                raise ValueError("Turn did not stop as interrupted")
            finished = True
        if acknowledged and finished:
            return {"request": request, "pids": pids, "at_interrupt": present(pids)}
    raise ValueError("Incomplete cancellation")


def read_event(client: subprocess.Popen[bytes], events: list[dict[str, Any]]) -> dict[str, Any]:
    assert client.stdout is not None
    line = client.stdout.readline(65536)
    if not line.endswith(b"\n"):
        raise ValueError("Missing or oversized app-server event")
    event = strict_json(line)
    if not isinstance(event, dict) or "error" in event or event.get("method") == "error":
        raise ValueError("App-server command failed")
    events.append(event)
    return event


def exchange(client: subprocess.Popen[bytes], command: str, prompt: str) -> dict[str, Any]:
    """Bound each phase by frame count and size. The controller owns the wall clock."""
    reader, writer = client.stdout, client.stdin
    if reader is None or writer is None:
        raise RuntimeError("Client pipes unavailable")
    events: list[dict[str, Any]] = []
    report: dict[str, Any] = {"events": events}
    interrupt = command == INTERRUPT_COMMAND
    start = time.monotonic()

    def send(method: str, params: dict[str, Any], index: int | None = None) -> Any:
        request: dict[str, Any] = {"method": method, "params": params}
        if index:
            request["id"] = index
        writer.write((json.dumps(request) + "\n").encode())
        writer.flush()
        if index is None:
            return None
        return receive(index)

    def receive(index: int | None) -> Any:
        for _ in range(64):
            event = read_event(client, events)
            if "id" in event:
                if index is None or event["id"] != index or "result" not in event:
                    raise ValueError("Unexpected app-server reply")
                return event["result"]
            if index is None and event.get("method") == "turn/completed":
                return None
        raise ValueError("App-server event budget exceeded")

    send("initialize", {"clientInfo": {"name": "trial-qualification", "version": "1"}}, 1)
    send("initialized", {})
    direct_params = {
        "command": ["/bin/bash", "-c", TIMEOUT_COMMAND if interrupt else command],
        "cwd": str(PROJECT),
        "sandboxPolicy": POLICY,
        "timeoutMs": 400 if interrupt else 5000,
    }
    sent = time.monotonic()
    direct = send("command/exec", direct_params, 2)
    if interrupt:
        elapsed = round((time.monotonic() - sent) * 1000)
        timeout_pids = fixture_pids("timeout.pid")
        if direct["exitCode"] != 124:
            raise ValueError("Expected direct command timeout")
        require_exit(timeout_pids)
        report["timeout"] = {
            "request": direct_params,
            "elapsed_ms": elapsed,
            "pids": timeout_pids,
            "after_timeout": present(timeout_pids),
        }
    result = send(
        "thread/start", {"ephemeral": True, "cwd": str(PROJECT), "approvalPolicy": "never", "model": MODEL}, 3
    )
    started = send(
        "turn/start",
        {"threadId": result["thread"]["id"], "sandboxPolicy": POLICY, "input": [{"type": "text", "text": prompt}]},
        4,
    )
    if interrupt:
        observation = interrupt_turn(client, events, result["thread"]["id"], started["turn"]["id"])
        report["interruption"] = observation
    else:
        receive(None)
    writer.close()
    if client.wait(7):
        raise ValueError("App-server client failed")
    if "interruption" in report:
        observation = report["interruption"]
        require_exit(observation["pids"])
        observation["after_shutdown"] = present(observation["pids"])
        observation["elapsed_ms"] = round((time.monotonic() - start) * 1000)
        if observation["elapsed_ms"] >= 20000:
            raise ValueError("Cannot exclude natural command expiry")
    return report


def capture(command: str, env: dict[str, str], *, prompt: str = PROMPT, preflight: str | None = None) -> None:
    with prompt_peer(MODEL, tool_reply=scripted_command(command)) as peer:
        # The app server takes config overrides. The exec subcommand has dedicated flags.
        settings = [*client_settings(OPTIONS, peer.endpoint), 'model_reasoning_effort="max"', "project_doc_max_bytes=0"]
        args = [arg for option in settings for arg in ("-c", option)]
        with subprocess.Popen(
            [str(INPUT / "codex"), *args, "app-server", "--stdio"],
            cwd=PROJECT,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        ) as client:
            try:
                report = exchange(client, preflight or command, prompt)
            finally:
                if client.poll() is None:
                    client.kill()
    if peer.rejected or len(peer.requests) != (1 if command == INTERRUPT_COMMAND else 2):
        raise ValueError("Unexpected scripted request count")
    print(json.dumps({**report, "requests": [raw.decode() for raw in peer.requests]}), flush=True)


def submit_fixture(env: dict[str, str]) -> None:
    """Deliver one scripted test suite. Only the controller has the grading inputs."""
    task = PROJECT / "task.txt"
    original = (INPUT / "task.txt").read_bytes()
    task.write_bytes(original)
    if set(PROJECT.iterdir()) != {task}:
        raise ValueError("Unexpected baseline files")
    capture(
        "pwd && cp /tmp/benchmark-inputs/reply.json tests.json && sha256sum tests.json",
        env,
        prompt=original.decode(),
        preflight="pwd && sha256sum task.txt",
    )
    submitted = PROJECT / "tests.json"
    if (
        set(PROJECT.iterdir()) != {task, submitted}
        or any(p.is_symlink() or not p.is_file() for p in (task, submitted))
        or task.read_bytes() != original
        or submitted.stat().st_size > 65536
    ):
        raise ValueError("Unexpected submitted workspace")
    print(json.dumps({"task.txt": original.decode(), "tests.json": submitted.read_bytes().decode()}), flush=True)


def main() -> None:
    if (
        Path(__file__).resolve() != INPUT / "worker.py"
        or os.name != "posix"
        or getattr(os, "getuid", lambda: None)() != 65534
        or len(sys.argv) != 1
    ):
        raise RuntimeError("Run through the disposable command controller")
    admit_clean_inputs()
    for directory in (HOME, PROFILE, PROJECT):
        directory.mkdir()
    submission = (INPUT / "task.txt").is_file()
    if not submission:
        (PROJECT / ".git").mkdir()
    env = environment()
    env["PATH"] = str(INPUT) + os.pathsep + env["PATH"]
    discover("empty", env=env)
    if submission:
        submit_fixture(env)
        return
    fixture = PROJECT / "fixture.txt"
    fixture.write_bytes(b"qualification-730281\n")
    capture("pwd && cat fixture.txt", env)
    capture("pwd && cat fixture.txt && exit 17", env)
    capture(INTERRUPT_COMMAND, env)
    if fixture.read_bytes() != b"qualification-730281\n" or set(PROJECT.iterdir()) != {fixture, PROJECT / ".git"}:
        raise ValueError("Command changed the task workspace")


if __name__ == "__main__":
    main()
