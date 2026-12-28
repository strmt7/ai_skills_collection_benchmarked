"""Reproduce the BigCodeBench timing rehearsal offline. Never send or grade a request."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from itertools import permutations
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
MEASUREMENTS = HERE.parent / "muse-library-results" / "measurements.json"
DIGEST = "e92183d4dd6142eb49745e8ae75d988cfb9aca3f9b0f02f9e32e93ebed52b506"
PLAN = "ac6aa24eaa0d27d914247c313f538b86d64b902bfddc270d3bb6f9b732787999"


def rank(task: int) -> bytes:
    return hashlib.sha256(json.dumps([PLAN, task], separators=(",", ":")).encode()).digest()


def schedule() -> list[list[int]]:
    """Allocate by original plan and task position alone. Return one-based request positions."""
    strata = [sorted(range(k, 32, 4), key=rank) for k in range(4)]
    windows = []
    for block in range(8):
        tasks = [strata[(offset + block) % 4][block] for offset in (0, 1, 3, 2)]
        for order in ((1, 2), (2, 1)):
            windows.append([2 * task + side for task in tasks for side in order])
    return windows


def validate(windows: list[list[int]], conditions: list[str]) -> None:
    """Check position, original group, leading condition and within-window transitions."""
    if len(windows) != 16 or len(conditions) != 64 or any(len(row) != 8 for row in windows):
        raise ValueError("Unexpected rehearsal dimensions")
    for first, second in zip(windows[::2], windows[1::2], strict=True):
        if any(first[i] % 2 != 1 or first[i + 1] != first[i] + 1 for i in range(0, 8, 2)):
            raise ValueError("Broken original pair")
        if second != [first[i ^ 1] for i in range(8)]:
            raise ValueError("Broken order reversal")
    for period in (windows[::2], windows[1::2]):
        if sorted(n for row in period for n in row) != list(range(1, 65)):
            raise ValueError("Omitted or repeated request")
        # Use the actual leading condition and the alternating publisher groups.
        labels = [[((n - 1) // 2 % 2, conditions[n - 1]) for n in row[::2]] for row in period]
        levels = [(group, arm) for group in range(2) for arm in ("default", "collection")]
        if any(set(row) != set(levels) for row in labels):
            raise ValueError("Incomplete window")
        if any(Counter(column) != Counter({level: 2 for level in levels}) for column in zip(*labels, strict=True)):
            raise ValueError("Unbalanced task positions")
        transitions = Counter(pair for row in labels for pair in zip(row[:-1], row[1:], strict=True))
        if transitions != Counter({pair: 2 for pair in permutations(levels, 2)}):
            raise ValueError("Unbalanced adjacent task types")


def replay() -> dict[str, Any]:
    windows = schedule()
    raw = MEASUREMENTS.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Changed original measurements")
    record = json.loads(raw)
    if record["isolation"]["plan_sha256"] != PLAN:
        raise ValueError("Changed original plan")
    rows = record["measurements"]
    validate(windows, [row["condition"] for row in rows])
    elapsed = [sum(rows[n - 1]["elapsed_ms"] for n in window) for window in windows]
    return {
        "scope": "offline_timing_rehearsal",
        "original_plan_sha256": PLAN,
        "measurements_sha256": DIGEST,
        "request_positions": windows,
        "historical_ms_per_window": elapsed,
        "historical_ms_total": sum(elapsed),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare with the recorded rehearsal")
    args = parser.parse_args()
    result = replay()
    if args.check:
        if result != json.loads((HERE / "schedule.json").read_bytes()):
            raise ValueError("Rehearsal differs from schedule")
        print("Verified 16 windows over 32 existing tasks. No new outcomes.")
    else:
        print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
