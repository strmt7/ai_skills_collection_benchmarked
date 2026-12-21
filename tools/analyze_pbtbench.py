"""Verify the PBT-Bench sampling frame and analyze normalized paired observations offline."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from _trial_transcript import strict_json

FRAME = Path(__file__).resolve().parents[1] / "data/pbtbench_frame.json"
FRAME_DIGEST = "92aa6f3ec8a93fe570969432a959f29db4786ce1248be062ae2e7a0e0d0a3413"
REVISION = "30f586d991d87421ea761b04debb2d8260abbc9d"
ORDER_DIGEST = "4ade6da52ae802dc9b8febc6f60ca51f3b469966b9d78d63fb0ab58582b23e25"
# Sorted path, mode and object ID triples from the independently reconstructed Git tree.
TREE_DIGEST = "9cde0d0cb22849da3a5499ea15ce2da7154fdd173e620ac25080b481db0e79b8"
ARMS = ("ordinary", "karpathy", "maintained")
RUNS = (1, 2, 3)
INCOMPLETE = ("timeout", "setup_error", "measurement_error", "not_run")
UNITS = math.lcm(1, 2, 3, 4)  # Exact integer units for the four supported fault counts.
SAMPLES = 10_000
SEED = 260515229
ProblemSet = dict[str, tuple[str, int]]
Assignment = tuple[str, int, str]
Score = dict[Assignment, int | None]
Detections = dict[Assignment, frozenset[int] | None]


def _digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def read_frame(path: Path) -> ProblemSet:
    """Load the pinned ordered problem identities, library names and fault denominators."""
    raw = path.read_bytes()
    if _digest(raw) != FRAME_DIGEST:
        raise ValueError("PBT-Bench frame digest mismatch")
    rows = strict_json(raw)["problems"]
    problems = {r["problem"]: (r["library"], r["faults"]) for r in rows}
    if any(n not in (1, 2, 3, 4) for _, n in problems.values()):
        raise ValueError("Unexpected fault denominator")
    order = "".join(name + "\n" for name in problems).encode()
    if len(problems) != len(rows) or _digest(order) != ORDER_DIGEST:
        raise ValueError("Unexpected canonical problem order")
    return problems


def verify_tree(problems: ProblemSet, tree: dict[str, Any]) -> None:
    """Reconcile the frame against a complete GitHub recursive tree response without fetching task files."""
    if not isinstance(tree, dict) or tree.get("sha") != REVISION or tree.get("truncated") is not False:
        raise ValueError("Expected complete GitHub tree at the pinned commit")
    rows = sorted((r["path"], r["mode"], r["sha"]) for r in tree["tree"])
    if _digest(json.dumps(rows, separators=(",", ":")).encode()) != TREE_DIGEST:
        raise ValueError("PBT-Bench publisher tree mismatch")
    observed = set()
    for path, _, _ in rows:
        match = re.fullmatch(r"libraries/([^/]+)/problems/([^/]+)/bug_(\d+)\.patch", path)
        if match and match[2] in problems:
            observed.add((match[2], match[1], int(match[3])))
    expected = {(pid, lib, i) for pid, (lib, n) in problems.items() for i in range(1, n + 1)}
    if observed != expected:
        raise ValueError("Library or fault inventory mismatch")


def _identifier(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def _observations(problems: ProblemSet, packet: dict[str, Any]) -> tuple[Detections, dict[str, Counter[str]]]:
    """Require one explicit observation per scheduled cell, including missing measurements."""
    if (
        not isinstance(packet, dict)
        or set(packet) != {"protocol_sha256", "frame_sha256", "observations"}
        or not _identifier(packet["protocol_sha256"])
    ):
        raise ValueError("Expected a single protocol, frame and observation array")
    rows = packet["observations"]
    if packet["frame_sha256"] != FRAME_DIGEST or not isinstance(rows, list):
        raise ValueError("Invalid frame binding or observation array")
    detections: Detections = {}
    counts: dict[str, Counter[str]] = {a: Counter() for a in ARMS}
    errors = []
    scheduled = len(problems) * len(RUNS) * len(ARMS)
    if len(rows) > scheduled:
        raise ValueError(f"Too many observations for {scheduled} assignments")
    receipts: set[str] = set()
    fields = {"problem", "run", "arm", "status", "detected", "receipt_sha256"}
    for i, row in enumerate(rows, 1):
        if not isinstance(row, dict) or set(row) != fields:
            errors.append(f"Invalid fields in observation {i}")
            continue
        pid, run, arm = row["problem"], row["run"], row["arm"]
        if (
            not isinstance(pid, str)
            or pid not in problems
            or type(run) is not int
            or run not in RUNS
            or arm not in ARMS
        ):
            errors.append(f"Unknown assignment in observation {i}")
            continue
        key = pid, run, arm
        receipt = row["receipt_sha256"]
        if key in detections or not _identifier(receipt) or receipt in receipts:
            errors.append(f"Duplicate assignment, missing or reused receipt in observation {i}")
            continue
        receipts.add(receipt)
        status, found = row["status"], row["detected"]
        if status == "scored":
            n = problems[pid][1]
            if (
                not isinstance(found, list)
                or any(type(x) is not int or not 1 <= x <= n for x in found)
                or len(set(found)) != len(found)
            ):
                errors.append(f"Invalid detected fault IDs in observation {i}")
                continue
            detections[key] = frozenset(found)
        elif status in INCOMPLETE and found is None:
            detections[key] = None
        else:
            errors.append(f"Invalid status or missingness in observation {i}")
            continue
        counts[arm][status] += 1
    if len(detections) != scheduled:
        errors.append(f"Incomplete schedule. Expected {scheduled} assignments and accepted {len(detections)}")
    if errors:
        raise ValueError("\n".join(errors))
    return detections, counts


def _paired_fault_counts(problems: ProblemSet, detections: Detections, reference: str) -> dict[str, int]:
    """Compare fault identities within each matched run without pooling recall scores."""
    counts = {"both": 0, "maintained_only": 0, "reference_only": 0, "neither": 0, "unobserved": 0}
    for pid, (_, faults) in problems.items():
        for run in RUNS:
            left = detections[pid, run, "maintained"]
            right = detections[pid, run, reference]
            if left is None or right is None:
                counts["unobserved"] += faults
                continue
            counts["both"] += len(left & right)
            counts["maintained_only"] += len(left - right)
            counts["reference_only"] += len(right - left)
            counts["neither"] += faults - len(left | right)
    return counts


def _interval(groups: list[tuple[int, int]]) -> list[float]:
    """Paired percentile bootstrap. Each group contributes its sum and original problem count."""
    rng = random.Random(SEED)
    values = []
    for _ in range(SAMPLES):
        total = count = 0
        for delta, size in rng.choices(groups, k=len(groups)):
            total += delta
            count += size
        values.append(total / (UNITS * len(RUNS) * count))
    values.sort()
    return [values[SAMPLES // 40 - 1], values[SAMPLES - SAMPLES // 40 - 1]]


def _contrast(problems: ProblemSet, scores: Score, reference: str) -> dict[str, Any]:
    """Bound the full paired difference. Resample only a fully observed comparison."""
    by_library: dict[str, list[int]] = defaultdict(list)
    lower = upper = missing = 0
    for pid, (library, _) in problems.items():
        total = 0
        for run in RUNS:
            left = scores[pid, run, "maintained"]
            right = scores[pid, run, reference]
            if left is None or right is None:
                missing += 1
                lower += (0 if left is None else left) - (UNITS if right is None else right)
                upper += (UNITS if left is None else left) - (0 if right is None else right)
            else:
                total += left - right
        lower += total
        upper += total
        by_library[library].append(total)
    scale = UNITS * len(RUNS) * len(problems)
    result: dict[str, Any] = {"missing_pairs": missing, "possible_delta": [lower / scale, upper / scale]}
    if not missing:
        clusters = list(by_library.values())
        result.update(
            mean_delta=lower / scale,
            problem_interval_95=_interval([(x, 1) for group in clusters for x in group]),
            library_interval_95=_interval([(sum(group), len(group)) for group in clusters]),
        )
    return result


def analyze(problems: ProblemSet, packet: dict[str, Any]) -> dict[str, Any]:
    """Compute descriptive statistics only. Caller must independently verify receipts and trial eligibility."""
    detections, counts = _observations(problems, packet)
    scores: Score = {
        key: None if found is None else UNITS * len(found) // problems[key[0]][1] for key, found in detections.items()
    }
    cohorts = {
        "canonical": problems,
        "excluding_marshmallow": {p: pair for p, pair in problems.items() if pair[0] != "marshmallow"},
    }
    output: dict[str, Any] = {}
    for name, group in cohorts.items():
        if not group:
            continue
        means: dict[str, float | None] = {}
        for arm in ARMS:
            values = [scores[p, run, arm] for p in group for run in RUNS]
            means[arm] = None if None in values else sum(x for x in values if x is not None) / (UNITS * len(values))
        output[name] = {
            "problems": len(group),
            "libraries": len({lib for lib, _ in group.values()}),
            "mean_recall": means,
            "paired_fault_counts": {arm: _paired_fault_counts(group, detections, arm) for arm in ARMS[:-1]},
            "maintained_minus": {arm: _contrast(group, scores, arm) for arm in ARMS[:-1]},
        }
    return {
        "protocol_sha256": packet["protocol_sha256"],
        "status_counts": counts,
        "bootstrap": {"seed": SEED, "draws": SAMPLES},
        "cohorts": output,
        "scope": "Normalized observations only. Receipt authenticity, isolation and eligibility are unverified.",
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the offline metadata and paired analysis command."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", required=True, help="Verify the pinned canonical frame")
    parser.add_argument(
        "--publisher-tree", type=Path, help="Local GitHub recursive tree response for the pinned commit"
    )
    parser.add_argument("--observations", type=Path, help="Local normalized observations for all scheduled assignments")
    parser.add_argument("--json", action="store_true", help="Emit compact JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Print the metadata check and optional comparison. Return one for rejected inputs."""
    args = build_parser().parse_args(argv)
    result: dict[str, Any] = {"ok": False, "errors": []}
    try:
        problems = read_frame(FRAME)
        result.update(
            frame_sha256=FRAME_DIGEST,
            revision=REVISION,
            problems=len(problems),
            libraries=len({lib for lib, _ in problems.values()}),
            faults=sum(n for _, n in problems.values()),
            scheduled=len(problems) * len(ARMS) * len(RUNS),
            publisher_tree_checked=False,
        )
        if args.publisher_tree:
            verify_tree(problems, strict_json(args.publisher_tree.read_bytes()))
            result["publisher_tree_checked"] = True
        if args.observations:
            raw = args.observations.read_bytes()
            result["analysis"] = analyze(problems, strict_json(raw))
            result["observations_sha256"] = _digest(raw)
        result["ok"] = True
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        result["errors"].extend(str(error).splitlines())
    print(json.dumps(result, indent=None if args.json else 2, sort_keys=True, allow_nan=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
