"""Read pinned multi-task plans without loading results or scoring code."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from _trial_transcript import strict_json


def read_plan(
    path: Path, expected_sha256: str | None = None
) -> tuple[str, list[tuple[dict[str, str], dict[str, Any]]]]:
    """Check plan structure and protocol bytes before accessing trial directories."""
    raw = path.read_bytes()
    plan_hash = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and plan_hash != expected_sha256:
        raise ValueError("Multi-task plan differs from the expected SHA-256")
    plan = strict_json(raw.decode("utf-8"))
    if (
        not isinstance(plan, dict)
        or set(plan) != {"schema_version", "tasks"}
        or type(plan["schema_version"]) is not int
        or plan["schema_version"] != 1
    ):
        raise ValueError("Invalid multi-task plan")
    if not isinstance(plan["tasks"], list) or not plan["tasks"]:
        raise ValueError("Plan must list at least one task")
    records = []
    hashes = set()
    for item in plan["tasks"]:
        if not isinstance(item, dict) or set(item) != {"id", "protocol", "protocol_sha256", "trials"}:
            raise ValueError("Invalid task plan entry")
        if any(not isinstance(item[key], str) or not item[key] for key in item):
            raise ValueError("Task plan values must be nonempty strings")
        protocol = path.parent / item["protocol"]
        source = protocol.read_bytes()
        digest = hashlib.sha256(source).hexdigest()
        if digest != item["protocol_sha256"] or digest in hashes:
            raise ValueError("Protocol hash differs or occurs more than once")
        hashes.add(digest)
        config = strict_json(source.decode("utf-8"))
        if not isinstance(config, dict):
            raise ValueError("Invalid plan protocol")
        records.append((item, config))
    return plan_hash, records
