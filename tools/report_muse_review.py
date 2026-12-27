"""Recompute the exposed review comparison without reading model messages or running code."""

from __future__ import annotations

import argparse
from collections import Counter
from typing import Any

import muse_review as review
import report_muse_installed as original
from _muse_pair import ARMS, MAX_TOKENS, Pair, compare, encode, pinned, sha256
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from report_muse_lookup import check_partial
from report_muse_navigation import count, digest, score

PLAN = "2d96fccbba76cd74e7055785ab40b8190bbdb50edce5760e71894b40f9272b15"
ORIGINAL = "a8402e0aab7e7fb63b628093f682ff570357bbebe16a28bac66e605692ec3a11"
DIRECTORY = original.DIRECTORY.parent / "muse-review"


def outcomes(pairs: list[Pair]) -> dict[str, Any]:
    """Retain the complete-pair comparison and bound only genuinely missing verdicts."""
    if not pairs:
        raise ValueError("No assigned reviews")
    intervals = {}
    for arm in ARMS:
        grades = [pair.get(arm, {}).get("solved") for pair in pairs]
        minimum = sum(x is True for x in grades)
        maximum = minimum + grades.count(None)
        intervals[arm] = (minimum, maximum)
    left, right = intervals["default"], intervals["collection"]

    def percent(low: int, high: int) -> list[float]:
        return [round(100 * n / len(pairs), 2) for n in (low, high)]

    return {
        **compare(pairs, "solved"),
        "possible_full_percent": {arm: percent(*interval) for arm, interval in intervals.items()},
        "possible_full_delta_pp": percent(right[0] - left[1], right[1] - left[0]),
    }


def summarize(data: dict[str, Any]) -> dict[str, Any]:
    rows = strict_json((review.DIRECTORY / "inputs.json").read_bytes())
    original_rows = strict_json(pinned(original.DIRECTORY / "observations.json", ORIGINAL))["issues"]
    protocol, assignments, cases = review.study.cohort(original.PLANS)
    audit = data["isolation"]
    results = data["results"]
    if (
        data["plan_sha256"] != PLAN
        or sha256(encode(rows)) != review.INPUTS
        or set(results) != set(rows)
        or list(rows) != list(protocol["plans"])
        or len(audit["usage"]) != len(rows) * 2
        or audit["server_reset_verified"] is not False
    ):
        raise ValueError("Unexpected review observations")
    digest(audit["records_sha256"])
    count(audit["readiness_cached_tokens"], 524288)
    totals = {
        arm: Counter(
            submitted=0,
            no_submission=0,
            unresolved=0,
            kept=0,
            regressions=0,
            truncated=0,
            same_patch=0,
            cached_requests=0,
        )
        for arm in ARMS
    }
    pairs: list[Pair] = []
    for i, (task, source) in enumerate(rows.items()):
        first = assignments[task]["first"]
        if first != source["first"] or set(results[task]) != set(ARMS):
            raise ValueError("Missing or reassigned review")
        order = ARMS if first == "default" else ARMS[::-1]
        pair: Pair = {}
        for j, arm in enumerate(order):
            row = results[task][arm]
            counters = totals[arm]
            usage = audit["usage"][2 * i + j]
            tokens = count(usage["prompt_tokens"], 524288)
            if tokens == 0 or type(usage["truncated"]) is not bool or type(row["kept"]) is not bool:
                raise ValueError("Invalid response details")
            counters["truncated"] += usage["truncated"]
            counters["cached_requests"] += bool(count(usage["cached_tokens"], tokens))
            counters["prompt_tokens"] += tokens
            counters["generated_tokens"] += count(usage["generated_tokens"], MAX_TOKENS)
            same = row.get("patch_sha256") == source["draft"]["patch_sha256"]
            if row["kept"] and not same:
                raise ValueError("Retained draft replaced")
            if row["submitted"] is False and row["reason"] not in original.REJECTIONS:
                raise ValueError("Invalid editor outcome")
            counters["kept"] += row["kept"]
            counters["same_patch"] += same
            inputs = cases[task]["inputs"]
            check_partial(row, inputs)
            navigation = original_rows[task]["results"]["default"]["navigation"]
            verdict = score({**row, "navigation": navigation}, inputs, counters)
            if verdict is not None:
                pair[arm] = {"solved": verdict}
        pairs.append(pair)
    return {
        "scope": "exposed_common_draft_review",
        "primary": "submitted_and_publisher_resolved",
        "observations_sha256": sha256(encode(data)),
        "plan_sha256": PLAN,
        "assigned": len(rows),
        "held": len(cases) - len(rows),
        "outcomes": outcomes(pairs),
        "diagnostics": totals,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Require exact agreement with the published summary")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        summary = summarize(strict_json((DIRECTORY / "observations.json").read_bytes()))
        if args.check and encode(summary) != encode(strict_json((DIRECTORY / "summary.json").read_bytes())):
            raise ValueError("Summary drift")
    except (*REPORT_ERRORS, AttributeError):
        print('{"ok":false}' if args.json else "Review evidence could not be verified.")
        return 1
    print(encode({"ok": True, **summary} if args.json else summary).decode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
