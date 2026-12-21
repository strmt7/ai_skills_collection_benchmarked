"""Independent shell control examples. No daemon, package or model required."""

import io
import json
import subprocess
from pathlib import PurePosixPath
from unittest.mock import Mock

import _command_evidence as evidence
import _command_worker as worker
import pytest
import qualify_worker_commands as controller


def tool_items(code=0):
    command = "pwd && cat fixture.txt" + (" && exit 17" if code else "")
    call = dict(
        type="custom_tool_call",
        name="exec",
        namespace="functions",
        status="completed",
        call_id="call_fixture",
        id="ctc_fixture",
        input='text(await tools.exec_command({cmd:"' + command + '",login:false}))',
    )
    payload = {"exit_code": code, "output": "/workspace/project\nqualification-730281\n"}
    reply = dict(
        type="custom_tool_call_output",
        call_id="call_fixture",
        output=[
            dict(type="input_text", text="Script completed\nWall time 0.1 seconds\nOutput:\n"),
            dict(type="input_text", text=json.dumps(payload)),
        ],
    )
    return command, [call, reply]


@pytest.mark.parametrize("code", [0, 17])
def test_match_nested_command_exit_and_complete_output(code):
    command, items = tool_items(code)
    evidence.verify_return(items, command, code)
    with pytest.raises(ValueError):
        evidence.verify_return(items, command, 17 - code)
    with pytest.raises(ValueError):
        evidence.verify_return(items, command + " changed", code)
    items[1]["call_id"] = "another"
    with pytest.raises(ValueError):
        evidence.verify_return(items, command, code)


@pytest.mark.parametrize("change", [{"exit_code": False}, {"exit_code": 101}, {"session_id": 1}, {"output": "partial"}])
def test_outer_success_cannot_mask_inner_failure(change):
    command, items = tool_items()
    output = items[1]["output"][1]
    output["text"] = json.dumps(json.loads(output["text"]) | change)
    with pytest.raises(ValueError, match="nested command"):
        evidence.verify_return(items, command, 0)


def events():
    thread = dict(id="thread", ephemeral=True, path=None)
    turn = dict(id="turn", status="inProgress", error=None)
    result = [
        dict(
            codexHome="/workspace/profile",
            platformOs="linux",
            userAgent=f"trial-qualification/{evidence.VERSION} fixture",
        ),
        dict(exitCode=0, stdout="/workspace/project\nqualification-730281\n", stderr=""),
        dict(
            thread=thread,
            instructionSources=[],
            modelProvider="trial_provider",
            cwd="/workspace/project",
            model=evidence.native.MODEL,
            reasoningEffort=evidence.native.REASONING_EFFORT,
            approvalPolicy="never",
        ),
        dict(turn=turn),
    ]
    rows = [dict(id=i, result=r) for i, r in enumerate(result, 1)]
    rows.append(dict(method="turn/started", params=dict(threadId="thread", turn=turn)))
    user = dict(
        id="user",
        type="userMessage",
        content=[dict(type="text", text="Run the project check and report its result.", text_elements=[])],
    )
    start = dict(
        id="command",
        type="commandExecution",
        command="/bin/bash -c 'pwd && cat fixture.txt'",
        cwd="/workspace/project",
        processId="1",
        status="inProgress",
        exitCode=None,
    )
    end = dict(start, status="completed", exitCode=0, aggregatedOutput="/workspace/project\nqualification-730281\n")
    agent = dict(id="reply", type="agentMessage", text="Scripted prompt control complete.")
    for first, last in ((user, user), (start, end), (agent, agent)):
        for phase, item in (("started", first), ("completed", last)):
            rows.append(dict(method="item/" + phase, params=dict(threadId="thread", turnId="turn", item=item)))
    rows.append(dict(method="turn/completed", params=dict(threadId="thread", turn=dict(turn, status="completed"))))
    return rows


def app_server(stream: bytes):
    """Replay the stdio boundary without starting a command or a model."""
    client = Mock(spec=subprocess.Popen)
    client.stdout = io.BytesIO(stream)
    client.stdin = Mock(spec=io.BytesIO)
    client.wait.return_value = 0
    return client


def frames(rows):
    return b"".join(json.dumps(row).encode() + b"\n" for row in rows)


@pytest.mark.parametrize("code", [0, 17])
def test_exchange_preserves_command_outcome_and_request_scope(monkeypatch, code):
    monkeypatch.setattr(worker, "PROJECT", PurePosixPath("/workspace/project"))
    rows = events()
    command = "pwd && cat fixture.txt" + (" && exit 17" if code else "")
    rows[1]["result"]["exitCode"] = code
    for row in rows[7:9]:
        row["params"]["item"]["command"] = f"/bin/bash -c '{command}'"
    if code:
        rows[8]["params"]["item"].update(exitCode=code, status="failed")
    client = app_server(frames(rows))
    report = worker.exchange(client, command, evidence.PROMPT)
    assert report == {"events": rows}
    evidence.verify_events(report["events"], dict(thread_id="thread", turn_id="turn"), command, code)
    requests = [json.loads(call.args[0]) for call in client.stdin.write.call_args_list]
    assert [(r["method"], r.get("id")) for r in requests] == [
        ("initialize", 1),
        ("initialized", None),
        ("command/exec", 2),
        ("thread/start", 3),
        ("turn/start", 4),
    ]
    policy = {"type": "externalSandbox", "networkAccess": "restricted"}
    assert requests[2]["params"] == {
        "command": ["/bin/bash", "-c", command],
        "cwd": "/workspace/project",
        "sandboxPolicy": policy,
        "timeoutMs": 5000,
    }
    assert requests[3]["params"] == {
        "ephemeral": True,
        "cwd": "/workspace/project",
        "approvalPolicy": "never",
        "model": evidence.native.MODEL,
    }
    assert requests[4]["params"] == {
        "threadId": "thread",
        "sandboxPolicy": policy,
        "input": [{"type": "text", "text": evidence.PROMPT}],
    }
    client.stdin.close.assert_called_once_with()
    client.wait.assert_called_once_with(7)


@pytest.mark.parametrize(
    "stream,reason",
    [
        (b"", "Missing or oversized"),
        (b'{"id":1,"result":{}}', "Missing or oversized"),
        (b'{"id":1,"id":2}\n', "duplicate JSON key"),
        (b'{"id":1,"error":{}}\n', "command failed"),
        (b'{"method":"error"}\n', "command failed"),
        (b'{"id":2,"result":{}}\n', "Unexpected app-server reply"),
        (b'{"id":1}\n', "Unexpected app-server reply"),
        (b'{"method":"progress"}\n' * 64, "event budget exceeded"),
    ],
)
def test_exchange_stops_before_execution_on_invalid_handshake(stream, reason):
    client = app_server(stream)
    with pytest.raises(ValueError, match=reason):
        worker.exchange(client, "pwd", evidence.PROMPT)
    client.stdin.write.assert_called_once()
    assert json.loads(client.stdin.write.call_args.args[0])["method"] == "initialize"


def test_exchange_frame_limit_counts_newline_and_rejects_before_next_reply():
    # A truncated stream would also fail at EOF with an unbounded reader.
    # Put a valid reply after both frames to distinguish the failing read.
    limit = 65536
    valid = b'{"method":"progress"}\n'.rjust(limit)
    oversized = b" " + valid
    client = app_server(valid + oversized + b'{"id":1,"result":{}}\n')
    seen: list[dict[str, object]] = []
    assert worker.read_event(client, seen) == {"method": "progress"}
    with pytest.raises(ValueError, match="oversized"):
        worker.read_event(client, seen)
    assert seen == [{"method": "progress"}]
    assert client.stdout.tell() == 2 * limit


@pytest.mark.parametrize("failure", ["truncated", "late_reply", "bad_exit"])
def test_exchange_cannot_report_success_on_incomplete_shutdown(failure):
    rows = events()
    if failure == "truncated":
        rows.pop()
    elif failure == "late_reply":
        rows.insert(-1, rows[3])
    client = app_server(frames(rows))
    client.wait.return_value = int(failure == "bad_exit")
    reason = {
        "truncated": "Missing or oversized",
        "late_reply": "Unexpected app-server reply",
        "bad_exit": "client failed",
    }
    with pytest.raises(ValueError, match=reason[failure]):
        worker.exchange(client, "pwd && cat fixture.txt", evidence.PROMPT)


@pytest.mark.parametrize(
    "change", ["thread", "command", "direct", "turn", "status", "order", "diagnostic", "details", "extra"]
)
def test_match_direct_result_and_event_sequence(change):
    rows = events()

    def check():
        evidence.verify_events(rows, dict(thread_id="thread", turn_id="turn"), "pwd && cat fixture.txt", 0)

    check()
    match change:
        case "thread":
            rows[5]["params"]["threadId"] = "other"
        case "command":
            rows[8]["params"]["item"]["id"] = "other"
        case "direct":
            rows[1]["result"]["exitCode"] = False
        case "turn":
            rows[-1]["params"]["turn"]["status"] = "failed"
        case "status":
            rows[8]["params"]["item"]["exitCode"] = 101
        case "order":
            rows[4], rows[5] = rows[5], rows[4]
        case "diagnostic":
            rows.insert(1, dict(method="configWarning", params=dict(summary="unrelated error", details=None)))
        case "details":
            rows.insert(1, dict(method="configWarning", params=dict(summary=evidence.WARNING, details="changed")))
        case "extra":
            rows.insert(6, rows[5])
    with pytest.raises(ValueError):
        check()


def test_diagnostics_recognize_only_expected_namespace_message():
    line = b"2026-12-15T18:55:39.230651Z \x1b[31mERROR\x1b[0m codex_app_server: " + evidence.WARNING.encode()
    assert controller.namespace_warnings(line + b"\n" + line) == 2
    for changed in (b"other " + line, line + b"\nother", line + b"\x1b[2J", line.replace(b"Linux", b"host")):
        with pytest.raises(ValueError, match="diagnostics"):
            controller.namespace_warnings(changed)


def test_replay_needs_closed_lease_and_unique_capture(tmp_path):
    stage = tmp_path / "stage.json"
    stage.write_text('{"stage":"started"}')
    with pytest.raises(ValueError, match="close"):
        controller.reconcile(tmp_path)
    stage.write_text('{"stage":"closed"}')
    with pytest.raises(ValueError, match="bounded"):
        controller.reconcile(tmp_path)
    assert controller.main(["--check", str(tmp_path), "--json"]) == 1
    with pytest.raises(SystemExit):
        controller.main(["--check", str(tmp_path), "--runtime", "unused"])
    with pytest.raises(SystemExit):
        controller.main(["--output", str(tmp_path)])
    with pytest.raises(ValueError, match="new command directory"):
        controller.measure(tmp_path, tmp_path, None)


def interrupted_events():
    rows = events()
    command = "sleep 25 & echo $$ $! > child.pid; wait"
    rows[1]["result"].update(exitCode=124, stdout="")
    rows[7]["params"]["item"]["command"] = f"/bin/bash -c '{command}'"
    completion = rows[8]
    rows[8:-1] = [dict(id=5, result={})]
    rows[-1]["params"]["turn"]["status"] = "interrupted"
    return rows, command, completion


@pytest.mark.parametrize("order", ["ack_first", "terminal_first", "surviving_child"])
def test_exchange_requires_process_exit_after_interruption(tmp_path, monkeypatch, order):
    rows, command, _ = interrupted_events()
    if order == "terminal_first":
        rows[-2:] = reversed(rows[-2:])
    client = app_server(frames(rows))
    # A disposable proc tree models a shell and child. No real PID is inspected or signalled.
    monkeypatch.setattr(worker, "PROJECT", tmp_path)
    monkeypatch.setattr(worker, "Path", lambda path: tmp_path / path.removeprefix("/proc/"))
    (tmp_path / "timeout.pid").write_bytes(b"11 12\n")
    (tmp_path / "child.pid").write_bytes(b"21 22\n")
    shell, child = tmp_path / "21", tmp_path / "22"
    shell.mkdir()
    child.mkdir()
    (shell / "cmdline").write_bytes(b"/bin/bash\0-c\0" + command.encode() + b"\0")
    (child / "cmdline").write_bytes(b"sleep\x0025\0")
    (child / "stat").write_text("22 (sleep) S 21")

    def retire(timeout):
        assert timeout > 0 and client.stdin.close.called
        shell.rename(tmp_path / "retired-shell")
        if order != "surviving_child":
            child.rename(tmp_path / "retired-child")
        return 0

    client.wait.side_effect = retire
    if order == "surviving_child":
        clock = Mock()
        clock.monotonic.side_effect = range(20)
        monkeypatch.setattr(worker, "time", clock)
        with pytest.raises(ValueError, match="survived shutdown"):
            worker.exchange(client, command, evidence.PROMPT)
        return
    report = worker.exchange(client, command, evidence.PROMPT)
    evidence.verify_events(
        report["events"], dict(thread_id="thread", turn_id="turn"), command, 124, direct_output="", interrupted=True
    )
    assert report["timeout"]["pids"] == (11, 12)
    assert report["timeout"]["after_timeout"] == []
    assert report["timeout"]["request"]["timeoutMs"] == 400
    stop = report["interruption"]
    assert stop["at_interrupt"] == [21, 22] and stop["after_shutdown"] == []
    assert (
        json.loads(client.stdin.write.call_args.args[0])
        == stop["request"]
        == {"id": 5, "method": "turn/interrupt", "params": {"threadId": "thread", "turnId": "turn"}}
    )


@pytest.mark.parametrize(
    "change", ["target", "status", "return", "missing", "finished", "early", "wrong_tool", "delta"]
)
def test_interrupted_turn_needs_both_acknowledgement_and_terminal_event(change):
    rows, command, completion = interrupted_events()

    def check():
        evidence.verify_events(
            rows, dict(thread_id="thread", turn_id="turn"), command, 124, direct_output="", interrupted=True
        )

    check()
    rows[-2:] = reversed(rows[-2:])
    check()
    if change == "target":
        rows[-2]["params"]["threadId"] = "other"
    elif change == "status":
        rows[-2]["params"]["turn"]["status"] = "completed"
    elif change == "return":
        rows[-1]["result"] = {"ok": True}
    elif change == "missing":
        rows.pop()
    elif change == "finished":
        rows.insert(8, completion)
    elif change == "early":
        rows.insert(7, rows.pop())
    elif change == "wrong_tool":
        rows[7]["params"]["item"]["command"] = "true"
    else:
        rows.insert(8, dict(method="item/agentMessage/delta", params={}))
    with pytest.raises(ValueError):
        check()


@pytest.mark.parametrize(
    "change", ["timer", "timeout", "turn", "pids", "child", "elapsed", "duration", "survivor", "foreign", "duplicates"]
)
def test_interruption_preserves_pid_observations_and_requires_shutdown(change):
    request = dict(
        command=["/bin/bash", "-c", "sleep 25 & echo $$ $! > timeout.pid; wait"],
        cwd="/workspace/project",
        sandboxPolicy=dict(type="externalSandbox", networkAccess="restricted"),
        timeoutMs=400,
    )
    timeout = dict(request=request, elapsed_ms=408, pids=[10, 11], after_timeout=[])
    target = dict(threadId="thread", turnId="turn")
    stop = dict(
        request=dict(id=5, method="turn/interrupt", params=target),
        elapsed_ms=920,
        pids=[14, 15],
        at_interrupt=[14, 15],
        after_shutdown=[],
    )

    def check():
        evidence.verify_cleanup(dict(interruption=stop, timeout=timeout), dict(thread_id="thread", turn_id="turn"))

    check()
    stop["at_interrupt"] = []
    check()
    if change == "timer":
        request["timeoutMs"] = 1000
    elif change == "timeout":
        timeout["after_timeout"] = [10]
    elif change == "turn":
        target["turnId"] = "other"
    elif change == "pids":
        stop["pids"] = [14, 14]
    elif change == "child":
        stop["pids"] = [True, 15]
    elif change == "elapsed":
        timeout["elapsed_ms"] = 399
    elif change == "duration":
        stop["elapsed_ms"] = 25000
    elif change == "survivor":
        stop["after_shutdown"] = [15]
    elif change == "foreign":
        stop["at_interrupt"] = [16]
    else:
        stop["at_interrupt"] = [15, 15]
    with pytest.raises(ValueError):
        check()


@pytest.mark.parametrize(
    "change", ["active", "reason", "exit", "size", "container", "label", "remaining", "error", "job", "endpoint"]
)
def test_replay_checks_process_tree_and_final_container_query(tmp_path, change):
    stage = dict(token="a" * 32, container_id="b" * 64)
    prefix = ["docker", "--host", "offline", "--config", "local"]
    launch = [
        *prefix,
        "container",
        "exec",
        "--user=65534:65534",
        stage["container_id"],
        "python",
        "-I",
        "-B",
        "/tmp/benchmark-inputs/worker.py",
    ]
    query = [
        *prefix,
        "container",
        "ls",
        "--all",
        "--no-trunc",
        "--filter",
        "label=org.ai-skills-benchmarked.qualification=" + stage["token"],
        "--format",
        "{{.ID}}",
    ]
    job: dict[str, object] = dict(
        windows_job=True,
        assigned_before_resume=True,
        kill_on_close=True,
        termination_reason=None,
        job_active_processes_after_cleanup=0,
        exit_code=0,
        output_bytes=300,
    )
    final = dict(job, output_bytes=0)
    stdout = tmp_path / "003-owned-identities.stdout.native"
    stderr = tmp_path / "003-owned-identities.stderr.native"
    stdout.touch()
    stderr.touch()

    def check():
        # A heartbeat started second but finished before the worker.
        journal = [
            dict(argv=[*prefix, "container", "inspect", stage["container_id"]], process=final),
            dict(argv=launch, process=job),
            dict(argv=query, process=final),
        ]
        (tmp_path / "processes.json").write_text(json.dumps(journal))
        controller.verify_processes(tmp_path / "001-commands.stdout.native", stage, 300)

    check()
    if change == "active":
        job["job_active_processes_after_cleanup"] = 1
    elif change == "reason":
        job["termination_reason"] = "timeout"
    elif change == "exit":
        final["exit_code"] = 1
    elif change == "size":
        job["output_bytes"] = 299
    elif change == "container":
        launch[8] = "c" * 64
    elif change == "label":
        query[-3] = "label=other"
    elif change == "remaining":
        stdout.write_text(stage["container_id"])
    elif change == "error":
        stderr.write_text("unavailable")
    elif change == "job":
        final["kill_on_close"] = False
    else:
        query[2] = "different"
    with pytest.raises(ValueError):
        check()
