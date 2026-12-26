"""Matched single-response Muse studies. No network, model launch or code execution."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

MODEL_SHA256 = "052ff4208b4031506f996b64a21630374c47418e45a3639eb3a6faed67118396"
MAX_TOKENS = 4096
ARMS = ("default", "collection")
Pair = dict[str, dict[str, bool]]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def options(model: str) -> dict[str, Any]:
    """Bind the owner-approved deployment without publishing host configuration."""
    if not isinstance(model, str) or sha256(model.encode()) != MODEL_SHA256:
        raise ValueError("Unexpected deployment")
    return {"model": model, "reasoning_effort": "xhigh", "stream": False, "max_tokens": MAX_TOKENS}


def read_model(path: Path) -> str:
    with checked_path(path).open("rb") as stream:
        return stream.read(256).decode().strip()


def paired_outcome(left: bool | None, right: bool | None) -> str:
    if left is None or right is None:
        return "unresolved"
    if left == right:
        return "ties"
    return "wins" if left else "losses"


def encode(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"), sort_keys=True).encode()


def completion(raw: bytes) -> tuple[bytes, dict[str, Any]]:
    """Only final text reaches the isolated evaluator. Retain truncated and empty replies."""
    response = strict_json(raw)
    choices = response["choices"]
    options(response["model"])
    if not isinstance(choices, list) or len(choices) != 1:
        raise ValueError("Unexpected model or answer count")
    choice = choices[0]
    message, finish = choice["message"], choice["finish_reason"]
    text = message["content"]
    if text is None and finish == "length":
        text = ""
    if (
        not isinstance(text, str)
        or message["role"] != "assistant"
        or message.get("tool_calls")
        or finish not in ("stop", "length")
    ):
        raise ValueError("Expected one text completion")
    usage = response["usage"]
    prompt, generated = usage["prompt_tokens"], usage["completion_tokens"]
    if type(prompt) is not int or prompt <= 0 or type(generated) is not int or not 0 <= generated <= MAX_TOKENS:
        raise ValueError("Invalid token usage")
    return text.encode(), {
        "model": response["model"],
        "finish_reason": finish,
        "prompt_tokens": prompt,
        "generated_tokens": generated,
        "transcript_sha256": sha256(raw),
    }


def compare(pairs: list[Pair], metric: str) -> dict[str, Any]:
    """Compute percentages over the same observed pairs, with worst/best bounds over all assignments."""
    counts: Counter[str] = Counter(wins=0, losses=0, ties=0, unresolved=0, default=0, collection=0)
    for pair in pairs:
        left, right = (pair.get(arm, {}).get(metric) for arm in ARMS)
        counts[paired_outcome(right, left)] += 1
        if left is not None and right is not None:
            counts["default"] += left
            counts["collection"] += right
    pending = counts["unresolved"]
    measured = len(pairs) - pending
    net = counts["wins"] - counts["losses"]
    return {
        **counts,
        "measured_pairs": measured,
        "percent": {arm: round(100 * counts[arm] / measured, 2) if measured else None for arm in ARMS},
        "delta_pp": round(100 * net / measured, 2) if measured else None,
        "possible_full_delta_pp": [round(100 * (net + n) / len(pairs), 2) for n in (-pending, pending)],
    }


def save(plan: dict[str, Any], requests: list[bytes], directory: Path) -> dict[str, Any]:
    """Create a fresh private directory. Never replace an earlier assignment."""
    folder = checked_path(directory)
    folder.mkdir(parents=True)
    for position, body in enumerate(requests, 1):
        (folder / f"{position:03d}.request.json").write_bytes(body)
    raw = encode(plan)
    (folder / "plan.json").write_bytes(raw)
    return {"plan_sha256": sha256(raw), "requests": len(requests)}
