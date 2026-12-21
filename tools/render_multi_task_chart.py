"""Render a verified multi-task comparison without claiming statistical superiority."""

from __future__ import annotations

import argparse
import io
import json
from collections import Counter, defaultdict
from fractions import Fraction
from math import ceil, floor
from pathlib import Path
from textwrap import fill
from typing import Any
from xml.etree import ElementTree as ET

from _lib_b.io_utils import write_bytes
from _trial_comparisons import OUTCOMES, STATUSES, compare_blocks
from _trial_summary import (
    _joint_outcomes,
    aggregate,
    missing_outcome_sensitivity,
    same_report_value,
    summarize_paired_outcomes,
    summarize_snapshot_evidence,
)
from summarize_multi_task_trials import run_plan


def chart_inputs(report: dict[str, Any]) -> tuple[list[str], list[dict[str, Any]]]:
    """Validate the shared task and comparison envelope before charting.

    Parameters
    ----------
    report : dict
        Verified report with comparison conditions and task records.

    Returns
    -------
    tuple
        Sorted comparison names and the original task list for read-only use.

    Raises
    ------
    ValueError
        If the task or condition envelope is inconsistent, identities are
        blank or duplicated, or a superiority claim is present.
    KeyError
        If a required report field is missing.
    """
    comparisons, tasks = report["comparisons"], report["tasks"]
    if (
        not isinstance(comparisons, dict)
        or not comparisons
        or any(not isinstance(name, str) or not name.strip() or name == "default" for name in comparisons)
        or not isinstance(tasks, list)
        or not tasks
        or type(report["task_count"]) is not int
        or report["task_count"] != len(tasks)
        or report["quality_superiority_established"] is not False
    ):
        raise ValueError("At least one task and comparison without a superiority claim are required")
    if any(not isinstance(task, dict) for task in tasks):
        raise ValueError("Chart requires task records")
    ids = [task.get("task_id") for task in tasks]
    if any(not isinstance(value, str) or not value.strip() for value in ids) or len(set(ids)) != len(ids):
        raise ValueError("Chart task identities must be unique nonempty strings")
    return sorted(comparisons), tasks


def _attempt_status_counts(attempts: list[dict[str, Any]]) -> dict[str, Counter[str]]:
    """Count observed statuses per condition in one traversal."""
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for attempt in attempts:
        counts[attempt["condition"]][attempt["status"]] += 1
    return counts


def baseline_chart_view(report: dict[str, Any], baseline: str) -> dict[str, Any]:
    """Recompute a chart view for the selected baseline.

    Parameters
    ----------
    report : dict
        Complete task, attempt, and comparison report.
    baseline : str
        Declared condition used for the comparison.

    Returns
    -------
    dict
        Original report for the default condition, or a verified projection for
        a different condition.

    Raises
    ------
    ValueError
        If the alternate baseline or its recorded comparisons are inconsistent.
    """
    if baseline == "default":
        return report
    if (
        report["quality_superiority_established"] is not False
        or type(report["task_count"]) is not int
        or report["task_count"] != len(report["tasks"])
    ):
        raise ValueError("Chart requires all planned tasks and no superiority claim")
    _, tasks = chart_inputs(report)
    definitions = report["condition_definitions"]
    if baseline not in definitions or baseline == "default":
        raise ValueError("Chart baseline must be a declared condition")
    candidates = set(definitions) - {"default", baseline}
    if not candidates:
        raise ValueError("A non-default baseline requires another non-default condition")

    projected_definitions = {
        "default": definitions[baseline],
        **{name: definitions[name] for name in sorted(candidates)},
    }
    reports = []
    for task in tasks:
        if not same_report_value(task["block_comparison"], compare_blocks(task["attempts"], set(definitions))):
            raise ValueError("Recorded blocks disagree with attempts")
        counts = _attempt_status_counts(task["attempts"])
        for name in definitions:
            observed = {status: counts[name][status] for status in sorted(STATUSES)}
            if not same_report_value(task["attempt_status_counts"][name], observed):
                raise ValueError("Recorded attempt counts disagree with attempts")
        attempts = [
            {**attempt, "condition": "default" if attempt["condition"] == baseline else attempt["condition"]}
            for attempt in task["attempts"]
            if attempt["condition"] in candidates | {baseline}
        ]
        planned = {
            "default": sum(task["attempt_status_counts"][baseline].values()),
            **{name: sum(task["attempt_status_counts"][name].values()) for name in sorted(candidates)},
        }
        reports.append(
            {
                "task_id": task["task_id"],
                "protocol_sha256": task["protocol_sha256"],
                "grading_manifest_sha256": task["grading_manifest_sha256"],
                "expected_grading_cases": task["expected_grading_cases"],
                "limitations": task["limitations"],
                "block_comparison": compare_blocks(attempts, set(projected_definitions)),
                "model_requested": report["model_requested"],
                "reasoning_effort_requested": report["reasoning_effort_requested"],
                "partition": report["partition"],
                "task_count": 1,
                "conditions": {name: {"planned_attempts": count} for name, count in planned.items()},
                "attempts": attempts,
            }
        )
    projected = aggregate(reports, [projected_definitions] * len(reports))
    for candidate in sorted(candidates):
        direct = report["non_default_comparisons"][baseline][candidate]
        comparison = projected["comparisons"][candidate]
        if (
            direct["baseline"] != baseline
            or direct["candidate"] != candidate
            or any(not same_report_value(direct[key], comparison[key]) for key in comparison)
            or not same_report_value(direct["paired_outcomes"], projected["paired_outcomes"][candidate])
            or not same_report_value(
                direct["missing_outcome_sensitivity"], projected["missing_outcome_sensitivity"][candidate]
            )
            or not same_report_value(direct["model_snapshot_evidence"], projected["model_snapshot_evidence"][candidate])
            or not same_report_value(direct["paired_token_differences"], projected["token_comparisons"][candidate])
            or not same_report_value(
                direct["task_differences"],
                [
                    {"task_id": row["task_id"], "candidate_minus_baseline": row["candidate_minus_default"][candidate]}
                    for row in projected["tasks"]
                ],
            )
        ):
            raise ValueError("Direct comparison disagrees with recorded attempts")
    projected["plan_sha256"] = report["plan_sha256"]
    projected["chart_baseline"] = baseline
    return projected


def _chart_fraction(value: dict[str, Any]) -> Fraction:
    numerator, denominator = value["numerator"], value["denominator"]
    if type(numerator) is not int or type(denominator) is not int:
        raise ValueError("Chart fractions require integer numerator and denominator values")
    return Fraction(numerator, denominator)


def graph_rows(report: dict[str, Any]) -> list[tuple[str, list[Fraction], Fraction | None, int]]:
    """Validate and prepare the task differences plotted for each condition.

    Parameters
    ----------
    report : dict
        Verified task report with comparisons and JSON-encoded fractions.

    Returns
    -------
    list[tuple]
        Condition name, scored differences, optional complete-task mean, and
        planned task count in display order.

    Raises
    ------
    ValueError
        If task identities, counts, fractions or recorded means are inconsistent.
    """
    conditions, tasks = chart_inputs(report)
    rows = []
    for condition in conditions:
        comparison = report["comparisons"][condition]
        values = [task["candidate_minus_default"][condition] for task in tasks]
        try:
            scored = [_chart_fraction(value) for value in values if value is not None]
            recorded = comparison["equal_task_weight_mean_difference"]
            mean = _chart_fraction(recorded) if recorded is not None else None
        except (ValueError, ZeroDivisionError) as exc:
            raise ValueError("Invalid chart fraction") from exc
        if (
            any(type(comparison[key]) is not int for key in ("planned_tasks", "fully_scored_tasks", "unscored_tasks"))
            or len(values) != comparison["planned_tasks"]
            or len(scored) != comparison["fully_scored_tasks"]
            or len(values) - len(scored) != comparison["unscored_tasks"]
            or any(not -1 <= value <= 1 for value in scored)
        ):
            raise ValueError("Chart task counts or values disagree with the verified report")
        expected = sum(scored, Fraction()) / len(values) if len(scored) == len(values) else None
        if mean != expected:
            raise ValueError("Chart mean disagrees with the verified task differences")
        rows.append((condition, scored, mean, len(values)))
    return rows


def snapshot_summary(report: dict[str, Any]) -> tuple[int, int, int]:
    """Count unavailable and distinct reported snapshots across all attempts.

    Parameters
    ----------
    report : dict
        Report containing recorded attempts and optional snapshot identifiers.

    Returns
    -------
    tuple[int, int, int]
        Unavailable, total, and distinct reported snapshot counts.

    Raises
    ------
    ValueError
        If there are no attempts or snapshot metadata is invalid.
    """
    unavailable = total = 0
    identifiers: set[str] = set()
    for task in report["tasks"]:
        for attempt in task["attempts"]:
            if not isinstance(attempt, dict):
                raise ValueError("Chart requires recorded attempts")
            value = attempt.get("provider_model_snapshot")
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError("Invalid model snapshot metadata")
            total += 1
            if value is None:
                unavailable += 1
            else:
                identifiers.add(value)
    if not total:
        raise ValueError("Chart requires recorded attempts")
    return unavailable, total, len(identifiers)


def snapshot_pair_labels(report: dict[str, Any]) -> dict[str, str]:
    """Validate and describe snapshot evidence for each candidate.

    Parameters
    ----------
    report : dict
        Report containing recorded attempts and pair evidence.

    Returns
    -------
    dict[str, str]
        Display label for each comparison condition.
    """
    names, tasks = chart_inputs(report)
    conditions = set(names)
    if set(report["model_snapshot_evidence"]) != conditions:
        raise ValueError("Snapshot evidence condition set differs from the comparisons")
    for task in tasks:
        recomputed = compare_blocks(task["attempts"], conditions | {"default"})
        if not same_report_value(task["block_comparison"], recomputed):
            raise ValueError("Snapshot evidence blocks disagree with attempts")
    descriptions = {
        "incomplete": "incomplete",
        "inconsistent_reported_identifiers": "vary",
        "single_reported_identifier": "one reported",
    }
    labels = {}
    for condition in sorted(conditions):
        evidence = summarize_snapshot_evidence(tasks, condition)
        recorded = report["model_snapshot_evidence"][condition]
        if not same_report_value(recorded, evidence):
            raise ValueError("Snapshot evidence disagrees with attempts")
        labels[condition] = (
            f"IDs: {descriptions[evidence['status']]}; pairs: "
            f"{evidence['different_reported_identifier_pairs']}/{evidence['planned_pairs']} differ, "
            f"{evidence['incomplete_pairs']} incomplete"
        )
    return labels


def sensitivity_ranges(report: dict[str, Any]) -> dict[str, tuple[Fraction, Fraction] | None]:
    """Validate hypothetical missing-outcome bounds against recorded attempts.

    Parameters
    ----------
    report : dict
        Report containing recorded attempts and missing-outcome sensitivity.

    Returns
    -------
    dict
        Lower and upper bounds per condition, or None for a complete condition.
    """
    names, tasks = chart_inputs(report)
    conditions = set(names)
    if set(report["missing_outcome_sensitivity"]) != conditions:
        raise ValueError("Missing-outcome sensitivity condition set differs from the comparisons")
    for task in tasks:
        counts = _attempt_status_counts(task["attempts"])
        for condition in conditions | {"default"}:
            observed = {status: counts[condition][status] for status in sorted(STATUSES)}
            if not same_report_value(task["attempt_status_counts"][condition], observed):
                raise ValueError("Missing-outcome status counts disagree with attempts")
    ranges = {}
    for condition in sorted(conditions):
        expected = missing_outcome_sensitivity(tasks, condition)
        recorded = report["missing_outcome_sensitivity"][condition]
        if not same_report_value(recorded, expected):
            raise ValueError("Missing-outcome sensitivity disagrees with attempts")
        ranges[condition] = (
            (Fraction(**expected["equal_task_weight_lower"]), Fraction(**expected["equal_task_weight_upper"]))
            if expected["tasks_with_unscored_attempts"]
            else None
        )
    return ranges


def paired_rows(report: dict[str, Any]) -> list[tuple[str, list[Fraction], int, int, dict[str, int]]]:
    """Recompute paired outcomes from the verified attempts.

    Parameters
    ----------
    report : dict
        Report containing comparisons, attempts, and recorded paired outcomes.

    Returns
    -------
    list[tuple]
        Condition name, outcome fractions, planned task and block counts, and
        counts of task-level outcome directions in display order.
    """
    graph_rows(report)
    conditions = set(report["comparisons"])
    if set(report["paired_outcomes"]) != conditions:
        raise ValueError("Paired outcome condition set differs from the comparisons")
    snapshot_pair_labels(report)
    rows = []
    for condition in sorted(conditions):
        expected = summarize_paired_outcomes(report["tasks"], condition)
        if not same_report_value(report["paired_outcomes"][condition], expected):
            raise ValueError("Paired outcomes disagree with the recorded attempts")
        values = [Fraction(**expected["equal_task_weight_block_fractions"][outcome]) for outcome in OUTCOMES]
        if sum(values, Fraction()) != 1 or any(value < 0 for value in values):
            raise ValueError("Invalid paired outcome fractions")
        rows.append(
            (
                condition,
                values,
                expected["planned_tasks"],
                expected["planned_blocks"],
                expected["task_direction_counts"],
            )
        )
    return rows


def render_paired_svg(report: dict[str, Any]) -> bytes:
    """Render the equally task-weighted composition of matched outcomes.

    Parameters
    ----------
    report : dict
        Verified chart report for the selected baseline.

    Returns
    -------
    bytes
        SVG with outcome composition, coverage, and limitations.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    rows = paired_rows(report)
    snapshot_labels = snapshot_pair_labels(report)
    baseline = report.get("chart_baseline", "default")
    baseline_label = "Default" if baseline == "default" else baseline
    styles = (
        ("Both passed", "#0072B2", None, "white"),
        ("Candidate only passed", "#007C58", None, "white"),
        (f"{baseline_label} only passed", "#B44600", None, "white"),
        ("Neither passed", "#4C566A", None, "white"),
        ("Unscored", "#F0E442", "///", "black"),
    )
    condition_labels = [fill(row[0], width=24, break_on_hyphens=False) for row in rows]
    label_lines = max(label.count("\n") + 1 for label in condition_labels)
    with matplotlib.rc_context(
        {"svg.hashsalt": report["plan_sha256"], "svg.fonttype": "none", "font.family": "DejaVu Sans"}
    ):
        figure, axis = plt.subplots(figsize=(11, max(5.3, 4.6 + max(0.7, 0.32 * label_lines) * len(rows))))
        try:
            figure.subplots_adjust(left=0.18, right=0.69, top=0.72, bottom=0.29)
            for row, (condition, values, tasks, blocks, directions) in enumerate(rows):
                left = 0.0
                for value, (_, color, hatch, text_color) in zip(values, styles, strict=True):
                    width = float(value)
                    axis.barh(
                        row, width, left=left, height=0.48, color=color, edgecolor="black", linewidth=0.4, hatch=hatch
                    )
                    if value >= Fraction(1, 10):
                        axis.text(
                            left + width / 2,
                            row,
                            f"{width:.0%}",
                            ha="center",
                            va="center",
                            color=text_color,
                            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.85, "pad": 1}
                            if hatch
                            else None,
                        )
                    left += width
                task_label = "task" if tasks == 1 else "tasks"
                block_label = "paired block" if blocks == 1 else "paired blocks"
                axis.text(
                    1.03,
                    row,
                    f"{tasks} {task_label}; {blocks} {block_label}\n"
                    f"Task directions: +{directions['candidate_ahead']} / -{directions['baseline_ahead']} / "
                    f"={directions['equal']} / ?{directions['unscored']}\n{snapshot_labels[condition]}",
                    transform=axis.get_yaxis_transform(),
                    va="center",
                    fontsize=8,
                )
            axis.set_yticks(range(len(rows)), condition_labels)
            axis.set_ylim(len(rows) - 0.5, -0.5)
            axis.set_xlim(0, 1)
            axis.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0%", "25%", "50%", "75%", "100%"])
            axis.set_xlabel("Equal-task-weight share of paired blocks")
            figure.suptitle("Paired benchmark outcomes", y=0.98)
            figure.text(
                0.5,
                0.93,
                f"requested model: {report['model_requested']} | requested effort: {report['reasoning_effort_requested']}",
                ha="center",
                fontsize=9,
            )
            figure.legend(
                handles=[
                    Patch(facecolor=color, edgecolor="black", hatch=hatch, label=label)
                    for label, color, hatch, _ in styles
                ],
                loc="upper center",
                bbox_to_anchor=(0.5, 0.89),
                ncols=3,
                frameon=False,
            )
            figure.text(
                0.01,
                0.17,
                "Each task has equal weight; percentages are rounded and small segments are unlabeled.",
                fontsize=8,
            )
            figure.text(
                0.01,
                0.12,
                f"+ candidate ahead; - {baseline} ahead; = equal observed rates; ? unscored task.",
                fontsize=8,
            )
            figure.text(
                0.01,
                0.07,
                "Unscored is not failure. Snapshot IDs are provider-reported and not independently verified.",
                fontsize=8,
            )
            figure.text(
                0.01,
                0.025,
                f"Descriptive only; no significance or superiority claim. Plan {report['plan_sha256'][:12]}; "
                "the hash does not prove preregistration or grading authenticity.",
                fontsize=8,
            )
            output = io.BytesIO()
            figure.savefig(
                output,
                format="svg",
                metadata={
                    "Date": None,
                    "Creator": "render_multi_task_chart.py",
                    "Description": f"plan_sha256={report['plan_sha256']};view=paired_outcomes"
                    + (f";baseline={baseline}" if baseline != "default" else ""),
                },
            )
        finally:
            plt.close(figure)
    return output.getvalue()


def render_svg(report: dict[str, Any]) -> bytes:
    """Render scored task differences and any fully observed task-weighted mean.

    Parameters
    ----------
    report : dict
        Verified chart report for the selected baseline.

    Returns
    -------
    bytes
        SVG with task differences, comparison means, and limitations.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    rows = graph_rows(report)
    baseline = report.get("chart_baseline", "default")
    unavailable, attempts, distinct = snapshot_summary(report)
    snapshot_labels = snapshot_pair_labels(report)
    sensitivity = sensitivity_ranges(report)
    conditions = [row[0] for row in rows]
    with matplotlib.rc_context(
        {"svg.hashsalt": report["plan_sha256"], "svg.fonttype": "none", "font.family": "DejaVu Sans"}
    ):
        figure, axis = plt.subplots(figsize=(10, max(5.1, 4.3 + 0.65 * len(conditions))))
        try:
            figure.subplots_adjust(left=0.16, right=0.64, top=0.70, bottom=0.29)
            axis.axvline(0, color="#64748b", linewidth=1, zorder=1)
            for row, (condition, scored, mean, planned) in enumerate(rows):
                offsets = [((index % 7) - 3) * 0.035 for index in range(len(scored))]
                if scored:
                    axis.scatter(
                        [float(value) for value in scored],
                        [row + offset for offset in offsets],
                        s=38,
                        color="#2563eb",
                        alpha=0.65,
                        zorder=3,
                    )
                if mean is not None:
                    axis.scatter([float(mean)], [row], marker="s", s=65, color="#c2410c", zorder=4)
                    summary = f"{len(scored)}/{planned} scored; mean {mean}"
                else:
                    summary = f"{len(scored)}/{planned} scored; mean unavailable"
                interval = sensitivity[condition]
                if interval is not None:
                    lower, upper = interval
                    axis.hlines(row + 0.18, float(lower), float(upper), color="#475569", linewidth=3, zorder=2)
                    summary += f"\nHypothetical bounds: {lower} to {upper}"
                axis.text(
                    1.03,
                    row,
                    f"{summary}\n{snapshot_labels[condition]}",
                    transform=axis.get_yaxis_transform(),
                    va="center",
                    fontsize=8,
                )
            axis.set_yticks(range(len(conditions)), conditions)
            axis.set_ylim(len(conditions) - 0.5, -0.5)
            axis.set_xlim(-1.05, 1.05)
            axis.set_xticks([-1, -0.5, 0, 0.5, 1], ["-1", "-0.5", "0", "+0.5", "+1"])
            axis.set_xlabel(f"Task pass-rate difference (condition minus {baseline})")
            figure.suptitle(
                f"Task-weighted comparison: {report['partition']} | requested model: {report['model_requested']}"
                f" | requested effort: {report['reasoning_effort_requested']}",
                y=0.97,
            )
            axis.grid(axis="x", alpha=0.2)
            handles = [
                Line2D([], [], marker="o", linestyle="", color="#2563eb", label="Scored task (dots can overlap)"),
                Line2D([], [], marker="s", linestyle="", color="#c2410c", label="Mean, only if all tasks are scored"),
            ]
            if any(interval is not None for interval in sensitivity.values()):
                handles.append(
                    Line2D([], [], color="#475569", linewidth=3, label="Hypothetical missing-outcome bounds")
                )
            figure.legend(
                handles=handles,
                loc="upper center",
                bbox_to_anchor=(0.5, 0.90),
                ncols=2,
                frameon=False,
            )
            figure.text(
                0.01,
                0.14,
                f"Snapshot metadata unavailable: {unavailable}/{attempts}; distinct reported: {distinct}.",
                fontsize=8,
                color="#334155",
            )
            figure.text(
                0.01,
                0.095,
                "Snapshot metadata is not independently verified. Descriptive only; unscored tasks are not failures. "
                + (
                    "Hypothetical bounds are not a confidence interval or superiority claim."
                    if any(interval is not None for interval in sensitivity.values())
                    else "No uncertainty or superiority claim."
                ),
                fontsize=8,
                color="#334155",
            )
            figure.text(
                0.01,
                0.05,
                f"Plan {report['plan_sha256'][:12]}; a plan hash does not prove preregistration or grading authenticity.",
                fontsize=8,
                color="#334155",
            )
            output = io.BytesIO()
            figure.savefig(
                output,
                format="svg",
                metadata={
                    "Date": None,
                    "Creator": "render_multi_task_chart.py",
                    "Description": f"plan_sha256={report['plan_sha256']}"
                    + (f";baseline={baseline}" if baseline != "default" else ""),
                },
            )
        finally:
            plt.close(figure)
    return output.getvalue()


def render_joint_svg(report: dict[str, Any]) -> bytes:
    """Render matched outcomes and exact equal-task bounds for three conditions."""
    names, tasks = chart_inputs(report)
    conditions = {"default", *names}
    if len(conditions) != 3 or set(report["condition_definitions"]) != conditions:
        raise ValueError("Joint charts require three original conditions")
    for task in tasks:
        blocks = compare_blocks(task["attempts"], conditions)
        if not same_report_value(blocks, task["block_comparison"]):
            raise ValueError("Recorded blocks disagree with attempts")
        observed = _attempt_status_counts(task["attempts"])
        expected = {name: {status: observed[name][status] for status in STATUSES} for name in conditions}
        if not same_report_value(expected, task["attempt_status_counts"]):
            raise ValueError("Task statuses disagree with attempts")
    joint = _joint_outcomes(tasks, conditions)
    if not same_report_value(joint, report["joint_outcomes"]):
        raise ValueError("Joint outcomes disagree with attempts")
    order = joint["condition_order"]
    counts = joint["pooled_block_counts"]
    total = joint["planned_blocks"]
    styles = {
        "P": ("Pass", "#d4f4e7", "#00543d"),
        "F": ("Fail", "#ffe4da", "#8c300f"),
        "?": ("Unscored", "#edf0f7", "#39455a"),
    }
    column = max(174, max(map(len, order)) * 14 + 24)
    width = 400 + 3 * column
    bottom = 154 + 42 * len(counts)
    height = bottom + 392
    root = ET.Element(
        "svg",
        xmlns="http://www.w3.org/2000/svg",
        viewBox=f"0 0 {width} {height}",
        role="img",
        attrib={"aria-labelledby": "title description", "font-family": "Arial, sans-serif"},
    )
    ET.SubElement(root, "title", id="title").text = "Matched outcomes across three conditions"
    description = ET.SubElement(root, "desc", id="description")
    details = ["Condition order is " + ", ".join(order) + "."]

    def text(x: int, y: int, label: str, *, size: int = 16, center: bool = False, color: str = "#16263e") -> None:
        ET.SubElement(
            root,
            "text",
            x=str(x),
            y=str(y),
            fill=color,
            attrib={"font-size": str(size), "text-anchor": "middle" if center else "start"},
        ).text = label

    def rect(x: int, y: int, length: int, depth: int, color: str) -> None:
        ET.SubElement(root, "rect", x=str(x), y=str(y), width=str(length), height=str(depth), rx="5", fill=color)

    rect(0, 0, width, height, "#ffffff")
    text(32, 42, f"Matched outcomes  /  {report['partition']}", size=28)
    overview = f"Tasks {len(tasks)}    /    Matched blocks {total}    /    Blocks with unscored attempts {joint['unscored_blocks']}"
    text(32, 76, overview)
    details.append(overview + ".")
    centers = [32 + i * column + column // 2 for i in range(3)]
    for x, name in zip(centers, order, strict=True):
        text(x, 118, name, center=True)
    bar = 56 + 3 * column
    text(bar, 118, "Block count")
    for i, (pattern, count) in enumerate(sorted(counts.items(), key=lambda item: (-item[1], item[0]))):
        y = 148 + i * 42
        details.append(f"{count} × " + " / ".join(styles[item][0] for item in pattern) + ".")
        for x, item in zip(centers, pattern, strict=True):
            label, background, ink = styles[item]
            rect(x - column // 2 + 4, y - 17, column - 8, 34, background)
            text(x, y + 6, label, center=True, color=ink)
        rect(bar, y - 6, 200, 12, "#edf0f7")
        rect(bar, y - 6, round(200 * count / total), 12, "#3454aa")
        text(bar + 218, y + 6, str(count))

    rect(32, bottom, width - 64, 1, "#c8d1df")
    text(32, bottom + 32, "Equal task weight", size=20)
    for x, name in zip(centers, order, strict=True):
        text(x, bottom + 66, name, center=True)
        for offset, key, label in (
            (98, "only_pass", "Only condition to pass"),
            (128, "only_failure", "Only condition to fail"),
        ):
            limits = joint["equal_task_weight"][name][key]
            low, high = (Fraction(**limits[edge]) for edge in ("lower", "upper"))
            value = str(low) if low == high else f"{low} to {high}"
            display = value
            if len(value) > 16:
                # Bound long fractions outwards. Keep exact values in the accessible description.
                display = f"{floor(low * 1000) / 10:g}% to {ceil(high * 1000) / 10:g}%"
            text(x, bottom + offset, display, center=True)
            details.append(f"{name} — {label.lower()} in a fraction of {value}.")
    text(bar, bottom + 98, "Only condition to pass")
    text(bar, bottom + 128, "Only condition to fail")
    rect(32, bottom + 151, width - 64, 1, "#c8d1df")
    text(32, bottom + 183, "Task counts by pass rate relative to both alternatives", size=20)
    for x, name in zip(centers, order, strict=True):
        text(x, bottom + 216, name, center=True)
    for offset, key, label in (
        (246, "strictly_best", "Strictly best"),
        (276, "tied_for_best", "Tied for best"),
        (306, "below_best", "Below best"),
    ):
        text(bar, bottom + offset, label)
        for x, name in zip(centers, order, strict=True):
            bounds = joint["task_pass_rates"][name][key]
            lower, upper = bounds["lower"], bounds["upper"]
            count_label = str(lower) if lower == upper else f"{lower} to {upper}"
            text(x, bottom + offset, count_label, center=True)
            unit = "task" if lower == upper == 1 else "tasks"
            details.append(f"{name} — {label.lower()} on {count_label} {unit}.")
    caveat = "Ranges reflect unscored attempts. These observations cannot establish superiority."
    text(32, bottom + 350, caveat, size=15)
    text(32, bottom + 373, f"Plan {report['plan_sha256'][:12]}   /   Model snapshots are unverified.", size=13)
    description.text = " ".join([*details, caveat])
    return ET.tostring(root, encoding="utf-8") + b"\n"


def build_parser() -> argparse.ArgumentParser:
    """Create the multi-task chart command's argument parser.

    Returns
    -------
    ArgumentParser
        Parser for the plan, output, selected baseline, view, and check mode.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--baseline", default="default", help="Declared baseline condition (default: default)")
    parser.add_argument("--view", choices=("difference", "paired", "joint"), default="difference")
    parser.add_argument("--check", action="store_true", help="Compare an existing SVG without writing")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Render or verify the selected multi-task chart and print its result.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments, with None using the process arguments.

    Returns
    -------
    int
        Zero on success and one for verification, rendering, or file errors.
    """
    args = build_parser().parse_args(argv)
    try:
        if args.view == "joint" and args.baseline != "default":
            raise ValueError("The joint view uses every condition without projecting a baseline")
        report = baseline_chart_view(run_plan(args.plan), args.baseline)
        renderer = {"joint": render_joint_svg, "paired": render_paired_svg, "difference": render_svg}
        rendered = renderer[args.view](report)
        if args.check:
            if args.output.read_bytes().replace(b"\r\n", b"\n") != rendered.replace(b"\r\n", b"\n"):
                raise ValueError("Chart differs from the current verified report")
        else:
            write_bytes(args.output, rendered)
    except (OSError, ValueError, KeyError, TypeError, ImportError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1
    print(json.dumps({"ok": True, "task_count": report["task_count"], "quality_superiority_established": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
