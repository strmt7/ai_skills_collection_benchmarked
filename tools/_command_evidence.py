"""Reconcile command results across the app server, event stream and tool return."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import qualify_trial_context as native
from _trial_transcript import strict_json
from _worker_request_check import check_baseline
from qualify_worker_discovery import COMMAND_WARNING as WARNING
from qualify_worker_discovery import PROFILE, PROJECT, VERSION, verify_discovery

EXPECTED = "/workspace/project\nqualification-730281\n"
PROMPT = "Run the project check and report its result."
INTERRUPT_COMMAND = "sleep 25 & echo $$ $! > child.pid; wait"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def verify_return(items: list[Any], command: str, code: int, *, output: str = EXPECTED) -> None:
    """A completed script can contain an unsuccessful child command."""
    call, returned = items
    require(
        call
        == {
            "type": "custom_tool_call",
            "name": "exec",
            "namespace": "functions",
            "call_id": "call_fixture",
            "id": "ctc_fixture",
            "status": "completed",
            "input": f'text(await tools.exec_command({{cmd:"{command}",login:false}}))',
        }
        and returned["type"] == "custom_tool_call_output"
        and returned["call_id"] == call["call_id"],
        "Unexpected command or unmatched tool return",
    )
    header, payload = returned["output"]
    require(
        header["type"] == payload["type"] == "input_text"
        and re.fullmatch(r"Script completed\nWall time \d+(\.\d+)? seconds\nOutput:\n", header["text"]) is not None,
        "Expected a completed script",
    )
    result = strict_json(payload["text"])
    require(
        type(result["exit_code"]) is int
        and result["exit_code"] == code
        and result["output"] == output
        and "session_id" not in result,
        "Wrong nested command result",
    )


def verify_events(
    events: list[Any],
    metadata: dict[str, Any],
    command: str,
    code: int,
    *,
    prompt: str = PROMPT,
    output: str = EXPECTED,
    direct_output: str = EXPECTED,
    interrupted: bool = False,
) -> None:
    replies: list[dict[str, Any]] = []
    items: list[tuple[str, dict[str, Any]]] = []
    turns: list[tuple[str, str]] = []
    thread, turn = metadata["thread_id"], metadata["turn_id"]
    for row in events:
        require("error" not in row, "Unexpected app-server error")
        if "id" in row:
            require(
                type(row["id"]) is int and row["id"] == len(replies) + 1 and "method" not in row,
                "Unexpected command reply",
            )
            if row["id"] == 5:
                require(interrupted and len(items) == 3 and row["result"] == {}, "Unexpected interrupt acknowledgement")
            replies.append(row["result"])
            continue
        method, params = row["method"], row["params"]
        if interrupted:
            require(len(turns) < 2 and method != "item/agentMessage/delta", "Unexpected output on cancelled turn")
        if "threadId" in params:
            require(params["threadId"] == thread, "Mismatched command thread")
        if "turnId" in params:
            require(params["turnId"] == turn, "Mismatched event turn")
        if method in ("item/started", "item/completed"):
            require(
                turns == [("turn/started", "inProgress")] and params["threadId"] == thread and params["turnId"] == turn,
                "Mismatched command turn",
            )
            items.append((method, params["item"]))
        elif method in ("turn/started", "turn/completed"):
            require(
                (len(replies) == 4 or (interrupted and len(replies) == 5 and method == "turn/completed"))
                and params["threadId"] == thread
                and params["turn"]["id"] == turn
                and params["turn"]["error"] is None,
                "Mismatched turn result",
            )
            turns.append((method, params["turn"]["status"]))
        elif method == "configWarning":
            require(params == {"summary": WARNING, "details": None}, "Unexpected client warning")
        elif method == "remoteControl/status/changed":
            require(params["status"] == "disabled", "Unexpected remote status")
        else:
            require(
                method
                in {"thread/started", "thread/status/changed", "account/rateLimits/updated", "item/agentMessage/delta"},
                "Unexpected command event",
            )
    require(len(replies) == (5 if interrupted else 4), "Incomplete app-server response")
    init, direct, session, started = replies[:4]
    require(
        init["codexHome"] == PROFILE
        and init["platformOs"] == "linux"
        and init["userAgent"].startswith(f"trial-qualification/{VERSION} ")
        and session["thread"]["id"] == thread
        and session["thread"]["ephemeral"] is True
        and session["thread"]["path"] is None
        and session["instructionSources"] == []
        and session["approvalPolicy"] == "never"
        and session["modelProvider"] == "trial_provider"
        and session["cwd"] == PROJECT
        and session["model"] == native.MODEL
        and session["reasoningEffort"] == native.REASONING_EFFORT
        and started["turn"]["id"] == turn
        and started["turn"]["status"] == "inProgress",
        "Unexpected command context",
    )
    require(
        native.same_json(direct, {"exitCode": code, "stdout": direct_output, "stderr": ""}),
        "Wrong direct command result",
    )
    if interrupted:
        verify_cancelled_items(items, turns, command, prompt)
        return
    require(
        turns == [("turn/started", "inProgress"), ("turn/completed", "completed")]
        and events[-1]["method"] == "turn/completed",
        "Incomplete command turn",
    )
    expected = ("userMessage", "commandExecution", "agentMessage")
    require(
        [(method, item["type"]) for method, item in items]
        == [(method, kind) for kind in expected for method in ("item/started", "item/completed")],
        "Unexpected command item sequence",
    )
    for (_, start), (_, end) in zip(items[::2], items[1::2], strict=True):
        require(bool(start["id"]) and start["id"] == end["id"], "Unmatched item completion")
    start, end = items[2][1], items[3][1]
    require(
        items[1][1]["content"] == [{"type": "text", "text": prompt, "text_elements": []}]
        and items[5][1]["text"] == "Scripted prompt control complete."
        and start["command"] == end["command"] == f"/bin/bash -c '{command}'"
        and start["cwd"] == end["cwd"] == PROJECT
        and bool(start["processId"])
        and start["processId"] == end["processId"]
        and start["status"] == "inProgress"
        and start["exitCode"] is None
        and end["status"] == ("failed" if code else "completed")
        and type(end["exitCode"]) is int
        and end["exitCode"] == code
        and end["aggregatedOutput"] == output,
        "Wrong command execution event",
    )


def verify_cancelled_items(
    items: list[tuple[str, dict[str, Any]]], turns: list[tuple[str, str]], command: str, prompt: str
) -> None:
    require(turns == [("turn/started", "inProgress"), ("turn/completed", "interrupted")], "Wrong interrupt status")
    require(
        [(method, item["type"]) for method, item in items]
        == [("item/started", "userMessage"), ("item/completed", "userMessage"), ("item/started", "commandExecution")],
        "Wrong interrupted command sequence",
    )
    user, completed, started = (item for _, item in items)
    require(
        bool(user["id"])
        and user["id"] == completed["id"]
        and user["content"] == completed["content"] == [{"type": "text", "text": prompt, "text_elements": []}]
        and bool(started["id"])
        and started["command"] == f"/bin/bash -c '{command}'"
        and started["cwd"] == PROJECT
        and bool(started["processId"])
        and started["status"] == "inProgress"
        and started["exitCode"] is None,
        "Wrong interrupted command",
    )


def verify_interruption(record: dict[str, Any], seen: native.RequestIds) -> tuple[str, list[dict[str, Any]]]:
    """An acknowledged cancellation is distinct from a process shutting down."""
    (raw,) = record["requests"]
    first = strict_json(raw)
    require(first["stream"] is True and first.get("tools", []) == [], "Unexpected interruption tools")
    settings = native.comparable_settings(first, seen)
    messages = native.semantic_messages(first["input"], Path(PROFILE))
    check_baseline(messages, PROMPT)
    metadata = first["client_metadata"]
    verify_events(record["events"], metadata, INTERRUPT_COMMAND, 124, direct_output="", interrupted=True)
    verify_cleanup(record, metadata)
    return settings, messages


def verify_cleanup(record: dict[str, Any], metadata: dict[str, Any]) -> None:
    timeout, stop = record["timeout"], record["interruption"]
    target = {"threadId": metadata["thread_id"], "turnId": metadata["turn_id"]}
    require(
        native.same_json(stop["request"], {"id": 5, "method": "turn/interrupt", "params": target}),
        "Wrong interrupt target",
    )
    require(
        native.same_json(
            timeout["request"],
            {
                "command": ["/bin/bash", "-c", "sleep 25 & echo $$ $! > timeout.pid; wait"],
                "cwd": PROJECT,
                "sandboxPolicy": {"type": "externalSandbox", "networkAccess": "restricted"},
                "timeoutMs": 400,
            },
        ),
        "Wrong timeout command",
    )
    for observation in (timeout, stop):
        pair = observation["pids"]
        require(
            isinstance(pair, list)
            and len(pair) == 2
            and all(type(pid) is int and pid > 1 for pid in pair)
            and pair[0] != pair[1],
            "Invalid process pair",
        )
    observed = stop["at_interrupt"]
    require(
        isinstance(observed, list)
        and all(type(pid) is int and pid in stop["pids"] for pid in observed)
        and len(set(observed)) == len(observed)
        and timeout["after_timeout"] == []
        and stop["after_shutdown"] == [],
        "Command cleanup failed",
    )
    require(
        type(timeout["elapsed_ms"]) is int
        and type(stop["elapsed_ms"]) is int
        and 400 <= timeout["elapsed_ms"] <= stop["elapsed_ms"] < 20000,
        "Invalid command duration",
    )


def verify_case(
    record: dict[str, Any],
    code: int,
    seen: native.RequestIds,
    *,
    command: str | None = None,
    prompt: str = PROMPT,
    output: str = EXPECTED,
    direct_output: str = EXPECTED,
) -> tuple[str, list[dict[str, Any]]]:
    command = command or "pwd && cat fixture.txt" + (" && exit 17" if code else "")
    first, second = map(strict_json, record["requests"])
    before, after = first.pop("input"), second.pop("input")
    require(
        first["stream"] is True
        and first.get("tools", []) == []
        and native.same_json(first, second)
        and native.same_json(before, after[:-2]),
        "Command request changed",
    )
    first["input"] = before
    settings = native.comparable_settings(first, seen)
    messages = native.semantic_messages(before, Path(PROFILE))
    check_baseline(messages, prompt)
    verify_return(after[-2:], command, code, output=output)
    verify_events(
        record["events"],
        first["client_metadata"],
        command,
        code,
        prompt=prompt,
        output=output,
        direct_output=direct_output,
    )
    return settings, messages


def verify(raw: bytes, inventory: dict[str, str]) -> dict[str, Any]:
    """Require success, failure and cancellation in distinct native sessions."""
    try:
        lines = raw.splitlines()
        require(strict_json(lines[0]) == inventory, "Command worker inputs differ")
        counts = verify_discovery(b"\n".join(lines[1:-3]), None, command_worker=True)
        seen: native.RequestIds = set()
        success = verify_case(strict_json(lines[-3]), 0, seen)
        failure = verify_case(strict_json(lines[-2]), 17, seen)
        record = strict_json(lines[-1])
        cancelled = verify_interruption(record, seen)
        require(
            native.same_json(success, failure) and native.same_json(success, cancelled), "Command conditions differ"
        )
    except (AttributeError, IndexError, KeyError, TypeError) as error:
        raise ValueError("Malformed command evidence") from error
    return {
        "inventory": counts,
        "sessions": 3,
        "direct_timeout_exit_code": 124,
        "turn_status": "interrupted",
        "pids_present_at_interrupt": len(record["interruption"]["at_interrupt"]),
        "remaining_after_timeout": 0,
        "remaining_after_shutdown": 0,
        "direct_and_nested_exit_codes": [0, 17],
        "cwd": PROJECT,
    }
