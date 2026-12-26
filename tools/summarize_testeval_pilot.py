"""Recompute descriptive comparisons from public TestEval pilot observations.

This checks the schedule and arithmetic. Only the private controller can
replay raw provider responses and sealed grader captures.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import fmean
from typing import Any

from _trial_report_cli import REPORT_ERRORS, ReportParser
from collect_testeval_submission import FOLLOWUP_SELECTION, load_profile, object_from
from grade_testeval_submission import TERMINATIONS, is_digest
from select_testeval_tasks import CONDITIONS
from validate_testeval_calibration import read_evidence

METRICS = ("syntax_correctness", "executable_correctness", "line_coverage", "branch_coverage")
RESULTS = {"passed", "test_failed"}
INCOMPLETE = (TERMINATIONS - {"completed"}) | {"report_missing", "report_invalid"}
PYTEST_STATUSES = (
    RESULTS
    | INCOMPLETE
    | {
        "pytest_incomplete",
        "pytest_case_error",
        "pytest_case_skipped",
        "pytest_order_mismatch",
        "pytest_snippet_mismatch",
        "pytest_unexpected_pass",
        "reference_inventory_unavailable",
    }
)
TOKENS = ("prompt_tokens", "generated_tokens")
FIELDS = {
    "task_id",
    "condition",
    "request_sha256",
    "task_plan_sha256",
    "capture_sha256",
    "reference",
    "defects",
    "publisher",
    "finish_reason",
    "metrics",
    *TOKENS,
}


def outcome(row: dict[str, Any]) -> bool | None:
    """A failed reference invalidates the test. A missing measurement is unresolved."""
    reference, defects = row["reference"], row["defects"]
    if not isinstance(defects, list) or len(defects) != 2:
        raise ValueError("Expected both result perturbations")
    if (
        any(not isinstance(s, str) or s not in PYTEST_STATUSES for s in [reference, *defects])
        or not isinstance(row["publisher"], str)
        or row["publisher"] not in INCOMPLETE | {"measured", "publisher_failed"}
    ):
        raise ValueError("Unexpected stage status")
    if reference == "test_failed":
        return False
    if reference != "passed" or any(s not in RESULTS for s in defects):
        return None
    return defects == ["test_failed", "test_failed"]


def check_metrics(row: dict[str, Any]) -> None:
    """Keep unknown coverage separate from a genuine zero."""
    if row["finish_reason"] not in ("stop", "length"):
        raise ValueError("Unexpected provider finish reason")
    metrics = row["metrics"]
    if row["publisher"] == "measured":
        if (
            not isinstance(metrics, dict)
            or set(metrics) != set(METRICS)
            or any(type(x) not in (int, float) or not 0 <= x <= 1 for x in metrics.values())
        ):
            raise ValueError("Expected finite publisher fractions")
    elif metrics is not None:
        raise ValueError("Unexpected metrics without a publisher measurement")
    if any(type(row[k]) is not int or row[k] < 0 for k in TOKENS) or not row["prompt_tokens"]:
        raise ValueError("Expected measured token counts")


def summarize(report: dict[str, Any]) -> dict[str, Any]:
    """Require a full set of replies and the same grading plan within each task."""
    _, profile, selection = load_profile(followup=report.get("selection_sha256") == FOLLOWUP_SELECTION)
    rows = report.get("observations")
    if (
        set(report) != {"selection_sha256", "observations"}
        or report["selection_sha256"] != profile["selection_sha256"]
        or not isinstance(rows, list)
        or len(rows) != selection["planned_attempts"]
    ):
        raise ValueError("Expected the complete public pilot")
    arms: dict[str, list[dict[str, Any]]] = {k: [] for k in CONDITIONS}
    outcomes: dict[str, Counter[bool | None]] = {k: Counter() for k in CONDITIONS}
    matches: dict[str, Counter[str]] = {
        k: Counter(wins=0, losses=0, ties=0, unresolved=0) for k in CONDITIONS if k != "collection"
    }
    requests: set[str] = set()
    plans: set[str] = set()
    schedule = iter(rows)
    for task in selection["selected"]:
        scores = {}
        task_plans = set()
        for arm in task["condition_order"]:
            row = next(schedule)
            if (
                not isinstance(row, dict)
                or set(row) != FIELDS
                or type(row["task_id"]) is not int
                or row["task_id"] != task["task_num"]
                or row["condition"] != arm
                or not all(is_digest(row[k]) for k in ("request_sha256", "task_plan_sha256", "capture_sha256"))
                or row["request_sha256"] in requests
            ):
                raise ValueError("Unexpected or repeated assignment")
            requests.add(row["request_sha256"])
            task_plans.add(row["task_plan_sha256"])
            check_metrics(row)
            scores[arm] = outcome(row)
            outcomes[arm][scores[arm]] += 1
            arms[arm].append(row)
        if len(task_plans) != 1 or plans.intersection(task_plans):
            raise ValueError("Expected one distinct grading plan per task")
        plans.update(task_plans)
        for comparator, counts in matches.items():
            left, right = scores["collection"], scores[comparator]
            if left is None or right is None:
                counts["unresolved"] += 1
            elif left == right:
                counts["ties"] += 1
            else:
                counts["wins" if left else "losses"] += 1
    return {
        "selection_sha256": profile["selection_sha256"],
        "arms": {k: arm_summary(v, outcomes[k]) for k, v in arms.items()},
        "collection_vs": matches,
    }


def arm_summary(rows: list[dict[str, Any]], scores: Counter[bool | None]) -> dict[str, Any]:
    """Keep denominators visible even when the publisher or a grader failed."""
    measured = [r["metrics"] for r in rows if r["metrics"] is not None]
    return {
        "attempts": len(rows),
        "output_limit": sum(r["finish_reason"] == "length" for r in rows),
        "reference_statuses": dict(Counter(r["reference"] for r in rows)),
        "reference_when_publisher_executable": dict(
            Counter(
                r["reference"] for r in rows if r["metrics"] is not None and r["metrics"]["executable_correctness"] == 1
            )
        ),
        "reference_passed": sum(r["reference"] == "passed" for r in rows),
        "detected_both": scores[True],
        "unresolved": scores[None],
        "publisher_measured": len(measured),
        "publisher_means": {k: fmean(m[k] for m in measured) for k in METRICS} if measured else None,
        **{k: sum(r[k] for r in rows) for k in TOKENS},
    }


def two_turn_summary(first: dict[str, Any], final: dict[str, Any]) -> dict[str, Any]:
    """Pair two complete schedules by condition and task. Do not select the better turn."""
    before, after = summarize(first), summarize(final)
    if before["selection_sha256"] != after["selection_sha256"]:
        raise ValueError("Both turns must share a selection")
    requests = {row["request_sha256"] for row in first["observations"]}
    changes = {arm: Counter(gained=0, lost=0, unchanged=0, unresolved=0) for arm in CONDITIONS}
    for left, right in zip(first["observations"], final["observations"], strict=True):
        if left["task_plan_sha256"] != right["task_plan_sha256"] or right["request_sha256"] in requests:
            raise ValueError("Each follow-up needs a new request and the same grading plan")
        initial, revised = outcome(left), outcome(right)
        arm = changes[left["condition"]]
        if initial is None or revised is None:
            arm["unresolved"] += 1
        elif initial == revised:
            arm["unchanged"] += 1
        else:
            arm["gained" if revised else "lost"] += 1
    return {
        "first": before,
        "final": after,
        "primary_changes": changes,
        "combined_tokens": {
            arm: sum(turn["arms"][arm][field] for field in TOKENS for turn in (before, after)) for arm in CONDITIONS
        },
    }


def build_parser() -> argparse.ArgumentParser:
    """Accept the public observation table only."""
    parser = ReportParser(description=__doc__)
    parser.add_argument("observations", type=Path)
    parser.add_argument("--first-turn", type=Path, help="Pair with the original replies and include both turns' costs")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Print descriptive results without private case text."""
    args = build_parser().parse_args(argv)
    try:
        report = object_from(read_evidence(args.observations))
        if args.first_turn:
            summary = two_turn_summary(object_from(read_evidence(args.first_turn)), report)
        else:
            summary = summarize(report)
    except REPORT_ERRORS:
        print(json.dumps({"ok": False, "error": "Invalid TestEval pilot observations"}))
        return 1
    print(json.dumps({"ok": True, **summary}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
