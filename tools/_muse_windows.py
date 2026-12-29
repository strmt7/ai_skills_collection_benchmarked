"""Freeze and verify serial Muse windows. No collection or grading."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import audit_muse_isolation as isolation
from _muse_pair import ARMS, bound_records, completion, encode, pinned, save, sha256
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

Block = tuple[dict[str, Any], list[bytes]]


@dataclass(frozen=True)
class History:
    ids: set[str]
    runs: set[str]
    revision: str
    end: datetime


def manifest(blocks: dict[str, Block]) -> dict[str, str]:
    return {key: sha256(encode(plan)) for key, (plan, _) in blocks.items()}


def freeze(directory: Path, blocks: dict[str, Block]) -> dict[str, Any]:
    folder = checked_path(directory)
    folder.mkdir(mode=0o700, parents=True)
    for key, (plan, bodies) in blocks.items():
        save(plan, bodies, folder / key)
    data = encode(manifest(blocks))
    (folder / "study.json").write_bytes(data)
    return {"study_sha256": sha256(data), "blocks": len(blocks), "requests": sum(len(b) for _, b in blocks.values())}


def verify(directory: Path, blocks: dict[str, Block], digest: str, *, check_bodies: bool) -> None:
    if pinned(directory / "study.json", digest) != encode(manifest(blocks)):
        raise ValueError("Unexpected study")
    for key, (plan, bodies) in blocks.items():
        pinned(directory / key / "plan.json", sha256(encode(plan)))
        # For response audits bound_records checks each body alongside its response.
        if check_bodies:
            for n, body in enumerate(bodies, 1):
                pinned(directory / key / f"{n:03}.request.json", sha256(body))


def identities(folder: Path, records: list[dict[str, Any]]) -> set[str]:
    """Bind response IDs to the exact metadata snapshot, including the control."""
    ids = {
        isolation.identifier(strict_json(pinned(folder / f"{n:03}.response.json", row["response_sha256"]))["id"])
        for n, row in enumerate(records)
    }
    if len(ids) != len(records):
        raise ValueError("Repeated response ID")
    return ids


def audit_windows(
    directory: Path,
    responses: Path,
    blocks: dict[str, Block],
    history: History,
    *,
    include_identities: bool = False,
) -> tuple[dict[str, Any], dict[str, dict[int, str]]]:
    """Accept only a complete sequence of new, non-overlapping runs on the same deployment."""
    ids, runs = history.ids.copy(), history.runs.copy()
    revision, end = history.revision, history.end
    root = checked_path(responses)
    if {entry.name for entry in root.iterdir()} != set(blocks):
        raise ValueError("Unexpected block inventory")
    summaries: dict[str, dict[str, Any]] = {}
    audited = {}
    for key, (plan, bodies) in blocks.items():
        folder = root / key
        control, start = isolation.readiness(plan["options"], sha256(encode(plan)), folder)
        if start["run_id"] in runs or datetime.fromisoformat(start["start"]) <= end:
            raise ValueError("Repeated run or overlapping block")
        runs.add(start["run_id"])
        records = [start]
        current = [isolation.identifier(control["id"])]
        caches: dict[str, Counter[int]] = {arm: Counter() for arm in ARMS}
        for n, raw, meta in bound_records(directory / key, folder, plan, bodies):
            completion(raw)
            response = strict_json(raw)
            current.append(isolation.identifier(response["id"]))
            caches[plan["schedule"][n - 1]["condition"]][isolation.cached(response)] += 1
            records.append(meta)
        digest = isolation.verify_run(folder, records)
        if len(set(current)) != len(records) or not ids.isdisjoint(current):
            raise ValueError("Reused response from another run")
        ids.update(current)
        last = end
        for row in records:
            peak = row["peak_ram"]
            if (
                row["profile_revision"] != revision
                or type(peak) not in (int, float)
                or not 0 < peak < 90
                or datetime.fromisoformat(row["start"]) <= last
            ):
                raise ValueError("Deployment, memory or chronology mismatch")
            last = datetime.fromisoformat(row["start"])
        end = datetime.fromisoformat(records[-1]["end"])
        summaries[key] = dict(
            records_sha256=digest, readiness_cached_tokens=isolation.cached(control), cached_tokens_histogram=caches
        )
        if include_identities:
            # Preserve the audited order. The control and both arms share one response namespace.
            summaries[key]["ids_sha256"] = [
                sha256(encode(["run", start["run_id"]])),
                *(sha256(encode(["response", value])) for value in current),
            ]
        audited[key] = {n: row["response_sha256"] for n, row in enumerate(records) if n}
    return dict(blocks=summaries, server_reset_verified=False), audited
