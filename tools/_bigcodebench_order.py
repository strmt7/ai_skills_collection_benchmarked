"""Recheck one published BigCodeBench cohort with each pair in the opposite order."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

import _bigcodebench as bench
from _muse_pair import ARMS, Pair, compare, encode, pinned, read_metadata, sha256
from _trial_transcript import strict_json
from audit_muse_isolation import PLANS, identifier

STUDY = "bigcodebench-order"
ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "benchmarks/agent-effectiveness/development/muse-library-functions/order.md"
PROTOCOL_SHA256 = "a637456247c2a5cc21f14117e9020eb0e68a9ff2222920b2039de1c51123ed9d"
ORIGINAL = ROOT / "artifacts/research/2026-12-28/muse-library-results/measurements.json"
ORIGINAL_SHA256 = "e92183d4dd6142eb49745e8ae75d988cfb9aca3f9b0f02f9e32e93ebed52b506"


def reverse_pairs(rows: list[Any]) -> list[Any]:
    if len(rows) != 4 * bench.PER_GROUP:
        raise ValueError("Incomplete repeat")
    return [rows[i ^ 1] for i in range(len(rows))]


def prepare(plan: dict[str, Any], requests: list[bytes]) -> tuple[dict[str, Any], list[bytes]]:
    """Only reorder the frozen request bytes. A new task, guide or setting requires a different experiment."""
    pinned(PROTOCOL, PROTOCOL_SHA256)
    pinned(ORIGINAL, ORIGINAL_SHA256)
    if sha256(encode(plan)) != PLANS["bigcodebench"]:
        raise ValueError("Original plan drift")
    bodies = reverse_pairs(requests)
    schedule = []
    for pos, (slot, body) in enumerate(zip(reverse_pairs(plan["schedule"]), bodies, strict=True), 1):
        if sha256(body) != slot["request_sha256"]:
            raise ValueError("Original request drift")
        schedule.append(dict(slot, position=pos))
    repeat = dict(
        plan,
        scope="library_order_diagnostic",
        original_plan_sha256=PLANS["bigcodebench"],
        original_measurements_sha256=ORIGINAL_SHA256,
        order_protocol_sha256=PROTOCOL_SHA256,
        schedule=schedule,
    )
    if sha256(encode(repeat)) != PLANS[STUDY]:
        raise ValueError("Unexpected repeat assignment")
    return repeat, bodies


def run_identity(folder: Path, digest: str) -> tuple[dict[str, Any], dict[str, Any], set[str]]:
    """Read both readiness and task identities from the exact records covered by an audit."""
    records = [read_metadata(folder / f"{n:03}.meta.json") for n in range(1 + 4 * bench.PER_GROUP)]
    if sha256(encode(records)) != digest:
        raise ValueError("Run metadata drift")
    ids = {
        identifier(strict_json(pinned(folder / f"{n:03}.response.json", row["response_sha256"]))["id"])
        for n, row in enumerate(records)
    }
    if len(ids) != len(records):
        raise ValueError("Repeated response identity")
    return records[0], records[-1], ids


def verify_runs(previous: Path, current: Path, audit: dict[str, Any]) -> list[dict[str, Any]]:
    """Reject reuse or overlap before executing any new submission."""
    original = strict_json(pinned(ORIGINAL, ORIGINAL_SHA256))
    first, end, ids = run_identity(previous, original["isolation"]["records_sha256"])
    start, _, new_ids = run_identity(current, audit["records_sha256"])
    if (
        first["run_id"] == start["run_id"]
        or first["profile_revision"] != start["profile_revision"]
        or datetime.fromisoformat(end["end"]) >= datetime.fromisoformat(start["start"])
        or ids & new_ids
    ):
        raise ValueError("Expected a distinct later run on the same deployment")
    return original["measurements"]


def _label(pair: Pair) -> str:
    if pair["default"]["pass"] == pair["collection"]["pass"]:
        return "both_pass" if pair["default"]["pass"] else "both_fail"
    return "default_only" if pair["default"]["pass"] else "collection_only"


def diagnostics(original: list[dict[str, Any]], repeat: list[dict[str, Any]]) -> dict[str, Any]:
    """Both lists are in actual request order. Keep repeats paired within each original task."""
    size = bench.PER_GROUP
    if len(original) != len(repeat) or len(original) != 4 * size:
        raise ValueError("Incomplete order comparison")
    report = {}
    for j, name in enumerate(bench.GROUPS):
        orders: dict[str, list[Pair]] = {arm: [] for arm in ARMS}
        changes = Counter(dict.fromkeys(ARMS, 0))
        transitions: Counter[tuple[str, str]] = Counter()
        for i in range(j, 2 * size, 2):
            periods = []
            for n, rows in enumerate((original, repeat)):
                left, right = rows[2 * i : 2 * i + 2]
                expected = ARMS[::-1] if (i % 4 in (1, 2)) != bool(n) else ARMS
                if (left["condition"], right["condition"]) != expected or any(
                    r["status"] not in ("pass", "fail", "timeout") for r in (left, right)
                ):
                    raise ValueError("Inconsistent period or verdict")
                pair = {r["condition"]: {"pass": r["status"] == "pass"} for r in (left, right)}
                orders[expected[0]].append(pair)
                periods.append(pair)
            before, after = periods
            changes.update(arm for arm in ARMS if before[arm] != after[arm])
            transitions[_label(before), _label(after)] += 1
        scores = {arm: compare(pairs, "pass") for arm, pairs in orders.items()}
        a, b = (scores[arm]["wins"] - scores[arm]["losses"] for arm in ARMS)
        report[name] = dict(
            tasks=size,
            by_first_condition=scores,
            changed_status=dict(changes),
            transitions=[dict(original=x, repeat=y, tasks=count) for (x, y), count in sorted(transitions.items())],
            mean_gain_pp=100 * (a + b) / (2 * size),
            guided_first_minus_unguided_first_pp=100 * (b - a) / size,
            positive_in_both_orders=min(a, b) > 0,
        )
    return report
