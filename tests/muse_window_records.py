"""Construct private synthetic Muse window records without a model."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import _muse_pair as paired
from _muse_pair import encode, sha256

MODEL = "fixture"


def write(path: Path, value: Any) -> str:
    raw = encode(value)
    path.write_bytes(raw)
    return sha256(raw)


def responses(root: Path, plan: dict[str, Any], block: int) -> list[dict[str, Any]]:
    """Construct interleaved positive and negative outcomes independently of the score calculator."""
    root.mkdir(parents=True)
    records = []
    header = dict(paired.options(MODEL), messages=[dict(role="user", content="Reply with the single word READY.")])
    control = sha256(json.dumps(header, separators=(",", ":")).encode())
    for i, slot in enumerate([{"request_sha256": control}, *plan["schedule"]]):
        start = datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=block * 2, seconds=i * 2)
        meta = dict(
            run_id=f"run-{block}",
            position=i,
            start=start.isoformat(),
            plan_sha256=sha256(encode(plan)),
            profile_revision="private-revision",
            request_sha256=slot["request_sha256"],
        )
        write(root / f"{i:03}.attempt.json", meta)
        text = "READY"
        if i:
            # Only the first answer of each HumanEval or BigCodeBench pair passes. Both MBPP answers always fail.
            text = "ok" if i % 2 and slot["task_id"].startswith(("HumanEval/", "BigCodeBench/")) else "wrong"
        row = dict(
            id=f"private-{block}-{i}",
            model=MODEL,
            choices=[dict(message=dict(role="assistant", content=text), finish_reason="length" if i == 16 else "stop")],
            usage=dict(
                prompt_tokens=20, completion_tokens=2, total_tokens=22, prompt_tokens_details=dict(cached_tokens=4)
            ),
            timings=dict(prompt_n=16, cache_n=4, predicted_n=2),
        )
        meta.update(
            end=(start + timedelta(seconds=1)).isoformat(),
            peak_ram=60,
            elapsed_ms=1000,
            resolved=MODEL,
            response_sha256=write(root / f"{i:03}.response.json", row),
        )
        write(root / f"{i:03}.meta.json", meta)
        records.append(meta)
    return records
