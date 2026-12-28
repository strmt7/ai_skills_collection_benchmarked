"""Rehearse short balanced blocks on the previous Python transfer assignment. No model calls."""

import argparse
import csv
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))

import muse_evalplus as coding
import muse_scorecard as cards
from _muse_pair import ARMS, encode, read_model, sha256
from audit_muse_isolation import PLANS

HERE = Path(__file__).resolve().parent
SOURCE = PLANS["python-transfer"]


def partition():
    """Order prior task pairs by a fixed digest within each dataset and original lead condition."""
    pairs = cards.schedule()[: 4 * coding.COHORT_SIZE : 2]
    buckets = []
    for family in cards.FAMILIES[:2]:
        for first in ARMS:
            positions = [i for i, (name, _, lead) in enumerate(pairs) if name == family and lead == first]
            buckets.append(sorted(positions, key=lambda i: sha256(encode([SOURCE, i]))))
    blocks = []
    for index, (a, b, c, d) in enumerate(zip(*buckets, strict=True)):
        # Rotate the four task slots. In the partner block flip both dataset and leading condition.
        cycle = (a, d, b, c) if index % 2 == 0 else (d, a, c, b)
        offset = index // 2
        tasks = cycle[offset:] + cycle[:offset]
        first = [pos for i in tasks for pos in (2 * i + 1, 2 * i + 2)]
        blocks.append(first + [((pos - 1) ^ 1) + 1 for pos in first])
    return blocks


def validate(blocks, schedule):
    """Check all four assignments per task against the original chronological positions."""
    if len(blocks) != 6 or len(schedule) != 48:
        raise ValueError("Incomplete rehearsal")
    seen = set()
    for block in blocks:
        if len(block) != 16 or any(type(pos) is not int or not 1 <= pos <= 48 for pos in block):
            raise ValueError("Invalid source position")
        starts = set()
        previous = None
        for i in range(0, 8, 2):
            left, right, later, last = (block[i + k] for k in (0, 1, 8, 9))
            if left % 2 != 1 or right != left + 1 or (later, last) != (right, left):
                raise ValueError("Task must repeat in opposite order")
            task, arm = schedule[left - 1]
            other_task, other_arm = schedule[right - 1]
            if task != other_task or task in seen or {arm, other_arm} != set(ARMS):
                raise ValueError("Repeated task or missing condition")
            if task[0] == previous:
                raise ValueError("Datasets must alternate")
            previous = task[0]
            seen.add(task)
            starts.add((task[0], arm))
        if starts != {(family, arm) for family in cards.FAMILIES[:2] for arm in ARMS}:
            raise ValueError("Missing dataset or order")
    for slot in zip(*blocks, strict=True):
        rows = [schedule[pos - 1] for pos in slot]
        if sum(arm == ARMS[0] for _, arm in rows) != 3 or sum(task[0] == cards.FAMILIES[0] for task, _ in rows) != 3:
            raise ValueError("Unbalanced request position")


def replay(assets, model_file):
    """Verify every source message and summarize past durations without loading responses."""
    plan, requests, _ = coding.prepare(assets, coding.TRANSFER_SOURCE, read_model(model_file), True)
    if sha256(encode(plan)) != SOURCE or len(requests) != 48:
        raise ValueError("Unexpected transfer plan")
    slots = plan["schedule"]
    families = dict(zip(("HumanEval", "Mbpp"), cards.FAMILIES[:2], strict=True))
    schedule = []
    for pos, (slot, body) in enumerate(zip(slots, requests, strict=True), 1):
        if slot["position"] != pos or slot["request_sha256"] != sha256(body):
            raise ValueError("Unbound source message")
        name, _ = slot["task_id"].split("/")
        schedule.append(((families[name], slot["task_id"]), slot["condition"]))
    blocks = partition()
    validate(blocks, schedule)

    # Read timing only after assignment. Keep the two repetitions linked to the same task.
    raw = (cards.TRANSFER / "measurements.csv").read_bytes()
    if sha256(raw) != json.loads((cards.TRANSFER / "review.json").read_bytes())["public_measurements_sha256"]:
        raise ValueError("Unreviewed timing data")
    cards.measure(raw, python_only=True)
    rows = list(csv.DictReader(io.StringIO(raw.decode())))
    for row, ((family, _), arm) in zip(rows, schedule, strict=True):
        if (row["family"], row["condition"]) != (family, arm):
            raise ValueError("Different chronological order")
    return {
        "original_plan_sha256": SOURCE,
        "blocks": blocks,
        "request_order_sha256": sha256(encode([[slots[p - 1]["request_sha256"] for p in b] for b in blocks])),
        "historical_ms_per_block": [sum(int(rows[p - 1]["elapsed_ms"]) for p in b) for b in blocks],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--model-file", required=True, type=Path)
    args = parser.parse_args()
    result = replay(args.assets, args.model_file)
    expected = json.loads((HERE / "review.json").read_bytes())["rehearsal"]
    if result != expected:
        raise ValueError("Rehearsal differs from the recorded schedule")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
