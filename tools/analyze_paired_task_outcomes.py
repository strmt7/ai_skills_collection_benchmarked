"""Analyze one scored paired outcome per task under an explicit statistical plan.

The calculation does not establish sampling independence, preregistration,
model identity, or superiority. Recorded trials must first pass the existing
multi-task verifier; repeated or unscored outcomes are not silently discarded.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from bisect import bisect_left
from collections import Counter
from fractions import Fraction
from itertools import combinations
from pathlib import Path
from typing import Any

from _paired_interval import MAX_PAIRED_TASKS
from _paired_interval import binomial_upper as _binomial_upper
from _trial_report_cli import REPORT_ERRORS, ReportParser, diagnostic
from _trial_summary import fraction
from _trial_transcript import strict_json
from plan_paired_task_power import probability
from summarize_multi_task_trials import run_plan

PLAN_FIELDS = {
    "schema_version",
    "trial_plan_sha256",
    "partition",
    "baseline",
    "candidate",
    "alternative",
    "family_comparisons",
    "family_alpha",
}


def _plan_probability(value: Any, label: str) -> Fraction:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a decimal string")
    try:
        return Fraction(probability(value))
    except argparse.ArgumentTypeError as exc:
        raise ValueError(f"Invalid {label.lower()}") from exc


def parse_plan(data: Any) -> dict[str, Any]:
    """Validate recorded choices for a paired task analysis.

    Parameters
    ----------
    data : Any
        Decoded JSON object with the trial plan digest, partition and analysis choices.

    Returns
    -------
    dict
        The original validated analysis plan.

    Raises
    ------
    ValueError
        If the schema, digest or analysis choices are invalid.
    """
    if not isinstance(data, dict):
        raise ValueError("Analysis plan fields differ from the required schema")
    version = data.get("schema_version")
    if type(version) is not int or version not in (1, 2, 3):
        raise ValueError("Invalid analysis plan version")
    fields = PLAN_FIELDS.copy()
    if version >= 2:
        fields.add("minimum_population_gain")
        if "second_baseline" in data:
            fields.add("second_baseline")
    if version == 3:
        fields.add("minimum_observed_gain")
    if set(data) != fields:
        raise ValueError("Analysis plan fields differ from the required schema")
    if version >= 2:
        threshold = _plan_probability(data["minimum_population_gain"], "Minimum population gain")
        if not 0 < threshold < 1:
            raise ValueError("Minimum population gain must be strictly between zero and one")
    if version == 3:
        _plan_probability(data["minimum_observed_gain"], "Minimum observed gain")
    digest = data["trial_plan_sha256"]
    if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("Analysis plan requires a lowercase trial-plan SHA-256")
    if any(not isinstance(data[key], str) or not data[key].strip() for key in ("partition", "baseline", "candidate")):
        raise ValueError("Partition and both conditions must be nonempty strings")
    if data["baseline"] == data["candidate"] or data["alternative"] not in ("greater", "two-sided"):
        raise ValueError("Choose distinct conditions and a supported alternative")
    comparisons = data["family_comparisons"]
    if type(comparisons) is not int or not 1 <= comparisons <= 1000:
        raise ValueError("Family comparisons must be an integer from 1 to 1000")
    if "second_baseline" in data:
        second = data["second_baseline"]
        if not isinstance(second, str) or not second.strip() or second in (data["baseline"], data["candidate"]):
            raise ValueError("Choose a distinct second baseline")
        if comparisons != 2:
            raise ValueError("A two-baseline plan requires a family of two comparisons")
    alpha = _plan_probability(data["family_alpha"], "Family alpha")
    if not 0 < alpha < 1:
        raise ValueError("Family alpha must be strictly between 0 and 1")
    return data


def _binomial_prefix(n: int, maximum: int) -> int:
    """Sum exact binomial coefficients from zero through the requested index."""
    if maximum < 0:
        return 0
    coefficient = total = 1
    for k in range(1, maximum + 1):
        coefficient = coefficient * (n - k + 1) // k
        total += coefficient
    return total


def exact_p_value(candidate_only: int, baseline_only: int, alternative: str) -> Fraction:
    """Compute the exact conditional tail under equal discordant probabilities.

    Parameters
    ----------
    candidate_only : int
        Number of tasks passed only by the candidate.
    baseline_only : int
        Number of tasks passed only by the baseline.
    alternative : str
        Either greater for the candidate-favoring tail or two-sided.

    Returns
    -------
    fractions.Fraction
        The exact p-value, including one when there are no discordant outcomes.

    Raises
    ------
    ValueError
        If counts are invalid, total discordance exceeds 5,000 or the alternative is unsupported.
    """
    if any(type(x) is not int or x < 0 for x in (candidate_only, baseline_only)):
        raise ValueError("Discordant counts must be nonnegative integers")
    n = candidate_only + baseline_only
    if n > MAX_PAIRED_TASKS or alternative not in ("greater", "two-sided"):
        raise ValueError("Unsupported discordance count or alternative")
    if not n:
        return Fraction(1)
    denominator = 1 << n
    if alternative == "greater":
        # Symmetry and the exact complement choose the shorter integer sum.
        if candidate_only <= baseline_only:
            numerator = denominator - _binomial_prefix(n, candidate_only - 1)
        else:
            numerator = _binomial_prefix(n, baseline_only)
    else:
        numerator = min(denominator, 2 * _binomial_prefix(n, min(candidate_only, baseline_only)))
    return Fraction(numerator, denominator)


def paired_difference_interval(
    wins: int, losses: int, n: int, family_alpha: Fraction, family_size: int
) -> tuple[Fraction, Fraction]:
    """Compute a conservative familywise paired difference interval.

    Parameters
    ----------
    wins : int
        Number of candidate-only passes.
    losses : int
        Number of baseline-only passes.
    n : int
        Number of scored pairs, from 1 through 5,000.
    family_alpha : fractions.Fraction
        Family error probability strictly between zero and one.
    family_size : int
        Number of prespecified comparisons, from 1 through 1,000.

    Returns
    -------
    tuple of fractions.Fraction
        Lower and upper bounds for the difference between the two discordant probabilities.

    Raises
    ------
    ValueError
        If the counts, family size or family error probability are invalid.
    """
    if (
        any(type(value) is not int for value in (wins, losses, n, family_size))
        or not 1 <= n <= MAX_PAIRED_TASKS
        or wins < 0
        or losses < 0
        or wins + losses > n
        or not 1 <= family_size <= 1000
        or not isinstance(family_alpha, Fraction)
        or not 0 < family_alpha < 1
    ):
        raise ValueError("Invalid paired interval parameters")
    # Four one-sided binomial bounds per comparison; the union bound controls
    # the full declared family without requiring win/loss independence.
    tail = family_alpha / (4 * family_size)
    bounds: dict[int, Fraction] = {}
    return _difference_lower(wins, losses, n, tail, bounds), -_difference_lower(losses, wins, n, tail, bounds)


def _difference_lower(wins: int, losses: int, n: int, tail: Fraction, bounds: dict[int, Fraction]) -> Fraction:
    """Reuse exact endpoints across both directions of the same interval."""
    for count in (losses, n - wins):
        if count not in bounds:
            bounds[count] = _binomial_upper(count, n, tail)
    return 1 - bounds[n - wins] - bounds[losses]


def analyze(report: dict[str, Any], plan: dict[str, Any]) -> dict[str, Any]:
    """Apply a recorded analysis plan to independently verified task results.

    Parameters
    ----------
    report : dict
        Verified multi-task report with one scored comparison for each selected task.
    plan : dict
        Analysis choices bound to the same trial plan digest and partition.

    Returns
    -------
    dict
        The paired counts, effect, uncertainty, test result and interpretation limits.

    Raises
    ------
    ValueError
        If the plan and report disagree or the selected task outcomes cannot be paired.
    KeyError or TypeError
        If the supplied report is missing expected fields or has invalid field types.
    """
    plan = parse_plan(plan)
    if report["plan_sha256"] != plan["trial_plan_sha256"] or report["partition"] != plan["partition"]:
        raise ValueError("Analysis plan does not bind the verified trial plan and partition")
    baselines = [plan["baseline"]]
    if "second_baseline" in plan:
        baselines.append(plan["second_baseline"])
    definitions = report["condition_definitions"]
    if not isinstance(definitions, dict) or plan["candidate"] not in definitions or plan["baseline"] not in definitions:
        raise ValueError("Analysis conditions are not both in the verified trial plan")
    if "second_baseline" in plan and plan["second_baseline"] not in definitions:
        raise ValueError("Verified trial conditions do not include the second baseline")
    tasks = report["tasks"]
    if (
        not isinstance(tasks, list)
        or not 1 <= len(tasks) <= MAX_PAIRED_TASKS
        or type(report["task_count"]) is not int
        or report["task_count"] != len(tasks)
    ):
        raise ValueError(f"One to {MAX_PAIRED_TASKS} verified tasks are required")
    ids = [task["task_id"] for task in tasks]
    if any(not isinstance(task_id, str) or not task_id.strip() for task_id in ids) or len(set(ids)) != len(ids):
        raise ValueError("Task identities must be unique nonempty strings")
    alpha = Fraction(probability(plan["family_alpha"]))
    result: dict[str, Any] = {
        "method": "exact conditional paired binary test with Bonferroni adjustment",
        "plan_sha256": report["plan_sha256"],
        "partition": report["partition"],
        "model_requested": report["model_requested"],
        "reasoning_effort_requested": report["reasoning_effort_requested"],
        "candidate": plan["candidate"],
        "alternative": plan["alternative"],
        "tasks": len(tasks),
        "family_comparisons": plan["family_comparisons"],
        "family_alpha": fraction(alpha),
        "task_independence_verified": False,
        "preregistration_verified": False,
        "provider_model_identity_verified": False,
        "quality_superiority_established": False,
        "limitations": [
            "The conditional test assumes independent task pairs sampled from an appropriate target population and equal discordant probabilities under the null; these assumptions are not verified.",
            "One attempt per condition per task is required; unscored outcomes and repeated trials are rejected rather than counted as failures or independent tasks.",
            "The conservative difference interval assumes independent, identically distributed task pairs; it combines binomial bounds by a union bound across the complete declared family.",
            "The recorded analysis plan and matching hashes do not prove preregistration, holdout integrity, or absence of optional stopping or selective reporting.",
            "Snapshot sensitivity varies both outcomes of each incomplete or mismatched pair. Equal reported identifiers within a pair do not verify identity or rule out drift across tasks. These ranges are not confidence intervals.",
            "Bonferroni adjustment is only valid for a correctly specified complete family of comparisons; multiple looks and unrecorded tests are not controlled.",
            "A two-sided rejection is not evidence of improvement in a particular direction, and a p-value is not an effect size or probability of superiority.",
            "Provider snapshot identifiers are reported metadata, not independently authenticated model identity; missing or differing identifiers limit interpretation.",
            "This calculation does not establish model or skill superiority, generalization, grading authenticity, or causal effects.",
        ],
    }
    margin = Fraction(probability(plan["minimum_population_gain"])) if plan["schema_version"] >= 2 else None
    minimum = Fraction(probability(plan["minimum_observed_gain"])) if plan["schema_version"] == 3 else None
    if margin is not None:
        result["minimum_population_gain"] = fraction(margin)
    if minimum is not None:
        result["minimum_observed_gain"] = fraction(minimum)
    conditions = [plan["candidate"], *baselines]
    matched = [_matched_task(task["attempts"], conditions) for task in tasks]
    pairs = [_comparison(matched, plan, baseline, alpha, margin, minimum) for baseline in baselines]
    if len(pairs) == 1:
        result.update(pairs[0])
    else:
        result["joint_outcomes"] = _joint_outcomes(matched, conditions)
        result["comparisons"] = pairs
        result["both_lower_bounds_exceed_margin"] = all(pair["familywise_lower_bound_exceeds_margin"] for pair in pairs)
        if minimum is not None:
            result["both_favorable_and_margin"] = all(pair["favorable_and_margin"] for pair in pairs)
            result["joint_snapshot_sensitivity"] = _joint_sensitivity(pairs)
            # Changing a shared task can overturn either comparison. Breaking
            # their conjunction only requires breaking the more fragile one.
            result["minimum_task_replacements_to_fail_either"] = min(
                pair["minimum_task_replacements_to_fail"] for pair in pairs
            )
    return result


_MatchedTask = dict[str, tuple[bool, str | None]]
_SNAPSHOT_GROUPS = ("same", "different", "incomplete")


def _matched_task(attempts: list[dict[str, Any]], conditions: list[str]) -> _MatchedTask:
    """Bind all selected conditions to a single scored repetition before counting."""
    matched: _MatchedTask = {}
    repetition = None
    for attempt in attempts:
        name = attempt["condition"]
        if name not in conditions:
            continue
        index = attempt["repetition"]
        if name in matched or type(index) is not int or (repetition is not None and index != repetition):
            raise ValueError("Each task requires exactly one matched attempt per compared condition")
        repetition = index
        if attempt["status"] not in {"task_passed", "task_failed"}:
            raise ValueError("Unscored attempts cannot enter this analysis")
        snapshot = attempt.get("provider_model_snapshot")
        if snapshot is not None and (not isinstance(snapshot, str) or not snapshot.strip()):
            raise ValueError("Invalid reported snapshot identifier")
        matched[name] = (attempt["status"] == "task_passed", snapshot)
    if len(matched) != len(conditions):
        raise ValueError("Each task requires exactly one matched attempt per compared condition")
    return matched


def _snapshot_group(*identifiers: str | None) -> str:
    if None in identifiers:
        return "incomplete"
    return "same" if len(set(identifiers)) == 1 else "different"


def _joint_outcomes(tasks: list[_MatchedTask], conditions: list[str]) -> list[dict[str, Any]]:
    """Partition the shared roster by passing conditions without exposing task identifiers."""
    counts: dict[tuple[str, ...], Counter[str]] = {
        group: Counter() for size in range(len(conditions) + 1) for group in combinations(conditions, size)
    }
    for task in tasks:
        passed = tuple(name for name in conditions if task[name][0])
        group = _snapshot_group(*(snapshot for _, snapshot in task.values()))
        counts[passed][group] += 1
    return [
        {
            "passed": list(names),
            "tasks": groups.total(),
            "reported_snapshots": {key: groups[key] for key in _SNAPSHOT_GROUPS},
        }
        for names, groups in counts.items()
    ]


def _joint_sensitivity(pairs: list[dict[str, Any]]) -> dict[str, Any]:
    """Both best cases coexist, as do both worst cases, with one candidate per task."""
    first = pairs[0]["snapshot_sensitivity"]
    labels = {pair["snapshot_sensitivity"]["shared_candidate_stability"] for pair in pairs}
    # Every variable candidate can pass against both controls at once or
    # fail against both. Unmatched baseline outcomes vary independently.
    return {
        "variable_candidate_tasks": (
            first["uncertain_pairs"] - first["fixed_candidate_passes"] - first["fixed_candidate_failures"]
        ),
        "combined_decision_stability": (
            "never" if "never" in labels else "always" if labels == {"always"} else "sometimes"
        ),
    }


def _comparison(
    tasks: list[_MatchedTask],
    plan: dict[str, Any],
    baseline: str,
    alpha: Fraction,
    margin: Fraction | None,
    minimum: Fraction | None,
) -> dict[str, Any]:
    """Apply one comparison to the full shared task roster."""
    candidate = plan["candidate"]
    outcomes: Counter[str] = Counter()
    snapshots: Counter[str] = Counter()
    net_by_snapshot: Counter[str] = Counter()
    matched_wins = 0
    fixed_passes = fixed_failures = 0
    other = None
    if minimum is not None and "second_baseline" in plan:
        other = plan["second_baseline"] if baseline == plan["baseline"] else plan["baseline"]
    identifiers: set[str] = set()
    for task in tasks:
        first_pass, first_snapshot = task[baseline]
        second_pass, second_snapshot = task[candidate]
        outcome = (
            "both_passed"
            if first_pass and second_pass
            else "baseline_only_passed"
            if first_pass
            else "candidate_only_passed"
            if second_pass
            else "neither_passed"
        )
        outcomes[outcome] += 1
        identifiers.update(value for value in (first_snapshot, second_snapshot) if value is not None)
        category = _snapshot_group(first_snapshot, second_snapshot)
        snapshots[category] += 1
        if category == "same" and second_pass and not first_pass:
            matched_wins += 1
        if category != "same" and other is not None and _snapshot_group(second_snapshot, task[other][1]) == "same":
            # A matching pair with the other baseline fixes the candidate
            # even though this baseline's outcome may still change.
            if second_pass:
                fixed_passes += 1
            else:
                fixed_failures += 1
        net_by_snapshot[category] += int(second_pass) - int(first_pass)
    uncertain = snapshots["different"] + snapshots["incomplete"]
    matched_net = net_by_snapshot["same"]
    wins, losses = outcomes["candidate_only_passed"], outcomes["baseline_only_passed"]

    n = len(tasks)
    family = plan["family_comparisons"]

    def test_counts(win_count: int, loss_count: int) -> tuple[Fraction, Fraction, Fraction, bool]:
        gain = Fraction(win_count - loss_count, n)
        p_value = exact_p_value(win_count, loss_count, plan["alternative"])
        adjusted = min(Fraction(1), p_value * family)
        favorable = minimum is not None and adjusted <= alpha and gain > 0 and gain >= minimum
        return gain, p_value, adjusted, favorable

    def qualifies(win_count: int, loss_count: int) -> bool:
        # A hypothetical replacement needs only the lower limit, and only
        # when both the adjusted test and observed gain already pass.
        _, _, _, passes_test = test_counts(win_count, loss_count)
        if margin is None or not passes_test:
            return False
        return _difference_lower(win_count, loss_count, n, alpha / (4 * family), {}) > margin

    gain, p_value, adjusted, favorable = test_counts(wins, losses)
    lower, upper = paired_difference_interval(wins, losses, n, alpha, family)
    combined = favorable and margin is not None and lower > margin
    result: dict[str, Any] = {
        "baseline": baseline,
        "outcomes": {
            name: outcomes[name]
            for name in ("both_passed", "baseline_only_passed", "candidate_only_passed", "neither_passed")
        },
        "candidate_minus_baseline_pass_rate": fraction(gain),
        "familywise_candidate_minus_baseline_interval": {
            "lower": fraction(lower),
            "upper": fraction(upper),
            "confidence_level": fraction(1 - alpha),
            "method": "Bonferroni combination of outward-rounded exact binomial bounds",
        },
        "exact_conditional_p_value": fraction(p_value),
        "bonferroni_adjusted_p_value": fraction(adjusted),
        "reject_equal_discordance_under_assumptions": adjusted <= alpha,
        "reported_snapshot_pairs": {key: snapshots[key] for key in _SNAPSHOT_GROUPS},
        "snapshot_sensitivity": {
            "net_wins_by_snapshot_pair": {key: net_by_snapshot[key] for key in _SNAPSHOT_GROUPS},
            "uncertain_pairs": uncertain,
            "lower": fraction(Fraction(matched_net - uncertain, len(tasks))),
            "upper": fraction(Fraction(matched_net + uncertain, len(tasks))),
        },
        "distinct_reported_snapshot_identifiers": len(identifiers),
    }
    if margin is not None:
        result["familywise_lower_bound_exceeds_margin"] = lower > margin
        if minimum is not None:
            result["favorable_rejection"] = favorable
            result["favorable_and_margin"] = combined
            # For a fixed number of changed tasks, flipping wins directly
            # to losses minimizes wins and maximizes losses simultaneously.
            # The first failing count exists by the time all wins are lost.
            result["minimum_task_replacements_to_fail"] = (
                1 + bisect_left(range(1, wins + 1), True, key=lambda k: not qualifies(wins - k, losses + k))
                if combined
                else 0
            )
            # Replacing a loss with a tie or a tie with a win can only help the
            # gain and lower endpoint. For a positive gain, neither exact
            # p-value can increase. Only the opposite extreme needs checking.
            matched_losses = matched_wins - matched_net

            def stability(replacements: int) -> str:
                if combined:
                    if not qualifies(matched_wins, matched_losses + replacements):
                        return "sometimes"
                    return "always"
                if qualifies(matched_wins + replacements, matched_losses):
                    return "sometimes"
                return "never"

            sensitivity = result["snapshot_sensitivity"]
            independent = stability(uncertain) if uncertain else ("always" if combined else "never")
            sensitivity["combined_decision_stability"] = independent
            if other is not None:
                sensitivity["fixed_candidate_passes"] = fixed_passes
                sensitivity["fixed_candidate_failures"] = fixed_failures
                # A fixed pass prevents a loss. A fixed failure prevents a win.
                blocked = fixed_passes if combined else fixed_failures
                sensitivity["shared_candidate_stability"] = (
                    stability(uncertain - blocked) if blocked and independent == "sometimes" else independent
                )
    return result


def build_parser() -> argparse.ArgumentParser:
    """Build the command parser for paired task analysis.

    Returns
    -------
    argparse.ArgumentParser
        Parser for the multi-task trial plan and the recorded analysis plan.
    """
    parser = ReportParser(prog=Path(__file__).name, description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--verify-only", action="store_true", help="Run all requested checks and print only status and plan digests."
    )
    parser.add_argument("--plan", type=Path, required=True, help="Multi-task trial plan")
    parser.add_argument("--analysis-plan", type=Path, required=True, help="Recorded statistical analysis choices")
    parser.add_argument("--compact", action="store_true", help="Emit the same JSON fields without layout whitespace")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Verify the trial plan and print a paired analysis result.

    Parameters
    ----------
    argv : list of str or None, optional
        Arguments excluding the executable name. None uses the process arguments.

    Returns
    -------
    int
        Zero for verified analysis, or one for a JSON error on standard output.

    Raises
    ------
    SystemExit
        If argparse prints help or rejects the command arguments.
    """
    args = build_parser().parse_args(argv)
    try:
        raw = args.analysis_plan.read_bytes()
        plan = parse_plan(strict_json(raw.decode("utf-8")))
        report = run_plan(args.plan, expected_sha256=plan["trial_plan_sha256"])
        result = analyze(report, plan)
        if args.analysis_plan.read_bytes() != raw:
            raise ValueError("Analysis plan changed during verification")
        result["analysis_plan_sha256"] = hashlib.sha256(raw).hexdigest()
        if args.verify_only:
            result = {key: result[key] for key in ("plan_sha256", "analysis_plan_sha256")}
    except REPORT_ERRORS as exc:
        result = {
            "ok": False,
            "error": diagnostic(exc, "Check the analysis plan, matched conditions and scored outcomes."),
        }
    else:
        result = {"ok": True, **result}
    print(
        json.dumps(
            result, indent=None if args.compact else 2, separators=(",", ":") if args.compact else None, allow_nan=False
        )
    )
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
