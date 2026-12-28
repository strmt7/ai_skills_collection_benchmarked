"""Matched single-response Muse studies. No network, model launch or code execution."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Iterable, Iterator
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


def pinned(path: Path, expected: str) -> bytes:
    with checked_path(path).open("rb") as stream:
        raw = stream.read(8 * 1024**2 + 1)
    if len(raw) > 8 * 1024**2 or sha256(raw) != expected:
        raise ValueError("Unbound input")
    return raw


def read_metadata(path: Path) -> dict[str, Any]:
    with checked_path(path).open("rb") as stream:
        data = stream.read(8193)
    if len(data) > 8192:
        raise ValueError("Excessive metadata")
    meta = strict_json(data)
    if not isinstance(meta, dict) or type(meta["position"]) is not int:
        raise ValueError("Invalid metadata")
    return meta


def bound_records(
    directory: Path, responses: Path, plan: dict[str, Any], requests: Iterable[bytes], *, allow_missing: bool = False
) -> Iterator[tuple[int, bytes, dict[str, Any]]]:
    """Bind each original response to its exact position, request, plan and deployment."""
    plan_hash = sha256(encode(plan))
    seen: set[str] = set()
    for n, body in enumerate(requests, 1):
        digest = sha256(body)
        pinned(directory / f"{n:03d}.request.json", digest)
        item = responses / f"{n:03d}.meta.json"
        response = responses / f"{n:03d}.response.json"
        if allow_missing and not item.exists():
            if response.exists():
                raise ValueError("Missing response metadata")
            continue
        meta = read_metadata(item)
        if (
            meta["position"] != n
            or meta["plan_sha256"] != plan_hash
            or meta["request_sha256"] != digest
            or meta["resolved"] != plan["options"]["model"]
            or meta["response_sha256"] in seen
        ):
            raise ValueError("Unexpected or reused response")
        seen.add(meta["response_sha256"])
        yield n, pinned(response, meta["response_sha256"]), meta


def bound_replies(
    directory: Path, responses: Path, plan: dict[str, Any], requests: list[bytes], *, allow_missing: bool = False
) -> dict[int, bytes]:
    records = bound_records(directory, responses, plan, requests, allow_missing=allow_missing)
    return {n: raw for n, raw, _ in records}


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


def progress(plan: dict[str, Any], replies: dict[int, bytes]) -> dict[str, Any]:
    """Track gaps without revealing grades during collection. Both studies use adjacent pairs."""
    schedule = plan["schedule"]
    missing = []
    pairs = 0
    usage = {a: Counter(received=0, prompt_tokens=0, generated_tokens=0, truncated=0) for a in ARMS}
    for slot in schedule:
        n = slot["position"]
        if n not in replies:
            missing.append(n)
            continue
        _, meta = completion(replies[n])
        counts = usage[slot["condition"]]
        counts["received"] += 1
        counts["truncated"] += meta["finish_reason"] == "length"
        for key in ("prompt_tokens", "generated_tokens"):
            counts[key] += meta[key]
        if n % 2 == 0 and n - 1 in replies:
            pairs += 1
    return {
        "plan_sha256": sha256(encode(plan)),
        "assigned_pairs": len(schedule) // 2,
        "complete_pairs": pairs,
        "complete": not missing,
        "missing_positions": missing,
        "usage": usage,
    }


def paired_status(rows: Iterable[dict[str, tuple[str, bool]]]) -> list[dict[str, Any]]:
    """Cross-tabulate matched verdicts. Truncation is an observation, never a score override."""
    groups: dict[tuple[str, str], Counter[str]] = {}
    for pair in rows:
        left, right = pair["default"], pair["collection"]
        counts = groups.setdefault((left[0], right[0]), Counter())
        counts.update(
            pairs=1,
            default_truncated=int(left[1]),
            collection_truncated=int(right[1]),
            both_truncated=int(left[1] and right[1]),
        )
    return [dict(default=left, collection=right, **groups[left, right]) for left, right in sorted(groups)]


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
