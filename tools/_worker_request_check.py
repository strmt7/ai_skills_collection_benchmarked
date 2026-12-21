"""Reconcile scripted first requests against a verified installed skill."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path
from typing import Any
from uuid import UUID

import qualify_trial_context as native
from _trial_transcript import strict_json

PHASES = (
    "empty",
    "replay",
    "neutral",
    "hidden",
    "exposed",
    "installed",
    "active",
    "disabled",
    "visible",
    "documented",
    "muted",
    "removed",
    "restored",
)
SOURCES = ("_worker_prompt_probe.py", "_trial_prompt_peer.py", "_trial_transcript.py")
PROJECT = "/workspace/project"

# Codex 0.179.0, scripted Linux worker only. Requalify all three independently
# when the client, runtime or declared settings change. See artifacts/research/2026-12-16/worker-baseline.
BASELINE_SHA256 = {
    "instructions_and_tools": "0966680ca77274ecd63a2b0d6d89a19ed31247d0d85ad728a7e45db94a60d1e6",
    "workspace": "81a026f6494428885cdfeb337beb1f9d3992b2e9e12caf4003a8e0354f5a3444",
    "settings": "905a2256fd7830e8e402a0107c8bbe0245d00c0db27e30fd4a8c33d27ee439a5",
}


def check_profile(items: list[dict[str, Any]], settings: dict[str, Any]) -> None:
    """Detect shared drift against the pinned client even when both workers agree."""
    workspace = items[-2]
    content = workspace["content"][0]
    text = content["text"]
    days = re.findall(r"^  <current_date>([0-9]{4}-[0-9]{2}-[0-9]{2})</current_date>$", text, re.MULTILINE)
    if len(days) != 1:
        raise ValueError("Expected one baseline date")
    try:
        date.fromisoformat(days[0])
    except ValueError as error:
        raise ValueError("Invalid baseline date") from error

    # Only the cross-run profile ignores the date. Within a pair compare the original messages.
    normalized = text.replace(f"<current_date>{days[0]}</current_date>", "<current_date>DATE</current_date>", 1)
    parts = {
        "instructions_and_tools": items[:-2],
        "workspace": {**workspace, "content": [{**content, "text": normalized}]},
        "settings": settings,
    }
    for name, value in parts.items():
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        if hashlib.sha256(encoded.encode()).hexdigest() != BASELINE_SHA256[name]:
            raise ValueError(f"Unexpected baseline {name} for the pinned client")


def verify_events(events: str, thread: str) -> None:
    """An exit code of zero can include startup errors or an unavailable tool."""
    rows = [strict_json(line) for line in events.splitlines()]
    expected = [
        {"type": "thread.started", "thread_id": thread},
        {"type": "turn.started"},
        {
            "type": "item.completed",
            "item": {"id": "item_0", "type": "agent_message", "text": "Scripted prompt control complete."},
        },
        {
            "type": "turn.completed",
            "usage": dict.fromkeys(
                (
                    "input_tokens",
                    "cached_input_tokens",
                    "cache_write_input_tokens",
                    "output_tokens",
                    "reasoning_output_tokens",
                ),
                0,
            ),
        },
    ]
    if not native.same_json(rows, expected):
        raise ValueError("Unexpected client events in scripted control")


def check_baseline(items: list[dict[str, Any]], prompt_text: str) -> None:
    """Require the clean user prompt, Linux workspace and a single-agent tool set."""
    prompt = {
        "type": "message",
        "role": "user",
        "content": [{"type": "input_text", "text": prompt_text}],
    }
    rows = [m for m in items if m.get("role") == "user"]
    if len(rows) != 2 or items[-2] is not rows[0] or not native.same_json(items[-1], prompt):
        raise ValueError("Unexpected baseline user instructions")
    content = rows[0].get("content")
    if (
        not isinstance(content, list)
        or len(content) != 1
        or not isinstance(content[0], dict)
        or not isinstance(content[0].get("text"), str)
        or not content[0]["text"].startswith(f"<environment_context>\n  <cwd>{PROJECT}</cwd>\n")
    ):
        raise ValueError("Unexpected baseline workspace")
    text = "\n".join(str(m.get("content")) for m in items)
    if any(
        token in text for token in ("<skill>", "<skills_instructions>", "<INSTRUCTIONS>", "ISOLATED_DOCUMENT_73428")
    ):
        raise ValueError("Baseline contains an intervention")
    declared = [m.get("tools") for m in items if m.get("type") == "additional_tools"]
    if len(declared) != 1 or not isinstance(declared[0], list):
        raise ValueError("Expected one native tool declaration")
    actual = []
    for group in declared[0]:
        if not isinstance(group, dict) or not isinstance(group.get("tools"), list):
            raise ValueError("Invalid native tool group")
        for tool in group["tools"]:
            if not isinstance(tool, dict):
                raise ValueError("Invalid tool")
            actual.append((group.get("name"), tool.get("name")))
    if actual != [
        ("functions", "exec"),
        ("functions", "wait"),
        ("functions", "send_message_to_user_async"),
        ("clock", "sleep"),
    ]:
        raise ValueError("Unexpected single-agent tool roster")


def observations(
    raw: bytes, phases: tuple[str, ...], seen: native.RequestIds
) -> tuple[dict[str, list[dict[str, Any]]], str]:
    """Keep the installation fixed within each worker and all sessions distinct."""
    records = [strict_json(line) for line in raw.splitlines()]
    if len(records) != len(phases):
        raise ValueError("Incomplete request control")
    messages = {}
    settings = set()
    for phase, record in zip(phases, records, strict=True):
        if (
            not isinstance(record, dict)
            or set(record) != {"phase", "raw", "events"}
            or record["phase"] != phase
            or not isinstance(record["raw"], str)
            or not isinstance(record["events"], str)
        ):
            raise ValueError("Request phase differs from the frozen order")
        request = strict_json(record["raw"])
        if (
            not isinstance(request, dict)
            or request.get("stream") is not True
            or request.get("tools", []) != []
            or not isinstance(request.get("input"), list)
            or not all(isinstance(item, dict) for item in request["input"])
        ):
            raise ValueError("Invalid first request")
        settings.add(native.comparable_settings(request, seen))
        verify_events(record["events"], request["prompt_cache_key"])
        messages[phase] = native.semantic_messages(request["input"], Path("/workspace/profile"))
    if len(settings) != 1:
        raise ValueError("Native settings changed between conditions")
    return messages, settings.pop()


def independent_settings(raw: str) -> tuple[str, dict[str, Any]]:
    """Separate the two consistent installation fields validated by comparable_settings."""
    settings = strict_json(raw)
    meta = settings["client_metadata"]
    identity = meta.pop("x-codex-installation-id")
    turn = meta["x-codex-turn-metadata"]
    if turn.pop("installation_id") != identity or str(UUID(identity)) != identity:
        raise ValueError("Invalid installation identity")
    return identity, settings


NEUTRAL = "Review the project changes and explain what checks are needed before merging. Do not edit."
# The pinned client lists names and short paths. No description or skill body belongs here.
HEADER = """<skills_instructions>
## Skills
A skill is a set of local instructions to follow that is stored in a `SKILL.md` file. Below is the list of skills that can be used. Each entry includes a name and a short path that can be expanded into an absolute path using the skill roots table.
### Skill roots
- `r0` = `/workspace/project/.agents/skills`
### Available skills
"""


def listing(names: list[str]) -> str:
    return (
        HEADER + "".join(f"- {name}: (file: r0/{name}/SKILL.md)\n" for name in sorted(names)) + "</skills_instructions>"
    )


def verify_listing(items: list[dict[str, Any]], base: list[dict[str, Any]], names: list[str], phase: str) -> None:
    """Compare every message after subtracting one exact list from its developer message."""
    expected = {"type": "input_text", "text": listing(names)}
    stripped = []
    matches = 0
    for row in items:
        content = row.get("content")
        if (
            row.get("role") == "developer"
            and row.get("type") == "message"
            and isinstance(content, list)
            and content
            and native.same_json(content[0], expected)
        ):
            matches += 1
            row = {**row, "content": content[1:]}
        stripped.append(row)
    if matches != 1 or not native.same_json(stripped, base):
        raise ValueError(f"Incorrect skill exposure during {phase}")


def with_document(base: list[dict[str, Any]], document: str) -> list[dict[str, Any]]:
    doc = f"# AGENTS.md instructions for {PROJECT}\n\n<INSTRUCTIONS>\n{document}\n</INSTRUCTIONS>"
    addition = {"type": "input_text", "text": doc}
    return [*base[:-2], {**base[-2], "content": [addition, *base[-2]["content"]]}, base[-1]]


def verify(raw: bytes, skill: str, entry: bytes, *, clean: bytes, names: list[str], document: bytes) -> dict[str, Any]:
    """Require both explicit activation and accurate availability on a neutral request."""
    seen: native.RequestIds = set()
    messages, settings = observations(raw, PHASES, seen)
    base = messages["empty"]
    check_baseline(base, f"Use ${skill} to review the request. Do not edit.")
    if skill not in names or len(set(names)) != len(names) or len(names) < 2:
        raise ValueError("Invalid expected skills")
    neutral = [*base[:-1], {**base[-1], "content": [{"type": "input_text", "text": NEUTRAL}]}]
    comparison, independent = observations(clean, PHASES[:3], seen)
    fresh_id, fresh = independent_settings(independent)
    staged_id, staged = independent_settings(settings)
    if fresh_id == staged_id or not native.same_json(fresh, staged):
        raise ValueError("Expected distinct installations and equivalent client settings")
    if not all(native.same_json(items, neutral if phase == "neutral" else base) for phase, items in comparison.items()):
        raise ValueError("Package-free messages differ from the staged baseline")
    check_profile(base, staged)
    exposed = with_document(base, "ISOLATED_DOCUMENT_73428")
    documented = with_document(neutral, document.decode())
    body = f"<skill>\n<name>{skill}</name>\n<path>{PROJECT}/.agents/skills/{skill}/SKILL.md</path>\n{entry.decode()}\n</skill>"
    active = [*base, {"type": "message", "role": "user", "content": [{"type": "input_text", "text": body}]}]
    for phase, items in messages.items():
        if phase in ("visible", "muted", "documented"):
            visible = [n for n in names if phase != "muted" or n != skill]
            verify_listing(items, documented if phase == "documented" else neutral, visible, phase)
            continue
        expected = {"active": active, "exposed": exposed, "neutral": neutral, "restored": neutral}.get(phase, base)
        if not native.same_json(expected, items):
            raise ValueError(f"Unplanned message difference during {phase}")
    return {
        "skill": skill,
        "neutral_request": {
            "listed": len(names),
            "listing_bytes": len(listing(names).encode()),
            "document_bytes": len(document),
            "document_sha256": hashlib.sha256(document).hexdigest(),
            "listing_sha256": hashlib.sha256(listing(names).encode()).hexdigest(),
        },
        "entry_sha256": hashlib.sha256(entry).hexdigest(),
        "distinct_sessions": len(messages) + len(comparison),
        "requested_model": native.MODEL,
        "requested_effort": native.REASONING_EFFORT,
        "source_sha256": {
            name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in (*SOURCES, Path(__file__).name, "qualify_trial_context.py")
        },
    }
