"""Recompute the Windows shell path qualification from bounded native tool returns."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHELL_CASES = (
    "foreground",
    "parser_error",
    "native_exit",
    "dependency",
    "yielded",
    "poll",
    "explicit_nonlogin",
    "tty",
)
FINISHED_EXITS = (0, 1, 7, 0, None, 0, 0, 0)
MARKERS = {
    "foreground": "SHELL_READY_013E",
    "poll": "SHELL_WAITED_542A",
    "explicit_nonlogin": "SHELL_RECOVERED_845B",
    "tty": "SHELL_TTY_26F3",
}


def number(output: str, pattern: str) -> int | None:
    match = re.search(pattern, output, re.IGNORECASE)
    return int(match[1]) if match else None


def status(record: dict) -> dict:
    outputs = record["tool_returns"]
    labels = [result["label"] for result in outputs]
    if labels != list(SHELL_CASES[: len(labels)]) or len(outputs) not in (1, len(SHELL_CASES)):
        raise ValueError("Unexpected native shell control sequence")
    exits = []
    sessions = []
    for item in outputs:
        output = item["native_output"]
        raw = output.encode("utf-8")
        if len(raw) > 4096 or hashlib.sha256(raw).hexdigest() != item["result_sha256"]:
            raise ValueError("Native shell output differs from the recorded bytes")
        exits.append(number(output, r"\bexited with code\s+(-?\d+)\b"))
        sessions.append(number(output, r"\bsession ID\s+(\d+)\b"))
    program_completed = tuple(exits) == FINISHED_EXITS
    has_markers = all(MARKERS.get(row["label"], "") in row["native_output"] for row in outputs)
    invoked_poll = record["polled_session_id"]
    single_session_round_trip = len(sessions) == 8 and sessions[4] is not None and sessions[4] == invoked_poll
    requires_held_session = len(sessions) < 6 or (
        sessions[4] is not None and invoked_poll == sessions[4] and sessions[5] == sessions[4]
    )
    if program_completed:
        if not (has_markers and single_session_round_trip and sum(value is not None for value in sessions) == 1):
            raise ValueError("Completed control lacks matching native shell output")
        if re.search(r"(?m)^pytest \d", outputs[3]["native_output"]) is None:
            raise ValueError("Completed control lacks the pinned dependency check")
    elif not (
        all(code is None for code in exits)
        and all(session is not None for session in sessions)
        and requires_held_session
        and not any(marker in result["native_output"] for result in outputs for marker in MARKERS.values())
    ):
        raise ValueError("Unfinished control does not match the recorded shell behavior")
    if record["owned_processes_after_cleanup"] != 0:
        raise ValueError("The controller did not prove the job stopped")
    return {
        "workspace_units": record["workspace_units"],
        "tool_calls": len(outputs),
        "native_exits": sum(code is not None for code in exits),
        "all_shell_controls_passed": program_completed,
    }


def main() -> int:
    review = json.loads((HERE / "review.json").read_bytes())
    raw = (HERE / "observations.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != review["artifacts"]["observations.json"]:
        raise ValueError("Path observation evidence digest differs")
    document = json.loads(raw)
    cases = document["before"]
    outcomes = [status(case) for case in cases]
    recovery = document["recovery"]
    resolved = status(recovery)
    if (
        [item["workspace_units"] for item in outcomes] != [90, 170, 190, 201, 205, 240]
        or [item["all_shell_controls_passed"] for item in outcomes] != [True, True, False, False, False, False]
        or not resolved["all_shell_controls_passed"]
        or recovery["requested_workspace_units"] != 240
        or not recovery["storage_checks_bind_selected_scratch"]
        or recovery["workspace_units"] >= recovery["requested_workspace_units"]
    ):
        raise ValueError("Native observations do not support the diagnosed path failure and recovery")
    if (
        review["path_limit_utf16_with_null"] != 228
        or document["formal_checks"]["context"] != 21
        or document["formal_checks"]["black"] != 11
        or document["formal_checks"]["qualified_entry_case_count"] != 19
    ):
        raise ValueError("Native path or boundary qualification scope differs")
    print(json.dumps({"ok": True, "before": outcomes, "recovery": resolved}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
