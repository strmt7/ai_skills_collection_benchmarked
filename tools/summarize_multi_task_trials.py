"""Verify a declared multi-task plan and publish descriptive outcome summaries."""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping
from fractions import Fraction
from math import comb
from pathlib import Path
from typing import Any, Literal

from _lib_b.hashing import sha256_file
from _trial_comparisons import TOKEN_KEYS
from _trial_declarations import declared_task_signatures
from _trial_plan import read_plan
from _trial_report_cli import REPORT_ERRORS, ReportParser, diagnostic
from _trial_summary import aggregate, fraction, summarize_planned_order
from summarize_agent_trials import summarize


def _estimate(lower: Fraction, upper: Fraction, count: int) -> dict[str, Any] | None:
    """Average summed bounds over the remaining units, if any."""
    if not count:
        return None
    return {
        "mean_difference": fraction(lower / count) if lower == upper else None,
        "lower": fraction(lower / count),
        "upper": fraction(upper / count),
    }


def _minimum_omissions(excess: list[Fraction]) -> int | None:
    """Fewest groups to omit so the remaining sum is nonpositive, retaining at least one group."""
    remaining = sum(excess, Fraction())
    if remaining <= 0:
        return 0
    # For any fixed omission count, the largest contributions leave the smallest sum.
    for count, value in enumerate(sorted(excess, reverse=True)[:-1], 1):
        remaining -= value
        if remaining <= 0:
            return count
    return None


def _influence(
    bounds: dict[str, Any], workspaces: dict[str, list[str]], margin_bps: int | None = None
) -> dict[str, Any]:
    """Reuse the verified pair's bounds without pooling repetitions or dropping missing attempts."""
    tasks = {
        row["task_id"]: (
            Fraction(row["lower"]["numerator"], row["lower"]["denominator"]),
            Fraction(row["upper"]["numerator"], row["upper"]["denominator"]),
        )
        for row in bounds["tasks"]
    }
    total_lower = sum((lo for lo, _ in tasks.values()), Fraction())
    total_upper = sum((hi for _, hi in tasks.values()), Fraction())
    workspace_lower = Fraction()
    workspace_upper = Fraction()
    omitting_workspace = {}
    for key, ids in sorted(workspaces.items()):
        lower = sum((tasks[task][0] for task in ids), Fraction())
        upper = sum((tasks[task][1] for task in ids), Fraction())
        workspace_lower += lower / len(ids)
        workspace_upper += upper / len(ids)
        omitting_workspace[key] = _estimate(total_lower - lower, total_upper - upper, len(tasks) - len(ids))

    result: dict[str, Any] = {
        "task_count": len(tasks),
        "workspace_count": len(workspaces),
        "equal_workspace_weight": _estimate(workspace_lower, workspace_upper, len(workspaces)),
        "omitting_task": {
            task: _estimate(total_lower - lo, total_upper - hi, len(tasks) - 1)
            for task, (lo, hi) in sorted(tasks.items())
        },
        "omitting_workspace": omitting_workspace,
    }
    if margin_bps is not None:
        margin = Fraction(margin_bps, 10_000)
        endpoints = {}
        for index, label in enumerate(("lower", "upper")):
            excess = {key: pair[index] - margin for key, pair in tasks.items()}
            # Preserve equal task weights even when workspace sizes differ.
            groups = [sum((excess[key] for key in ids), Fraction()) for ids in workspaces.values()]
            endpoints[label] = {
                "tasks": _minimum_omissions(list(excess.values())),
                "workspaces": _minimum_omissions(groups),
            }
        result["minimum_omissions"] = {"margin_bps": margin_bps, **endpoints}
    return result


def _paired_influence(
    report: dict[str, Any], workspaces: dict[str, list[str]], margin_bps: int | None = None
) -> dict[str, Any]:
    """Apply identical diagnostics to every reported baseline and candidate pair."""
    pairs = {
        "default": {
            name: _influence(bounds, workspaces, margin_bps)
            for name, bounds in report["missing_outcome_sensitivity"].items()
        }
    }
    for baseline, comparisons in report["non_default_comparisons"].items():
        pairs[baseline] = {
            name: _influence(pair["missing_outcome_sensitivity"], workspaces, margin_bps)
            for name, pair in comparisons.items()
        }
    return pairs


def run_plan(
    path: Path, *, omission_margin_bps: int | None = None, expected_sha256: str | None = None
) -> dict[str, Any]:
    """Verify each planned task and combine its observed outcomes.

    Parameters
    ----------
    path : Path
        Schema version 1 JSON plan listing task IDs, protocol paths and
        SHA-256 values and the retained attempt directories. Relative paths
        resolve against the plan's directory.
    omission_margin_bps : int | None
        Optional candidate lead in basis points for the minimum omission diagnostic.
    expected_sha256 : str or None
        Reject a changed plan before opening protocols or trial results.

    Returns
    -------
    dict
        Verified per-task results, aggregate and paired outcomes, declared
        task identities and the exact plan SHA-256.

    Raises
    ------
    OSError
        If a plan, protocol or attempt input cannot be read.
    ValueError
        If the declarations conflict, a required result is invalid or the
        plan changes during verification.
    """
    if omission_margin_bps is not None and (
        type(omission_margin_bps) is not int or not 0 <= omission_margin_bps <= 10_000
    ):
        raise ValueError("Omission margin must be an integer from 0 to 10000 basis points")
    plan_hash, records = read_plan(path, expected_sha256)
    reports = []
    definitions = []
    configs = []
    for item, config in records:
        protocol = path.parent / item["protocol"]
        trials = path.parent / item["trials"]
        digest = item["protocol_sha256"]
        report = summarize(protocol, trials)
        if report["protocol_sha256"] != digest or report["task_id"] != item["id"]:
            raise ValueError("Verified task identity does not match the plan")
        reports.append(report)
        definitions.append(config["conditions"])
        configs.append(config)
    if sha256_file(path) != plan_hash:
        raise ValueError("Multi-task plan changed during verification")
    signatures = [declared_task_signatures(config) for config in configs]
    task_signatures = [task for task, _ in signatures]
    if len(set(task_signatures)) != len(task_signatures):
        raise ValueError("Plan contains a duplicate declared task prompt and workspace")
    result = aggregate(reports, definitions, protocols=configs)
    result["plan_sha256"] = plan_hash
    result["planned_order_outcomes"] = {
        condition: summarize_planned_order(reports, configs, condition)
        for condition in sorted(set(definitions[0]) - {"default"})
    }
    result["limitations"].append(
        "Order groups describe planned relative positions, not verified execution order or an order effect; "
        "pooled blocks can be dependent and tasks may have unequal repetition counts."
    )
    result["declared_task_signatures"] = [
        {"task_id": report["task_id"], "sha256": task, "workspace_sha256": workspace}
        for report, (task, workspace) in zip(reports, signatures, strict=True)
    ]
    workspaces: dict[str, list[str]] = {}
    for report, (_, workspace) in zip(reports, signatures, strict=True):
        workspaces.setdefault(workspace, []).append(report["task_id"])
    result["declared_shared_workspaces"] = [
        {"workspace_sha256": key, "task_ids": sorted(ids)} for key, ids in sorted(workspaces.items()) if len(ids) > 1
    ]
    result["paired_influence"] = _paired_influence(result, workspaces, omission_margin_bps)
    return result


def _subset_bounds(counts: dict[str, int], k: int) -> dict[str, tuple[Fraction, Fraction]]:
    """Bound success in a uniform k-subset of one task's recorded attempts."""
    n = sum(counts.values())
    passed, failed = counts["task_passed"], counts["task_failed"]
    total = comb(n, k)

    def unanimous(size: int) -> Fraction:
        return Fraction(comb(size, k), total)

    # Each event is monotone. Assign all unscored slots to failure, then success.
    return {
        "any_pass": (1 - unanimous(n - passed), 1 - unanimous(failed)),
        "all_pass": (unanimous(passed), unanimous(n - failed)),
    }


def _joint_subset_bounds(attempts: list[dict[str, Any]], k: int) -> dict[str, dict[str, tuple[Fraction, Fraction]]]:
    """Keep the same k repetition IDs across all three verified conditions."""
    passed: dict[str, set[int]] = {}
    failed: dict[str, set[int]] = {}
    blocks = set()
    for attempt in attempts:
        name, index = attempt["condition"], attempt["repetition"]
        blocks.add(index)
        passed.setdefault(name, set())
        failed.setdefault(name, set())
        if attempt["status"] == "task_passed":
            passed[name].add(index)
        elif attempt["status"] == "task_failed":
            failed[name].add(index)
    total = comb(len(blocks), k)

    def exclusive(own: set[int], left: set[int], right: set[int]) -> tuple[Fraction, Fraction]:
        # Any: avoid both rivals, then remove subsets that also miss own.
        eligible = blocks - left - right
        any_count = comb(len(eligible), k) - comb(len(eligible - own), k)
        # All: within own, exclude subsets contained in either rival.
        all_count = (
            comb(len(own), k) - comb(len(own & left), k) - comb(len(own & right), k) + comb(len(own & left & right), k)
        )
        return Fraction(any_count, total), Fraction(all_count, total)

    result = {}
    for name in sorted(passed):
        left, right = (other for other in passed if other != name)
        metrics = {}
        # Each exclusive event increases with own successes and decreases
        # with rival successes. For failures, swap outcomes and any/all.
        for event, yes, no, rules in (
            ("only_success", passed, failed, ("any_pass", "all_pass")),
            ("only_failure", failed, passed, ("all_pass", "any_pass")),
        ):
            lower = exclusive(yes[name], blocks - no[left], blocks - no[right])
            upper = exclusive(blocks - no[name], yes[left], yes[right])
            for rule, low, high in zip(rules, lower, upper, strict=True):
                metrics[f"{rule}_{event}"] = low, high
        result[name] = metrics
    return result


def _retry_bounds(attempts: list[dict[str, Any]], k: int) -> dict[str, tuple[Fraction, Fraction] | None]:
    """Average work through the first pass or k slots in a uniform ordering of verified attempts."""
    n = len(attempts)
    total = comb(n, k)
    tokens = {}
    if all(row["usage"] is not None for row in attempts):
        tokens = {key: sum(row["usage"][key] for row in attempts) for key in TOKEN_KEYS}

    def expected(unscored_passes: bool) -> dict[str, Fraction]:
        passed = [
            row["status"] == "task_passed" or (unscored_passes and row["status"] != "task_failed") for row in attempts
        ]
        successes = sum(passed)

        def reached(group: int) -> Fraction:
            # A slot is used iff it is first among itself and all successes
            # and at least one member of that group appears within k draws.
            if group > n or group == 0:
                return Fraction()
            return Fraction(total - comb(n - group, k), total * group)

        win, miss = reached(successes), reached(successes + 1)
        work = {"attempts": successes * win + (n - successes) * miss}
        for key, subtotal in tokens.items():
            successful = sum(row["usage"][key] for row, success in zip(attempts, passed, strict=True) if success)
            work[key] = successful * win + (subtotal - successful) * miss
        return work

    # Earlier stopping only removes nonnegative costs. Every slot can be
    # first, so one missing usage precludes a complete token estimate.
    low, high = expected(True), expected(False)
    return {key: (low[key], high[key]) if key in low else None for key in ("attempts", *TOKEN_KEYS)}


def _subset_summary(
    tasks: list[dict[str, Any]], k: int, *, mode: Literal["marginal", "joint", "retry"]
) -> dict[str, Any]:
    """Average verified task bounds, never dropping a task with too few attempts."""
    details: dict[str, Any] = {}
    totals: dict[str, dict[str, tuple[Fraction, Fraction] | None]] = {}

    def encode(low: Fraction, high: Fraction) -> dict[str, Any]:
        return {"lower": fraction(low), "upper": fraction(high)}

    for task in tasks:
        name, counts = task["task_id"], task["attempt_status_counts"]
        if any(sum(row.values()) < k for row in counts.values()):
            details[name] = None
            continue
        details[name] = {}
        bounds: Mapping[str, Mapping[str, tuple[Fraction, Fraction] | None]]
        if mode == "retry":
            grouped: dict[str, list[dict[str, Any]]] = {condition: [] for condition in counts}
            for attempt in task["attempts"]:
                grouped[attempt["condition"]].append(attempt)
            bounds = {condition: _retry_bounds(rows, k) for condition, rows in grouped.items()}
        elif mode == "joint":
            bounds = _joint_subset_bounds(task["attempts"], k)
        else:
            bounds = {condition: _subset_bounds(row, k) for condition, row in counts.items()}
        for condition, metrics in bounds.items():
            accumulated = totals.setdefault(condition, {})
            details[name][condition] = {}
            for metric, interval in metrics.items():
                details[name][condition][metric] = encode(*interval) if interval is not None else None
                previous = accumulated.get(metric, (Fraction(), Fraction()))
                accumulated[metric] = (
                    (previous[0] + interval[0], previous[1] + interval[1])
                    if previous is not None and interval is not None
                    else None
                )

    return {
        "tasks": details,
        "equal_task_bounds": None
        if None in details.values()
        else {
            condition: {
                metric: encode(interval[0] / len(tasks), interval[1] / len(tasks)) if interval is not None else None
                for metric, interval in values.items()
            }
            for condition, values in totals.items()
        },
    }


def _attempt_subsets(tasks: list[dict[str, Any]], k: int) -> dict[str, Any]:
    """Describe retry outcomes and, for triples, exclusive successes and failures."""
    if type(k) is not int or k < 1:
        raise ValueError("Attempt subset size must be a positive integer")
    summary = _subset_summary(tasks, k, mode="marginal")
    result = {
        "k": k,
        "scope": "Uniform subsets without replacement from recorded attempts. Unscored outcomes vary from failure to success. These are descriptive bounds, not forecasts or confidence intervals.",
        "insufficient_tasks": [name for name, value in summary["tasks"].items() if value is None],
        "stop_after_pass": _subset_summary(tasks, k, mode="retry"),
        **summary,
    }
    if tasks and len(tasks[0]["attempt_status_counts"]) == 3:
        result["joint_outcomes"] = _subset_summary(tasks, k, mode="joint")
    return result


def _cache_breakdown(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    """Split verified input usage across all statuses, retaining unknown cache allocations."""
    names = sorted(tasks[0]["attempt_status_counts"])
    coverage = {name: {"reported": 0, "missing_cache": 0, "missing_usage": 0} for name in names}
    details: dict[str, dict[str, Any]] = {}
    means: dict[str, tuple[Fraction, Fraction, Fraction]] = {}

    def split(total: Fraction, low: Fraction, high: Fraction) -> dict[str, Any]:
        # Cached and uncached input sum to a fixed total, including for signed differences.
        return {
            "cached_input_tokens": {"lower": fraction(low), "upper": fraction(high)},
            "uncached_input_tokens": {"lower": fraction(total - high), "upper": fraction(total - low)},
        }

    for name in names:
        counts = coverage[name]
        total = lower = upper = Fraction()
        for task in tasks:
            rows = [a["usage"] for a in task["attempts"] if a["condition"] == name]
            inputs = cached = unspecified = 0
            missing = False
            for usage in rows:
                if usage is None:
                    counts["missing_usage"] += 1
                    missing = True
                    continue
                inputs += usage["input_tokens"]
                if "cached_input_tokens" in usage:
                    counts["reported"] += 1
                    cached += usage["cached_input_tokens"]
                else:
                    counts["missing_cache"] += 1
                    unspecified += usage["input_tokens"]
            values = details.setdefault(task["task_id"], {})
            if missing:
                values[name] = None
                continue
            n = len(rows)
            mean = Fraction(inputs, n)
            low, high = Fraction(cached, n), Fraction(cached + unspecified, n)
            values[name] = split(mean, low, high)
            total += mean
            lower += low
            upper += high
        if not counts["missing_usage"]:
            means[name] = total / len(tasks), lower / len(tasks), upper / len(tasks)

    def difference(name: str, other: str) -> dict[str, Any] | None:
        if name not in means or other not in means:
            return None
        total, low, high = means[name]
        reference, minimum, maximum = means[other]
        return split(total - reference, low - maximum, high - minimum)

    return {
        "scope": "All recorded attempts, including failures and unscored slots. Differences subtract the inner condition from the outer. No price or quality adjustment.",
        "coverage": coverage,
        "tasks": details,
        "equal_task_mean_per_attempt": {name: split(*means[name]) if name in means else None for name in names},
        "differences": {name: {other: difference(name, other) for other in names if other != name} for name in names},
    }


def _budget_status(attempt: dict[str, Any], limit: int) -> str:
    """Classify the conjunction of a scored pass and usage within the inclusive limit."""
    if attempt["status"] == "task_failed":
        return "failed"
    usage = attempt["usage"]
    if usage is not None and sum(usage[key] for key in TOKEN_KEYS) > limit:
        return "over_limit"
    if attempt["status"] != "task_passed" or usage is None:
        return "unknown"
    return "passed"


def _pass_within_tokens(tasks: list[dict[str, Any]], limit: int) -> dict[str, Any]:
    """Bound observed success under a common token threshold on verified repetition blocks."""
    names = sorted({row["condition"] for row in tasks[0]["attempts"]})
    counts = {name: dict.fromkeys(("passed", "failed", "over_limit", "unknown"), 0) for name in names}
    rates = {name: [Fraction(), Fraction()] for name in names}
    pairs = {(base, name): [Fraction(), Fraction()] for base in names for name in names if name != base}
    for task in tasks:
        scores: dict[str, dict[int, str]] = {name: {} for name in names}
        for attempt in task["attempts"]:
            name = attempt["condition"]
            status = _budget_status(attempt, limit)
            counts[name][status] += 1
            scores[name][attempt["repetition"]] = status
        denominator = len(tasks) * len(scores["default"])
        passed = {name: {r for r, status in rows.items() if status == "passed"} for name, rows in scores.items()}
        possible = {
            name: passed[name] | {r for r, status in rows.items() if status == "unknown"}
            for name, rows in scores.items()
        }
        for name in names:
            rates[name][0] += Fraction(len(passed[name]), denominator)
            rates[name][1] += Fraction(len(possible[name]), denominator)
        for (base, name), wins in pairs.items():
            # Match by repetition. The lower endpoint excludes even a possible baseline pass.
            wins[0] += Fraction(len(passed[name] - possible[base]), denominator)
            wins[1] += Fraction(len(possible[name] - passed[base]), denominator)

    def interval(low: Fraction, high: Fraction) -> dict[str, Any]:
        return {"lower": fraction(low), "upper": fraction(high)}

    comparisons: dict[str, dict[str, Any]] = {}
    for (base, name), wins in pairs.items():
        if name == "default":
            continue
        low = rates[name][0] - rates[base][1]
        high = rates[name][1] - rates[base][0]
        comparisons.setdefault(base, {})[name] = {
            "difference": interval(low, high),
            "candidate_only": interval(wins[0], wins[1]),
            "baseline_only": interval(*pairs[name, base]),
        }
    return {
        "limit": limit,
        "task_count": len(tasks),
        "counts": counts,
        "equal_task_rates": {name: interval(lo, hi) for name, (lo, hi) in rates.items()},
        "comparisons": comparisons,
        "scope": "Observed passes within input plus output tokens. Bounds include unknowns. No enforced stopping rule.",
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the offline multi-task plan replay interface.

    Returns
    -------
    ArgumentParser
        Parser requiring the frozen plan path.
    """
    parser = ReportParser(prog=Path(__file__).name, description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--verify-only", action="store_true", help="Run all requested checks and print only status and plan digests."
    )
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument(
        "--expect-plan-sha256", help="Require the exact plan digest captured before collecting outcomes."
    )
    parser.add_argument(
        "--omission-margin-bps",
        type=int,
        metavar="BPS",
        help="Fewest tasks or whole workspaces whose omission leaves a candidate lead at or below BPS (0 to 10000)",
    )
    parser.add_argument(
        "--pass-within-tokens",
        type=int,
        metavar="N",
        help="Bound pass rates and matched differences within N input plus output tokens per attempt",
    )
    parser.add_argument(
        "--cache-breakdown",
        action="store_true",
        help="Split cached and uncached input per attempt across all outcomes, with bounds for missing cache counts",
    )
    parser.add_argument(
        "--attempt-subset-size",
        type=int,
        metavar="K",
        help="Bound success, consistency and work through the first pass for up to K recorded attempts",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Verify a multi-task plan and print its JSON result.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments without the script name. None reads the process
        argument list.

    Returns
    -------
    int
        Zero for a verified plan or one for reported input or evidence errors.
        Argument parsing uses argparse's usual exit behavior.
    """
    args = build_parser().parse_args(argv)
    try:
        limit = args.pass_within_tokens
        if limit is not None and limit < 1:
            raise ValueError("Token limit must be a positive integer")
        k = args.attempt_subset_size
        if k is not None and k < 1:
            raise ValueError("Attempt subset size must be a positive integer")
        result = run_plan(
            args.plan, omission_margin_bps=args.omission_margin_bps, expected_sha256=args.expect_plan_sha256
        )
        if limit is not None:
            result["pass_within_tokens"] = _pass_within_tokens(result["tasks"], limit)
        if args.cache_breakdown:
            result["cache_breakdown"] = _cache_breakdown(result["tasks"])
        if k is not None:
            result["attempt_subsets"] = _attempt_subsets(result["tasks"], k)
        if args.verify_only:
            result = {"plan_sha256": result["plan_sha256"]}
    except REPORT_ERRORS as exc:
        print(
            json.dumps(
                {"ok": False, "error": diagnostic(exc, "Check the plan, protocols and retained attempts.")}, indent=2
            )
        )
        return 1
    print(json.dumps({"ok": True, **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
