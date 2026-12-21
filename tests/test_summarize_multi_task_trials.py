import copy
import itertools
import json
import shutil
from fractions import Fraction
from pathlib import Path

import _trial_summary as summary_core
import pytest
import summarize_agent_trials as single
import summarize_multi_task_trials as target
from _trial_comparisons import compare_blocks

pytest_plugins = ("test_summarize_agent_trials",)


DEFINITIONS = {"default": {"skills": []}, "candidate": {"skills": ["fixed-bundle"]}}


def report(task, baseline, candidate):
    attempts = [
        *(
            {"repetition": index, "condition": "default", "status": status, "usage": None}
            for index, status in enumerate(baseline, 1)
        ),
        *(
            {"repetition": index, "condition": "candidate", "status": status, "usage": None}
            for index, status in enumerate(candidate, 1)
        ),
    ]
    return {
        "task_id": task,
        "protocol_sha256": task * 64,
        "grading_manifest_sha256": "f" * 64,
        "expected_grading_cases": 2,
        "limitations": ["fixture limitation"],
        "block_comparison": compare_blocks(attempts, set(DEFINITIONS)),
        "model_requested": "model",
        "reasoning_effort_requested": "high",
        "partition": "development",
        "task_count": 1,
        "conditions": {
            "default": {"planned_attempts": len(baseline)},
            "candidate": {"planned_attempts": len(candidate)},
        },
        "attempts": attempts,
    }


def three_condition_report(task, default, candidate, reference):
    item = report(task, default, candidate)
    item["attempts"].extend(
        {"repetition": index, "condition": "karpathy", "status": status, "usage": None}
        for index, status in enumerate(reference, 1)
    )
    definitions = {**DEFINITIONS, "karpathy": {"skills": ["reference-bundle"]}}
    item["conditions"]["karpathy"] = {"planned_attempts": len(reference)}
    item["block_comparison"] = compare_blocks(item["attempts"], set(definitions))
    return item, definitions


@pytest.mark.parametrize("reference,candidate", itertools.product(sorted(summary_core.STATUSES), repeat=2))
def test_direct_non_default_comparisons_keep_matched_outcomes_and_unscored_bounds(reference, candidate):
    item, definitions = three_condition_report("a", ["harness_error"], [candidate], [reference])
    result = summary_core.aggregate([item], [definitions])
    direct = result["non_default_comparisons"]["karpathy"]["candidate"]
    reverse = result["non_default_comparisons"]["candidate"]["karpathy"]
    assert direct["baseline"] == "karpathy" and direct["candidate"] == "candidate"
    assert direct["planned_tasks"] == 1
    scored = reference in summary_core.SCORED and candidate in summary_core.SCORED
    assert direct["fully_scored_tasks"] == int(scored)
    counts = direct["paired_outcomes"]["pooled_block_counts"]
    assert sum(counts.values()) == 1
    assert counts["unscored"] == int(not scored)
    difference = int(candidate == "task_passed") - int(reference == "task_passed")
    lower = difference - int(reference not in summary_core.SCORED)
    upper = difference + int(candidate not in summary_core.SCORED)
    sensitivity = direct["missing_outcome_sensitivity"]
    assert sensitivity["equal_task_weight_lower"] == {"numerator": lower, "denominator": 1}
    assert sensitivity["equal_task_weight_upper"] == {"numerator": upper, "denominator": 1}
    if scored:
        assert direct["equal_task_weight_mean_difference"] == {"numerator": difference, "denominator": 1}
        assert reverse["equal_task_weight_mean_difference"] == {"numerator": -difference, "denominator": 1}
    else:
        assert direct["equal_task_weight_mean_difference"] is None
        assert reverse["equal_task_weight_mean_difference"] is None
    assert result["comparisons"]["candidate"]["equal_task_weight_mean_difference"] is None


def test_direct_non_default_comparison_weights_tasks_and_uses_its_own_token_and_snapshot_pairs():
    first, definitions = three_condition_report("a", ["task_failed"], ["task_passed"], ["task_failed"])
    second, _ = three_condition_report("b", ["task_passed"] * 4, ["task_passed"] * 4, ["task_passed"] * 4)
    for attempt in second["attempts"]:
        condition = attempt["condition"]
        attempt["usage"] = {
            "input_tokens": {"default": 99, "candidate": 8, "karpathy": 10}[condition],
            "output_tokens": 3,
        }
        attempt["provider_model_snapshot"] = "v1" if condition != "default" else "other"
    second["block_comparison"] = compare_blocks(second["attempts"], set(definitions))
    result = summary_core.aggregate([first, second], [definitions, definitions])
    direct = result["non_default_comparisons"]["karpathy"]["candidate"]
    assert direct["equal_task_weight_mean_difference"] == {"numerator": 1, "denominator": 2}
    assert direct["paired_outcomes"]["equal_task_weight_block_fractions"]["candidate_only_passed"] == {
        "numerator": 1,
        "denominator": 2,
    }
    assert direct["model_snapshot_evidence"]["same_reported_identifier_pairs"] == 4
    assert direct["model_snapshot_evidence"]["incomplete_pairs"] == 1
    assert direct["paired_token_differences"]["comparable_blocks"] == 4
    assert direct["paired_token_differences"]["equal_task_weight_mean_delta"] is None
    assert direct["paired_token_differences"]["tasks"][1]["mean_delta"]["input_tokens"] == {
        "numerator": -2,
        "denominator": 1,
    }


def test_direct_non_default_bounds_match_all_binary_completions_for_two_repetitions():
    statuses = sorted(summary_core.STATUSES)
    for reference in itertools.product(statuses, repeat=2):
        for candidate in itertools.product(statuses, repeat=2):
            item, definitions = three_condition_report("a", ["task_passed"] * 2, candidate, reference)
            pairs = summary_core.aggregate([item], [definitions])["non_default_comparisons"]
            direct = pairs["karpathy"]["candidate"]
            possibilities = [
                (1,) if status == "task_passed" else (0,) if status == "task_failed" else (0, 1)
                for status in (*reference, *candidate)
            ]
            values = [
                Fraction(sum(completion[2:]) - sum(completion[:2]), 2)
                for completion in itertools.product(*possibilities)
            ]
            bounds = direct["missing_outcome_sensitivity"]
            assert Fraction(**bounds["equal_task_weight_lower"]) == min(values)
            assert Fraction(**bounds["equal_task_weight_upper"]) == max(values)
            reverse = pairs["candidate"]["karpathy"]
            reverse_bounds = reverse["missing_outcome_sensitivity"]
            assert Fraction(**reverse_bounds["equal_task_weight_lower"]) == -max(values)
            assert Fraction(**reverse_bounds["equal_task_weight_upper"]) == -min(values)


def test_direct_non_default_fully_observed_token_deltas_are_not_computed_against_default():
    item, definitions = three_condition_report("a", ["task_passed"], ["task_passed"], ["task_passed"])
    for attempt in item["attempts"]:
        attempt["usage"] = {
            "input_tokens": {"default": 90, "candidate": 6, "karpathy": 10}[attempt["condition"]],
            "output_tokens": {"default": 90, "candidate": 7, "karpathy": 5}[attempt["condition"]],
        }
    item["block_comparison"] = compare_blocks(item["attempts"], set(definitions))
    pairs = summary_core.aggregate([item], [definitions])["non_default_comparisons"]
    assert pairs["karpathy"]["candidate"]["paired_token_differences"]["equal_task_weight_mean_delta"] == {
        "input_tokens": {"numerator": -4, "denominator": 1},
        "output_tokens": {"numerator": 2, "denominator": 1},
    }
    assert pairs["candidate"]["karpathy"]["paired_token_differences"]["equal_task_weight_mean_delta"] == {
        "input_tokens": {"numerator": 4, "denominator": 1},
        "output_tokens": {"numerator": -2, "denominator": 1},
    }


def test_tasks_have_equal_weight_instead_of_pooled_attempt_weight():
    reports = [
        report("a", ["task_passed"], ["task_passed"]),
        report("b", ["task_failed"] * 4, ["task_passed"] * 4),
    ]
    result = summary_core.aggregate(reports, [DEFINITIONS, copy.deepcopy(DEFINITIONS)])
    comparison = result["comparisons"]["candidate"]
    assert comparison == {
        "planned_tasks": 2,
        "fully_scored_tasks": 2,
        "unscored_tasks": 0,
        "equal_task_weight_mean_difference": {"numerator": 1, "denominator": 2},
    }
    assert result["quality_superiority_established"] is False


def test_paired_outcomes_show_opposing_task_effects_without_pooling_their_weights():
    reports = [
        report("a", ["task_passed"], ["task_failed"]),
        report("b", ["task_failed"] * 4, ["task_passed"] * 4),
    ]
    result = summary_core.aggregate(reports, [DEFINITIONS, DEFINITIONS])
    paired = result["paired_outcomes"]["candidate"]
    assert paired["planned_tasks"] == 2
    assert paired["planned_blocks"] == 5
    assert paired["pooled_block_counts"]["candidate_only_passed"] == 4
    assert paired["pooled_block_counts"]["baseline_only_passed"] == 1
    assert paired["equal_task_weight_block_fractions"]["candidate_only_passed"] == {"numerator": 1, "denominator": 2}
    assert paired["equal_task_weight_block_fractions"]["baseline_only_passed"] == {"numerator": 1, "denominator": 2}
    assert paired["task_direction_counts"] == {
        "candidate_ahead": 1,
        "baseline_ahead": 1,
        "equal": 0,
        "unscored": 0,
    }
    assert result["comparisons"]["candidate"]["equal_task_weight_mean_difference"] == {
        "numerator": 0,
        "denominator": 1,
    }


def test_paired_outcomes_distinguish_agreement_from_opposing_wins():
    agreement = report("a", ["task_passed", "task_failed"], ["task_passed", "task_failed"])
    disagreement = report("b", ["task_passed", "task_failed"], ["task_failed", "task_passed"])
    first = summary_core.aggregate([agreement], [DEFINITIONS])
    second = summary_core.aggregate([disagreement], [DEFINITIONS])
    assert (
        first["comparisons"]["candidate"]["equal_task_weight_mean_difference"]
        == second["comparisons"]["candidate"]["equal_task_weight_mean_difference"]
    )
    assert first["paired_outcomes"]["candidate"]["pooled_block_counts"] == {
        "both_passed": 1,
        "candidate_only_passed": 0,
        "baseline_only_passed": 0,
        "neither_passed": 1,
        "unscored": 0,
    }
    assert second["paired_outcomes"]["candidate"]["pooled_block_counts"] == {
        "both_passed": 0,
        "candidate_only_passed": 1,
        "baseline_only_passed": 1,
        "neither_passed": 0,
        "unscored": 0,
    }


def test_paired_outcomes_keep_unscored_blocks_and_tasks_visible():
    reports = [
        report("a", ["task_passed"], ["timed_out"]),
        report("b", ["task_failed"] * 2, ["task_passed"] * 2),
    ]
    result = summary_core.aggregate(reports, [DEFINITIONS, DEFINITIONS])
    paired = result["paired_outcomes"]["candidate"]
    assert paired["pooled_block_counts"]["unscored"] == 1
    assert paired["equal_task_weight_block_fractions"]["unscored"] == {"numerator": 1, "denominator": 2}
    assert paired["equal_task_weight_block_fractions"]["candidate_only_passed"] == {"numerator": 1, "denominator": 2}
    assert paired["task_direction_counts"]["unscored"] == 1
    assert paired["task_direction_counts"]["candidate_ahead"] == 1
    assert result["comparisons"]["candidate"]["equal_task_weight_mean_difference"] is None


def test_planned_order_breakdown_preserves_task_and_unscored_counts():
    first = report("a", ["task_failed", "task_passed", "timed_out"], ["task_passed", "task_failed", "task_passed"])
    second = report("b", ["task_passed"], ["task_passed"])
    configs = [
        {
            "conditions": DEFINITIONS,
            "planned_order": [
                {"repetition": 1, "conditions": ["candidate", "default"]},
                {"repetition": 2, "conditions": ["default", "candidate"]},
                {"repetition": 3, "conditions": ["candidate", "default"]},
            ],
        },
        {"conditions": DEFINITIONS, "planned_order": [{"repetition": 1, "conditions": ["default", "candidate"]}]},
    ]
    result = summary_core.summarize_planned_order([first, second], configs, "candidate")
    assert result["planned_tasks"] == 2
    assert result["pooled_outcomes_by_planned_order"] == {
        "baseline_first": {
            "both_passed": 1,
            "candidate_only_passed": 0,
            "baseline_only_passed": 1,
            "neither_passed": 0,
            "unscored": 0,
        },
        "candidate_first": {
            "both_passed": 0,
            "candidate_only_passed": 1,
            "baseline_only_passed": 0,
            "neither_passed": 0,
            "unscored": 1,
        },
    }
    assert result["tasks"][0]["outcomes_by_planned_order"]["candidate_first"]["unscored"] == 1
    assert result["tasks"][1]["outcomes_by_planned_order"]["candidate_first"] == dict.fromkeys(summary_core.OUTCOMES, 0)


def _order_summary(*cases):
    reports = []
    configs = []
    for index, (baseline, candidate, orders) in enumerate(cases):
        reports.append(report(str(index), baseline, candidate))
        configs.append(
            {
                "conditions": DEFINITIONS,
                "planned_order": [
                    {"repetition": i, "conditions": ["default", "candidate"] if first else ["candidate", "default"]}
                    for i, first in enumerate(orders, 1)
                ],
            }
        )
    return summary_core.summarize_planned_order(reports, configs, "candidate")["equal_task_and_order_weight"]


def test_balancing_order_removes_an_apparent_gain_from_unequal_repetitions():
    passed, failed = "task_passed", "task_failed"
    # Whoever goes second always wins. The candidate runs second three times out of four.
    unequal = ([failed] * 3 + [passed], [passed] * 3 + [failed], [True] * 3 + [False])
    balanced = _order_summary(unequal)
    assert balanced["mean_difference"] == balanced["lower"] == balanced["upper"] == summary_core.fraction(Fraction(0))
    # Each task has equal weight regardless of how many repetitions it contributed.
    result = _order_summary(unequal, ([failed, failed], [passed, passed], [True, False]))
    assert result["mean_difference"] == summary_core.fraction(Fraction(1, 2))
    assert result["tasks_missing_an_order"] == 0


def test_absent_order_remains_unknown_even_with_an_observed_win():
    result = _order_summary((["task_failed"], ["task_passed"], [True]))
    assert result["tasks_missing_an_order"] == 1
    assert result["mean_difference"] is None
    assert result["lower"] == summary_core.fraction(Fraction(0))
    assert result["upper"] == summary_core.fraction(Fraction(1))


def test_opposite_orders_on_different_tasks_do_not_fill_missing_cells():
    result = _order_summary(
        (["task_failed"], ["task_passed"], [True]),
        (["task_passed"], ["task_failed"], [False]),
    )
    assert result["tasks_missing_an_order"] == 2
    assert result["mean_difference"] is None
    assert result["lower"] == summary_core.fraction(Fraction(-1, 2))
    assert result["upper"] == summary_core.fraction(Fraction(1, 2))


@pytest.mark.parametrize(("field", "value"), [("repetition", True), ("repetition", 0), ("candidate_status", "unknown")])
def test_invalid_order_evidence_cannot_be_treated_as_missing(field, value):
    task = report("a", ["task_passed"], ["task_failed"])
    task["block_comparison"]["comparisons"]["candidate"]["blocks"][0][field] = value
    config = {"conditions": DEFINITIONS, "planned_order": [{"repetition": 1, "conditions": ["default", "candidate"]}]}
    with pytest.raises(ValueError, match="order"):
        summary_core.summarize_planned_order([task], [config], "candidate")


def test_order_bounds_match_all_completions_of_unscored_attempts():
    statuses = ("task_failed", "task_passed", "timed_out")
    for row in itertools.product(statuses, repeat=6):
        bounds = _order_summary((row[:3], row[3:], [False, True, True]))
        possible = []
        choices = [(0, 1) if s == "timed_out" else (int(s == "task_passed"),) for s in row]
        for a, b, c, x, y, z in itertools.product(*choices):
            possible.append(Fraction(x - a, 2) + Fraction(y + z - b - c, 4))
        assert bounds["lower"] == summary_core.fraction(min(possible))
        assert bounds["upper"] == summary_core.fraction(max(possible))
        expected = possible[0] if len(possible) == 1 else None
        assert bounds["mean_difference"] == summary_core.fraction(expected)


def test_planned_order_is_relative_to_each_candidate_in_multi_condition_block():
    item = report("a", ["task_failed"], ["task_passed"])
    item["attempts"].append({"repetition": 1, "condition": "other", "status": "task_passed", "usage": None})
    definitions = {**DEFINITIONS, "other": {"skills": ["other-bundle"]}}
    item["block_comparison"] = compare_blocks(item["attempts"], set(definitions))
    config = {
        "conditions": definitions,
        "planned_order": [{"repetition": 1, "conditions": ["other", "default", "candidate"]}],
    }
    for name, group in (("candidate", "baseline_first"), ("other", "candidate_first")):
        counts = summary_core.summarize_planned_order([item], [config], name)["pooled_outcomes_by_planned_order"]
        assert counts[group]["candidate_only_passed"] == 1
        assert sum(counts[group].values()) == 1


@pytest.mark.parametrize(
    "schedule",
    [
        [{"repetition": 2, "conditions": ["default", "candidate"]}],
        [{"repetition": 1, "conditions": ["default", "default"]}],
        [{"repetition": True, "conditions": ["default", "candidate"]}],
        [],
    ],
)
def test_planned_order_breakdown_rejects_mismatched_schedule(schedule):
    item = report("a", ["task_passed"], ["task_failed"])
    with pytest.raises(ValueError, match="Planned order"):
        summary_core.summarize_planned_order(
            [item], [{"conditions": DEFINITIONS, "planned_order": schedule}], "candidate"
        )


@pytest.mark.parametrize("baseline,candidate", itertools.product(sorted(summary_core.STATUSES), repeat=2))
def test_paired_outcome_fractions_partition_all_status_pairs(baseline, candidate):
    result = summary_core.aggregate([report("a", [baseline], [candidate])], [DEFINITIONS])
    paired = result["paired_outcomes"]["candidate"]
    expected = {
        ("task_passed", "task_passed"): "both_passed",
        ("task_passed", "task_failed"): "baseline_only_passed",
        ("task_failed", "task_passed"): "candidate_only_passed",
        ("task_failed", "task_failed"): "neither_passed",
    }.get((baseline, candidate), "unscored")
    assert paired["pooled_block_counts"] == {outcome: int(outcome == expected) for outcome in summary_core.OUTCOMES}
    assert paired["equal_task_weight_block_fractions"] == {
        outcome: {"numerator": int(outcome == expected), "denominator": 1} for outcome in summary_core.OUTCOMES
    }


def test_token_differences_use_equal_task_weight_and_paired_blocks():
    first = report("a", ["task_passed", "task_passed"], ["task_passed", "task_passed"])
    second = report("b", ["task_passed"], ["task_passed"])
    for item, inputs in ((first, (100, 100, 110, 130)), (second, (100, 90))):
        for attempt, count in zip(item["attempts"], inputs, strict=True):
            attempt["usage"] = {"input_tokens": count, "output_tokens": count // 10}
        item["block_comparison"] = compare_blocks(item["attempts"], set(DEFINITIONS))
    result = summary_core.aggregate([first, second], [DEFINITIONS, DEFINITIONS])
    comparison = result["token_comparisons"]["candidate"]
    assert comparison["planned_tasks"] == 2
    assert comparison["fully_comparable_tasks"] == 2
    assert comparison["planned_blocks"] == 3
    assert comparison["comparable_blocks"] == 3
    assert comparison["equal_task_weight_mean_delta"]["input_tokens"] == {"numerator": 5, "denominator": 1}
    assert comparison["equal_task_weight_mean_delta"]["output_tokens"] == {"numerator": 1, "denominator": 2}
    assert comparison["tasks"][0]["mean_delta"]["input_tokens"] == {"numerator": 20, "denominator": 1}


def test_all_attempt_usage_includes_failures_and_uses_equal_task_weight():
    first = report("a", ["task_passed"], ["task_failed"])
    second = report("b", ["task_passed", "timed_out"], ["task_passed", "harness_error"])
    for item, inputs in ((first, (10, 20)), (second, (20, 40, 30, 50))):
        for attempt, count in zip(item["attempts"], inputs, strict=True):
            attempt["usage"] = {"input_tokens": count, "output_tokens": count // 5}
        item["block_comparison"] = compare_blocks(item["attempts"], set(DEFINITIONS))
    result = summary_core.aggregate([first, second], [DEFINITIONS, DEFINITIONS])
    usage = result["all_attempt_usage"]
    candidate = usage["conditions"]["candidate"]
    assert candidate["observed_token_totals"] == {"input_tokens": 100, "output_tokens": 20}
    assert candidate["by_status"]["harness_error"] == {
        "attempts": 1,
        "usage_observed_attempts": 1,
        "observed_token_totals": {"input_tokens": 50, "output_tokens": 10},
    }
    assert usage["condition_minus_default"]["candidate"] == {
        "input_tokens": {"numerator": 10, "denominator": 1},
        "output_tokens": {"numerator": 2, "denominator": 1},
    }
    assert result["token_comparisons"]["candidate"]["equal_task_weight_mean_delta"] is None
    assert result["quality_superiority_established"] is False


def test_all_attempt_usage_keeps_missing_values_and_observed_zero_distinct():
    item = report("a", ["task_passed", "timed_out"], ["task_failed", "harness_error"])
    for attempt, usage in zip(
        item["attempts"],
        ({"input_tokens": 0, "output_tokens": 0}, None, {"input_tokens": 7, "output_tokens": 3}, None),
        strict=True,
    ):
        attempt["usage"] = usage
    item["block_comparison"] = compare_blocks(item["attempts"], set(DEFINITIONS))
    summary = summary_core.aggregate([item], [DEFINITIONS])["all_attempt_usage"]
    assert summary["conditions"]["default"]["observed_token_totals"] == {"input_tokens": 0, "output_tokens": 0}
    assert summary["conditions"]["default"]["usage_unavailable_attempts"] == 1
    assert summary["conditions"]["candidate"]["observed_token_totals"] == {"input_tokens": 7, "output_tokens": 3}
    assert summary["conditions"]["candidate"]["equal_task_weight_mean_tokens_per_attempt"] is None
    assert summary["conditions"]["candidate"]["by_status"]["harness_error"]["observed_token_totals"] is None
    assert summary["condition_minus_default"]["candidate"] is None


def test_all_attempt_usage_availability_matches_exhaustive_observation_patterns():
    """Check every missing/present pattern against separately calculated subtotals."""
    for present in itertools.product((False, True), repeat=4):
        reports = [
            report("a", ["task_passed"], ["task_failed"]),
            report("b", ["timed_out"], ["harness_error"]),
        ]
        counts = (0, 4, 5, 0)
        for index, attempt in enumerate(item for task in reports for item in task["attempts"]):
            attempt["usage"] = {"input_tokens": counts[index], "output_tokens": 0} if present[index] else None
        for item in reports:
            item["block_comparison"] = compare_blocks(item["attempts"], set(DEFINITIONS))
        usage = summary_core.aggregate(reports, [DEFINITIONS, DEFINITIONS])["all_attempt_usage"]
        for condition, indices in (("default", (0, 2)), ("candidate", (1, 3))):
            values = [counts[i] for i in indices if present[i]]
            result = usage["conditions"][condition]
            assert result["usage_observed_attempts"] == len(values)
            assert result["observed_token_totals"] == (
                {"input_tokens": sum(values), "output_tokens": 0} if values else None
            )
            assert (result["equal_task_weight_mean_tokens_per_attempt"] is not None) == (len(values) == 2)
        assert (usage["condition_minus_default"]["candidate"] is not None) == all(present)


@pytest.mark.parametrize(
    "invalid",
    [{"input_tokens": True, "output_tokens": 0}, {"input_tokens": 1, "output_tokens": 0, "cached_input_tokens": 2}],
)
def test_all_attempt_usage_rejects_invalid_counts_even_for_unscored_attempts(invalid):
    item = report("a", ["task_passed"], ["harness_error"])
    item["attempts"][1]["usage"] = invalid
    item["block_comparison"] = compare_blocks(item["attempts"], set(DEFINITIONS))
    with pytest.raises(ValueError, match="usage|token"):
        summary_core.aggregate([item], [DEFINITIONS])


@pytest.mark.parametrize(
    "status,usage", [("task_passed", None), ("task_failed", {"input_tokens": 50, "output_tokens": 5})]
)
def test_missing_or_nonpassing_paired_usage_prevents_aggregate(status, usage):
    first = report("a", ["task_passed"], ["task_passed"])
    second = report("b", ["task_passed"], [status])
    for item in (first, second):
        for attempt in item["attempts"]:
            attempt["usage"] = {"input_tokens": 100, "output_tokens": 10}
    second["attempts"][1]["usage"] = usage
    for item in (first, second):
        item["block_comparison"] = compare_blocks(item["attempts"], set(DEFINITIONS))
    result = summary_core.aggregate([first, second], [DEFINITIONS, DEFINITIONS])
    comparison = result["token_comparisons"]["candidate"]
    assert comparison["planned_blocks"] == 2
    assert comparison["comparable_blocks"] == 1
    assert comparison["fully_comparable_tasks"] == 1
    assert comparison["equal_task_weight_mean_delta"] is None
    assert comparison["tasks"][1]["mean_delta"] is None


def test_inconsistent_paired_block_data_is_rejected():
    item = report("a", ["task_passed"], ["task_passed"])
    for attempt in item["attempts"]:
        attempt["usage"] = {"input_tokens": 100, "output_tokens": 10}
    item["block_comparison"] = compare_blocks(item["attempts"], set(DEFINITIONS))
    item["block_comparison"]["comparisons"]["candidate"]["blocks"][0]["token_delta"]["input_tokens"] = 99
    with pytest.raises(ValueError, match="disagree with the attempts"):
        summary_core.aggregate([item], [DEFINITIONS])


def test_boolean_in_recorded_block_count_is_not_equal_to_integer_one():
    item = report("a", ["task_passed"], ["task_passed"])
    item["block_comparison"]["comparisons"]["candidate"]["planned_blocks"] = True
    with pytest.raises(ValueError, match="disagree with the attempts"):
        summary_core.aggregate([item], [DEFINITIONS])


def test_paired_token_task_means_remain_exact_fractions():
    first = report("a", ["task_passed", "task_passed"], ["task_passed", "task_passed"])
    second = report("b", ["task_passed"], ["task_passed"])
    for item, inputs in ((first, (100, 100, 101, 102)), (second, (100, 100))):
        for attempt, count in zip(item["attempts"], inputs, strict=True):
            attempt["usage"] = {"input_tokens": count, "output_tokens": 0}
        item["block_comparison"] = compare_blocks(item["attempts"], set(DEFINITIONS))
    result = summary_core.aggregate([first, second], [DEFINITIONS, DEFINITIONS])
    assert result["token_comparisons"]["candidate"]["equal_task_weight_mean_delta"]["input_tokens"] == {
        "numerator": 3,
        "denominator": 4,
    }


def test_empty_token_task_set_is_rejected():
    with pytest.raises(ValueError, match="nonempty"):
        summary_core.summarize_paired_tokens([], "candidate")


@pytest.mark.parametrize("status", ["harness_error", "invalid_scope", "timed_out"])
def test_unscored_attempts_are_not_failures_or_dropped(status):
    reports = [report("a", ["task_passed"], ["task_passed"]), report("b", ["task_passed"], [status])]
    result = summary_core.aggregate(reports, [DEFINITIONS, DEFINITIONS])
    assert result["comparisons"]["candidate"]["unscored_tasks"] == 1
    assert result["comparisons"]["candidate"]["equal_task_weight_mean_difference"] is None
    assert result["tasks"][1]["attempt_status_counts"]["candidate"][status] == 1
    assert result["tasks"][1]["pass_rates"]["candidate"] is None


@pytest.mark.parametrize("missing_status", ["harness_error", "invalid_scope", "timed_out"])
def test_missing_outcome_bounds_match_exhaustive_binary_completions(missing_status):
    """Enumerate hypothetical completions independently of the bound calculation."""
    original = [
        (["task_passed", missing_status], ["task_failed", missing_status]),
        ([missing_status], ["task_passed"]),
    ]
    reports = [report(str(index), baseline, candidate) for index, (baseline, candidate) in enumerate(original)]
    result = summary_core.aggregate(reports, [DEFINITIONS] * len(reports))
    assert result["comparisons"]["candidate"]["equal_task_weight_mean_difference"] is None
    bounds = result["missing_outcome_sensitivity"]["candidate"]
    positions = [
        (task, condition, index)
        for task, groups in enumerate(original)
        for condition, statuses in enumerate(groups)
        for index, status in enumerate(statuses)
        if status == missing_status
    ]
    means = []
    for assignment in itertools.product(("task_passed", "task_failed"), repeat=len(positions)):
        completed = [[list(group) for group in groups] for groups in original]
        for (task, condition, index), status in zip(positions, assignment, strict=True):
            completed[task][condition][index] = status
        differences = [
            Fraction(candidate.count("task_passed"), len(candidate))
            - Fraction(baseline.count("task_passed"), len(baseline))
            for baseline, candidate in completed
        ]
        means.append(sum(differences, Fraction()) / len(differences))
    assert Fraction(**bounds["equal_task_weight_lower"]) == min(means)
    assert Fraction(**bounds["equal_task_weight_upper"]) == max(means)
    assert bounds["tasks_with_unscored_attempts"] == 2
    assert result["quality_superiority_established"] is False


def test_complete_and_fully_unscored_sensitivity_extremes():
    complete = report("a", ["task_failed", "task_passed"], ["task_passed", "task_passed"])
    result = summary_core.aggregate([complete], [DEFINITIONS])
    bounds = result["missing_outcome_sensitivity"]["candidate"]
    assert bounds["equal_task_weight_lower"] == bounds["equal_task_weight_upper"] == {"numerator": 1, "denominator": 2}
    assert bounds["tasks_with_unscored_attempts"] == 0
    unscored = report("b", ["harness_error"], ["timed_out"])
    bounds = summary_core.aggregate([unscored], [DEFINITIONS])["missing_outcome_sensitivity"]["candidate"]
    assert bounds["equal_task_weight_lower"] == {"numerator": -1, "denominator": 1}
    assert bounds["equal_task_weight_upper"] == {"numerator": 1, "denominator": 1}


def test_all_two_block_status_patterns_match_enumerated_bounds():
    statuses = ("task_passed", "task_failed", "harness_error")
    for pattern in itertools.product(statuses, repeat=4):
        baseline, candidate = pattern[:2], pattern[2:]
        result = summary_core.aggregate([report("a", baseline, candidate)], [DEFINITIONS])
        bounds = result["missing_outcome_sensitivity"]["candidate"]
        positions = [index for index, value in enumerate(pattern) if value == "harness_error"]
        possible = []
        for assignment in itertools.product(("task_passed", "task_failed"), repeat=len(positions)):
            completed = list(pattern)
            for index, value in zip(positions, assignment, strict=True):
                completed[index] = value
            possible.append(Fraction(completed[2:].count("task_passed") - completed[:2].count("task_passed"), 2))
        assert Fraction(**bounds["equal_task_weight_lower"]) == min(possible)
        assert Fraction(**bounds["equal_task_weight_upper"]) == max(possible)


def test_missing_outcome_bounds_keep_condition_identity():
    definitions = {**DEFINITIONS, "other": {"skills": ["other-bundle"]}}
    item = report("a", ["task_passed"], ["harness_error"])
    item["attempts"].append({"repetition": 1, "condition": "other", "status": "task_passed", "usage": None})
    item["conditions"]["other"] = {"planned_attempts": 1}
    item["block_comparison"] = compare_blocks(item["attempts"], set(definitions))
    bounds = summary_core.aggregate([item], [definitions])["missing_outcome_sensitivity"]
    assert bounds["candidate"]["equal_task_weight_lower"] == {"numerator": -1, "denominator": 1}
    assert bounds["candidate"]["equal_task_weight_upper"] == {"numerator": 0, "denominator": 1}
    assert (
        bounds["other"]["equal_task_weight_lower"]
        == bounds["other"]["equal_task_weight_upper"]
        == {
            "numerator": 0,
            "denominator": 1,
        }
    )


def test_duplicate_ids_and_condition_changes_are_rejected():
    a = report("a", ["task_passed"], ["task_passed"])
    with pytest.raises(ValueError, match="unique"):
        summary_core.aggregate([a, copy.deepcopy(a)], [DEFINITIONS, DEFINITIONS])
    b = report("b", ["task_passed"], ["task_passed"])
    changed = {"default": {"skills": []}, "candidate": {"skills": ["different-bundle"]}}
    with pytest.raises(ValueError, match="definitions differ"):
        summary_core.aggregate([a, b], [DEFINITIONS, changed])


@pytest.mark.parametrize(
    "field,value", [("model_requested", "other"), ("reasoning_effort_requested", "low"), ("partition", "holdout")]
)
def test_mixed_experiment_conditions_are_rejected(field, value):
    a = report("a", ["task_passed"], ["task_passed"])
    b = report("b", ["task_passed"], ["task_passed"])
    b[field] = value
    with pytest.raises(ValueError, match="differ"):
        summary_core.aggregate([a, b], [DEFINITIONS, DEFINITIONS])


def test_planned_denominator_mismatch_is_rejected():
    a = report("a", ["task_passed"], ["task_passed"])
    a["conditions"]["candidate"]["planned_attempts"] = 2
    with pytest.raises(ValueError, match="denominator"):
        summary_core.aggregate([a], [DEFINITIONS])


def test_missing_planned_task_fails_without_creating_report(tmp_path, capsys):
    plan = tmp_path / "plan.json"
    plan.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "tasks": [{"id": "x", "protocol": "missing.json", "protocol_sha256": "x", "trials": "trials"}],
            }
        ),
        encoding="utf-8",
    )
    assert target.main(["--plan", str(plan)]) == 1
    assert json.loads(capsys.readouterr().out)["ok"] is False


def test_plan_rejects_duplicate_json_keys(tmp_path):
    plan = tmp_path / "plan.json"
    plan.write_text('{"schema_version": 1, "tasks": [], "tasks": []}', encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        target.run_plan(plan)


def test_model_snapshot_availability_is_preserved():
    item = report("a", ["task_passed", "task_passed"], ["task_passed", "task_passed"])
    item["attempts"][0]["provider_model_snapshot"] = "snapshot-a"
    item["attempts"][2]["provider_model_snapshot"] = "snapshot-b"
    result = summary_core.aggregate([item], [DEFINITIONS])
    snapshots = result["tasks"][0]["provider_model_snapshots"]
    assert snapshots["default"] == {"unavailable_attempts": 1, "reported_counts": {"snapshot-a": 1}}
    assert snapshots["candidate"] == {"unavailable_attempts": 1, "reported_counts": {"snapshot-b": 1}}


def test_snapshot_evidence_identifies_mismatch_and_missing_pairs():
    item = report("a", ["task_passed", "task_passed"], ["task_passed", "task_passed"])
    item["attempts"][0]["provider_model_snapshot"] = "snapshot-a"
    item["attempts"][2]["provider_model_snapshot"] = "snapshot-b"
    result = summary_core.aggregate([item], [DEFINITIONS])
    assert result["model_snapshot_evidence"]["candidate"] == {
        "planned_pairs": 2,
        "same_reported_identifier_pairs": 0,
        "different_reported_identifier_pairs": 1,
        "incomplete_pairs": 1,
        "reported_identifiers": ["snapshot-a", "snapshot-b"],
        "status": "inconsistent_reported_identifiers",
    }
    assert result["comparisons"]["candidate"]["equal_task_weight_mean_difference"] == {
        "numerator": 0,
        "denominator": 1,
    }


@pytest.mark.parametrize(
    "snapshots, status",
    [
        ([(None, None), (None, None)], "incomplete"),
        ([("a", None), ("a", "a")], "incomplete"),
        ([("a", "a"), ("a", "a")], "single_reported_identifier"),
        ([("a", "a"), ("b", "b")], "inconsistent_reported_identifiers"),
    ],
)
def test_snapshot_evidence_classifies_across_tasks(snapshots, status):
    reports = [report("a", ["task_passed"], ["task_passed"]), report("b", ["task_passed"], ["task_passed"])]
    for item, (baseline, candidate) in zip(reports, snapshots, strict=True):
        item["attempts"][0]["provider_model_snapshot"] = baseline
        item["attempts"][1]["provider_model_snapshot"] = candidate
    evidence = summary_core.aggregate(reports, [DEFINITIONS, DEFINITIONS])["model_snapshot_evidence"]["candidate"]
    assert evidence["status"] == status
    assert evidence["planned_pairs"] == 2


def test_snapshot_evidence_is_specific_to_each_candidate():
    item = report("a", ["task_passed"], ["task_passed"])
    item["attempts"][0]["provider_model_snapshot"] = "a"
    item["attempts"][1]["provider_model_snapshot"] = "a"
    item["attempts"].append(
        {"repetition": 1, "condition": "other", "status": "task_passed", "usage": None, "provider_model_snapshot": "b"}
    )
    item["conditions"]["other"] = {"planned_attempts": 1}
    definitions = {**DEFINITIONS, "other": {"skills": ["other"]}}
    item["block_comparison"] = compare_blocks(item["attempts"], set(definitions))
    evidence = summary_core.aggregate([item], [definitions])["model_snapshot_evidence"]
    assert evidence["candidate"]["status"] == "single_reported_identifier"
    assert evidence["other"]["status"] == "inconsistent_reported_identifiers"
    assert evidence["other"]["different_reported_identifier_pairs"] == 1


def test_prompt_runtime_comparison_uses_each_task_and_keeps_missing_unknown():
    first = report("a", ["task_passed"], ["task_passed"])
    second = report("b", ["task_passed"], ["task_failed"])
    third = report("c", ["task_passed"], ["harness_error"])
    first["prompt_runtime_evidence"] = single.prompt_runtime_evidence(
        {(1, "default"): ("recorded", b"/private"), (1, "candidate"): ("recorded", b"/private")},
        set(DEFINITIONS),
    )
    second["prompt_runtime_evidence"] = single.prompt_runtime_evidence(
        {(1, "default"): ("recorded", b"/one"), (1, "candidate"): ("recorded", b"/two")},
        set(DEFINITIONS),
    )
    result = summary_core.aggregate([first, second, third], [DEFINITIONS] * 3)
    assert result["prompt_runtime_evidence"]["candidate"] == {
        "planned_tasks": 3,
        "tasks_with_unavailable_pairs": 1,
        "planned_pairs": 3,
        "same_recorded_path": 1,
        "different_recorded_path": 1,
        "unavailable_pairs": 1,
    }
    assert "/private" not in json.dumps(result)
    assert result["quality_superiority_established"] is False


def test_setup_failed_prompt_availability_is_preserved_in_multi_task_reports():
    item = report("a", ["harness_error"], ["task_passed"])
    item["prompt_runtime_evidence"] = single.prompt_runtime_evidence(
        {(1, "default"): ("unavailable", None), (1, "candidate"): ("recorded", b"/path")}, set(DEFINITIONS)
    )
    result = summary_core.aggregate([item], [DEFINITIONS])
    assert result["prompt_runtime_evidence"]["candidate"]["unavailable_pairs"] == 1
    assert result["prompt_runtime_evidence"]["candidate"]["same_recorded_path"] == 0
    item["prompt_runtime_evidence"]["unavailable_attempts"] = True
    with pytest.raises(ValueError, match="runtime attempt counts"):
        summary_core.aggregate([item], [DEFINITIONS])


def test_inconsistent_prompt_runtime_counts_are_rejected():
    item = report("a", ["task_passed"], ["task_passed"])
    item["prompt_runtime_evidence"] = single.prompt_runtime_evidence(
        {(1, "default"): ("recorded", b"/path"), (1, "candidate"): ("recorded", b"/path")}, set(DEFINITIONS)
    )
    item["prompt_runtime_evidence"]["comparisons"]["candidate"]["same_recorded_path"] = True
    with pytest.raises(ValueError, match="runtime pair counts"):
        summary_core.aggregate([item], [DEFINITIONS])


@pytest.mark.parametrize("invalid", ["", 42, False, ["snapshot"]])
def test_invalid_reported_snapshot_is_rejected(invalid):
    item = report("a", ["task_passed"], ["task_passed"])
    item["attempts"][0]["provider_model_snapshot"] = invalid
    with pytest.raises(ValueError, match="snapshots must be nonempty strings or null"):
        summary_core.aggregate([item], [DEFINITIONS])


def test_unplanned_condition_is_rejected():
    item = report("a", ["task_passed"], ["task_passed"])
    item["attempts"].append({"condition": "unexpected", "status": "task_passed"})
    with pytest.raises(ValueError, match="unplanned"):
        summary_core.aggregate([item], [DEFINITIONS])


def test_plan_rejects_modified_protocol_before_loading_reports(tmp_path, monkeypatch):
    protocol = tmp_path / "protocol.json"
    protocol.write_text("{}", encoding="utf-8")
    plan = tmp_path / "plan.json"
    plan.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "tasks": [{"id": "x", "protocol": "protocol.json", "protocol_sha256": "0" * 64, "trials": "trials"}],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(target, "summarize", lambda *args: pytest.fail("unmatched source must not be summarized"))
    with pytest.raises(ValueError, match="Protocol hash differs"):
        target.run_plan(plan)


def test_plan_changed_during_verification_is_rejected(tmp_path, monkeypatch):
    import hashlib

    protocol = tmp_path / "protocol.json"
    protocol.write_text(json.dumps({"conditions": DEFINITIONS}), encoding="utf-8")
    digest = hashlib.sha256(protocol.read_bytes()).hexdigest()
    plan = tmp_path / "plan.json"
    plan.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "tasks": [{"id": "a", "protocol": "protocol.json", "protocol_sha256": digest, "trials": "trials"}],
            }
        ),
        encoding="utf-8",
    )

    def changed(*args):
        plan.write_text(plan.read_text(encoding="utf-8") + " ", encoding="utf-8")
        result = report("a", ["task_passed"], ["task_passed"])
        result["protocol_sha256"] = digest
        return result

    monkeypatch.setattr(target, "summarize", changed)
    with pytest.raises(ValueError, match="changed during verification"):
        target.run_plan(plan)


def test_plan_rejects_unverifiable_task_declaration(tmp_path, monkeypatch):
    import hashlib

    protocol = tmp_path / "protocol.json"
    protocol.write_text(json.dumps({"conditions": DEFINITIONS}), encoding="utf-8")
    digest = hashlib.sha256(protocol.read_bytes()).hexdigest()
    plan = tmp_path / "plan.json"
    plan.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "tasks": [{"id": "a", "protocol": "protocol.json", "protocol_sha256": digest, "trials": "trials"}],
            }
        ),
        encoding="utf-8",
    )
    verified = report("a", ["task_passed"], ["task_passed"])
    verified["protocol_sha256"] = digest
    monkeypatch.setattr(target, "summarize", lambda *args: verified)
    with pytest.raises(ValueError, match="requires a nonempty brief"):
        target.run_plan(plan)


def test_boolean_schema_version_is_not_an_integer_version(tmp_path):
    plan = tmp_path / "plan.json"
    plan.write_text('{"schema_version":true,"tasks":[]}', encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid multi-task plan"):
        target.run_plan(plan)


def test_negative_and_positive_task_differences_are_weighted_exactly():
    first = report("a", ["task_failed"], ["task_passed"])
    second = report("b", ["task_passed", "task_passed"], ["task_passed", "task_failed"])
    result = summary_core.aggregate([first, second], [DEFINITIONS, DEFINITIONS])
    assert result["comparisons"]["candidate"]["equal_task_weight_mean_difference"] == {"numerator": 1, "denominator": 4}
    assert result["tasks"][0]["limitations"] == ["fixture limitation"]
    assert result["tasks"][0]["attempts"] == first["attempts"]
    assert result["condition_definitions"] == DEFINITIONS


def test_boolean_and_integer_condition_parameters_are_not_equivalent():
    first = report("a", ["task_passed"], ["task_passed"])
    second = report("b", ["task_passed"], ["task_passed"])
    yes = {"default": {}, "candidate": {"flag": True}}
    one = {"default": {}, "candidate": {"flag": 1}}
    with pytest.raises(ValueError, match="definitions differ"):
        summary_core.aggregate([first, second], [yes, one])


def test_minimum_omissions_matches_all_nonempty_remainders():
    for size in range(1, 7):
        for values in itertools.combinations_with_replacement(map(Fraction, ("-1", "-1/4", "0", "1/3", "1")), size):
            expected = min(
                (
                    size - kept
                    for kept in range(1, size + 1)
                    for subset in itertools.combinations(values, kept)
                    if sum(subset) <= 0
                ),
                default=None,
            )
            assert target._minimum_omissions(list(values)) == expected


def test_omissions_keep_equal_task_weight_and_bound_unscored_outcomes():
    passed, failed = "task_passed", "task_failed"
    reports = [report(key, [failed] * n, [passed] * n) for n, key in enumerate("abcd", 1)]
    reports.append(report("e", [passed], ["harness_error"]))
    result = summary_core.aggregate(reports, [DEFINITIONS] * len(reports))
    spaces = {"x": ["a", "b", "c"], "y": ["d"], "z": ["e"]}
    pair = target._paired_influence(result, spaces, 2500)["default"]["candidate"]
    assert pair["minimum_omissions"] == {
        "margin_bps": 2500,
        "lower": {"tasks": 3, "workspaces": 1},
        "upper": {"tasks": 4, "workspaces": 2},
    }
    one = target._paired_influence(result, {"all": list("abcde")}, 6000)["default"]["candidate"]
    assert one["minimum_omissions"]["lower"] == {"tasks": 0, "workspaces": 0}
    assert one["minimum_omissions"]["upper"] == {"tasks": 3, "workspaces": None}


def test_omission_margin_cli_preserves_all_existing_fields(capsys):
    plan = (
        Path(__file__).resolve().parents[1]
        / "benchmarks/agent-effectiveness/development/multi-task-historical-example.json"
    )
    args = ["--plan", str(plan), "--cache-breakdown", "--attempt-subset-size", "2"]
    assert target.main(args) == 0
    old = json.loads(capsys.readouterr().out)
    assert target.main([*args, "--omission-margin-bps", "0"]) == 0
    current = json.loads(capsys.readouterr().out)
    for comparisons in current["paired_influence"].values():
        for pair in comparisons.values():
            assert pair.pop("minimum_omissions") == {
                "margin_bps": 0,
                "lower": {"tasks": 0, "workspaces": 0},
                "upper": {"tasks": 0, "workspaces": 0},
            }
    assert current == old
    for invalid in ("-1", "10001"):
        assert target.main(["--plan", str(plan), "--omission-margin-bps", invalid]) == 1
        assert "basis points" in json.loads(capsys.readouterr().out)["error"]
    with pytest.raises(ValueError, match="basis points"):
        target.run_plan(plan, omission_margin_bps=True)


def test_influence_exposes_a_workspace_that_reverses_the_task_average():
    passed, failed = "task_passed", "task_failed"
    reports = [
        report("a", [failed] * 5, [passed] * 5),
        report("b", [failed], [passed]),
        report("c", [failed], [passed]),
        report("d", [passed], [failed]),
        report("e", [passed], [failed]),
    ]
    spaces = {"x": ["a", "b", "c"], "y": ["d"], "z": ["e"]}
    result = summary_core.aggregate(reports, [DEFINITIONS] * len(reports))
    diagnostic = target._paired_influence(result, spaces)["default"]["candidate"]
    assert result["comparisons"]["candidate"]["equal_task_weight_mean_difference"] == summary_core.fraction(
        Fraction(1, 5)
    )
    assert diagnostic["equal_workspace_weight"]["mean_difference"] == summary_core.fraction(Fraction(-1, 3))
    assert diagnostic["omitting_workspace"]["x"]["mean_difference"] == summary_core.fraction(Fraction(-1))
    for task, estimate in diagnostic["omitting_task"].items():
        expected = summary_core.fraction(Fraction(0) if task in spaces["x"] else Fraction(1, 2))
        assert estimate["mean_difference"] == estimate["lower"] == estimate["upper"] == expected
    reversed_plan = summary_core.aggregate(reports[::-1], [DEFINITIONS] * len(reports))
    assert diagnostic == target._paired_influence(reversed_plan, dict(reversed(spaces.items())))["default"]["candidate"]


def test_influence_preserves_missing_outcomes_only_in_the_remaining_pair():
    passed, failed, missing = "task_passed", "task_failed", "harness_error"
    first, definitions = three_condition_report("a", [missing], [passed], [failed])
    second, _ = three_condition_report("b", [missing, missing], [missing, failed], [passed, missing])
    third, _ = three_condition_report("c", [missing], [failed], [passed])
    result = summary_core.aggregate([first, second, third], [definitions] * 3)
    pairs = target._paired_influence(result, {"x": ["a", "b"], "y": ["c"]})
    for baseline, candidate, sign in (("karpathy", "candidate", 1), ("candidate", "karpathy", -1)):
        diagnostic = pairs[baseline][candidate]
        completions = [Fraction(win - 1 - loss, 2) for win, loss in itertools.product((0, 1), repeat=2)]
        workspace_means = [sign * ((1 + diff) / 2 - 1) / 2 for diff in completions]
        assert diagnostic["equal_workspace_weight"] == {
            "mean_difference": None,
            "lower": summary_core.fraction(min(workspace_means)),
            "upper": summary_core.fraction(max(workspace_means)),
        }
        assert diagnostic["omitting_task"]["b"]["mean_difference"] == summary_core.fraction(Fraction(0))
        assert diagnostic["omitting_workspace"]["x"]["mean_difference"] == summary_core.fraction(Fraction(-sign))
        assert diagnostic["omitting_workspace"]["y"]["mean_difference"] is None
    assert pairs["default"]["candidate"]["omitting_task"]["b"]["mean_difference"] is None


def test_subset_bounds_match_every_small_completion_and_subset():
    statuses = ("task_passed", "task_failed", "timed_out")
    for n in range(1, 7):
        for attempts in itertools.combinations_with_replacement(statuses, n):
            counts = {s: attempts.count(s) for s in statuses}
            for k in range(1, n + 1):
                samples = []
                for missing in itertools.product((False, True), repeat=counts["timed_out"]):
                    completed = (True,) * counts["task_passed"] + (False,) * counts["task_failed"] + missing
                    subsets = list(itertools.combinations(completed, k))
                    samples.append(tuple(Fraction(sum(map(rule, subsets)), len(subsets)) for rule in (any, all)))
                bounds = target._subset_bounds(counts, k)
                for column, metric in enumerate(("any_pass", "all_pass")):
                    values = [sample[column] for sample in samples]
                    assert bounds[metric] == (min(values), max(values))


def test_subset_consistency_and_retry_success_can_rank_conditions_differently():
    passed, failed = "task_passed", "task_failed"
    rows = [
        report("first", [passed, passed, failed], [passed] * 3),
        report("second", [passed, passed, failed], [failed, passed, failed]),
    ]
    verified = summary_core.aggregate(rows, [DEFINITIONS] * 2)
    means = target._attempt_subsets(verified["tasks"], 2)["equal_task_bounds"]
    for bound in ("lower", "upper"):
        assert means["default"]["any_pass"][bound] == summary_core.fraction(Fraction(1))
        assert means["candidate"]["any_pass"][bound] == summary_core.fraction(Fraction(5, 6))
        assert means["default"]["all_pass"][bound] == summary_core.fraction(Fraction(1, 3))
        assert means["candidate"]["all_pass"][bound] == summary_core.fraction(Fraction(1, 2))


def test_subset_summary_weights_tasks_equally_and_keeps_unknowns():
    rows = [
        report("short", ["task_passed"] * 2, ["invalid_scope", "task_failed"]),
        report("long", ["task_failed"] * 8, ["task_passed"] * 8),
    ]
    verified = summary_core.aggregate(rows, [DEFINITIONS] * 2)
    result = target._attempt_subsets(verified["tasks"], 1)
    assert result["insufficient_tasks"] == []
    means = result["equal_task_bounds"]
    half = summary_core.fraction(Fraction(1, 2))
    for metric in ("any_pass", "all_pass"):
        assert means["default"][metric] == {"lower": half, "upper": half}
        assert means["candidate"][metric] == {"lower": half, "upper": summary_core.fraction(Fraction(3, 4))}
    result = target._attempt_subsets(verified["tasks"], 3)
    assert result["insufficient_tasks"] == ["short"]
    assert result["equal_task_bounds"] is None
    assert result["tasks"]["short"] is None
    assert result["tasks"]["long"]["default"]["all_pass"]["upper"] == summary_core.fraction(Fraction(0))


@pytest.mark.parametrize("size", ["0", "-1"])
def test_subset_size_rejected_before_replay(size, capsys):
    assert target.main(["--plan", "absent", "--attempt-subset-size", size]) == 1
    assert "positive" in json.loads(capsys.readouterr().out)["error"]


def test_cache_breakdown_weights_tasks_equally_across_statuses_and_bounds_unreported_cache():
    first = report("a", ["task_passed"], ["harness_error"])
    second = report("b", ["task_failed", "timed_out"], ["task_passed", "invalid_scope"])
    for task, inputs in ((first, [(8, 6), (10, None)]), (second, [(6, 0), (2, None), (6, 2), (0, None)])):
        for row, (total, cached) in zip(task["attempts"], inputs, strict=True):
            row["usage"] = {"input_tokens": total, "output_tokens": 0}
            if cached is not None:
                row["usage"]["cached_input_tokens"] = cached
        task["block_comparison"] = compare_blocks(task["attempts"], set(DEFINITIONS))
    tasks = summary_core.aggregate([first, second], [DEFINITIONS] * 2)["tasks"]
    result = target._cache_breakdown(tasks)
    assert result["coverage"]["default"] == {"reported": 2, "missing_cache": 1, "missing_usage": 0}
    assert result["coverage"]["candidate"] == {"reported": 1, "missing_cache": 2, "missing_usage": 0}
    as_fraction = summary_core.fraction
    means = result["equal_task_mean_per_attempt"]
    assert means["default"]["cached_input_tokens"] == {
        "lower": as_fraction(Fraction(3)),
        "upper": as_fraction(Fraction(7, 2)),
    }
    assert means["candidate"]["uncached_input_tokens"] == {
        "lower": as_fraction(Fraction(1)),
        "upper": as_fraction(Fraction(6)),
    }
    delta = result["differences"]["candidate"]["default"]
    assert delta["uncached_input_tokens"] == {
        "lower": as_fraction(Fraction(-2)),
        "upper": as_fraction(Fraction(7, 2)),
    }
    assert result["tasks"]["b"]["candidate"]["cached_input_tokens"]["lower"] == as_fraction(Fraction(1))


def test_cache_breakdown_missing_usage_preserves_other_comparisons():
    task, definitions = three_condition_report("a", ["task_passed"], ["task_passed"], ["task_passed"])
    for row in task["attempts"]:
        if row["condition"] != "default":
            row["usage"] = {"input_tokens": 2**60 + 1, "output_tokens": 0, "cached_input_tokens": 2**60}
    task["block_comparison"] = compare_blocks(task["attempts"], set(definitions))
    result = target._cache_breakdown(summary_core.aggregate([task], [definitions])["tasks"])
    assert result["coverage"]["default"]["missing_usage"] == 1
    assert result["tasks"]["a"]["default"] is None
    assert result["equal_task_mean_per_attempt"]["default"] is None
    assert result["differences"]["candidate"]["default"] is None
    assert result["differences"]["candidate"]["karpathy"]["uncached_input_tokens"]["lower"] == summary_core.fraction(
        Fraction(0)
    )
    assert result["tasks"]["a"]["candidate"]["uncached_input_tokens"]["upper"] == summary_core.fraction(Fraction(1))


def test_cache_breakdown_cli_is_additive_and_uses_verified_inputs(capsys):
    plan = (
        Path(__file__).resolve().parents[1]
        / "benchmarks/agent-effectiveness/development/multi-task-historical-example.json"
    )
    args = ["--plan", str(plan), "--attempt-subset-size", "2"]
    assert target.main(args) == 0
    previous = json.loads(capsys.readouterr().out)
    assert "cache_breakdown" not in previous
    assert target.main([*args, "--cache-breakdown"]) == 0
    current = json.loads(capsys.readouterr().out)
    breakdown = current.pop("cache_breakdown")
    assert current == previous
    for name in previous["condition_definitions"]:
        rows = [row for row in previous["tasks"][0]["attempts"] if row["condition"] == name]
        uncached = sum(r["usage"]["input_tokens"] - r["usage"]["cached_input_tokens"] for r in rows)
        expected = summary_core.fraction(Fraction(uncached, len(rows)))
        assert breakdown["equal_task_mean_per_attempt"][name]["uncached_input_tokens"] == {
            "lower": expected,
            "upper": expected,
        }


def test_stopping_cost_matches_every_order_and_missing_outcome_through_four_attempts():
    for size in range(1, 5):
        for statuses in itertools.product(("task_passed", "task_failed", "timed_out"), repeat=size):
            attempts = [
                {"status": status, "usage": {"input_tokens": i**2, "output_tokens": size - i}}
                for i, status in enumerate(statuses)
            ]
            for k in range(1, size + 1):
                samples: dict[str, list[Fraction]] = {"attempts": [], "input_tokens": [], "output_tokens": []}
                choices = [(False, True) if s == "timed_out" else (s == "task_passed",) for s in statuses]
                for passes in itertools.product(*choices):
                    totals = dict.fromkeys(samples, 0)
                    orders = list(itertools.permutations(range(size), k))
                    for order in orders:
                        for i in order:
                            totals["attempts"] += 1
                            totals["input_tokens"] += i**2
                            totals["output_tokens"] += size - i
                            if passes[i]:
                                break
                    for metric, total in totals.items():
                        samples[metric].append(Fraction(total, len(orders)))
                assert target._retry_bounds(attempts, k) == {
                    metric: (min(values), max(values)) for metric, values in samples.items()
                }


def test_stopping_cost_handles_partial_usage_and_unequal_task_sizes():
    first = report("a", ["task_passed"] * 2, ["invalid_scope", "task_failed"])
    second = report("b", ["task_failed"] * 8, ["task_passed"] * 8)
    for row in first["attempts"] + second["attempts"]:
        row["usage"] = {"input_tokens": 10, "output_tokens": 0}
    first["attempts"][-1]["usage"] = None
    for task in (first, second):
        task["block_comparison"] = compare_blocks(task["attempts"], set(DEFINITIONS))
    tasks = summary_core.aggregate([first, second], [DEFINITIONS] * 2)["tasks"]
    costs = target._attempt_subsets(tasks, 2)["stop_after_pass"]
    means = costs["equal_task_bounds"]
    assert means["candidate"]["input_tokens"] is None
    assert means["candidate"]["output_tokens"] is None
    assert costs["tasks"]["a"]["candidate"]["input_tokens"] is None
    assert costs["tasks"]["b"]["candidate"]["input_tokens"]["lower"] == summary_core.fraction(Fraction(10))
    assert means["candidate"]["attempts"] == {
        "lower": summary_core.fraction(Fraction(5, 4)),
        "upper": summary_core.fraction(Fraction(3, 2)),
    }
    assert means["default"]["input_tokens"]["upper"] == summary_core.fraction(Fraction(15))
    assert means["default"]["output_tokens"]["upper"] == summary_core.fraction(Fraction(0))
    short = target._attempt_subsets(tasks, 3)["stop_after_pass"]
    assert short["equal_task_bounds"] is None and short["tasks"]["a"] is None


def test_joint_subsets_distinguish_equal_marginals_with_different_overlap():
    yes, no = "task_passed", "task_failed"
    base = [yes, no, no]
    same, definitions = three_condition_report("same", base, base, base)
    split, _ = three_condition_report("split", base, [no, yes, no], base)
    split["attempts"].reverse()
    rows = summary_core.aggregate([same, split], [definitions] * 2)["tasks"]
    result = target._attempt_subsets(rows, 2)
    assert result["tasks"]["same"] == result["tasks"]["split"]
    matched = result["joint_outcomes"]
    for bound in ("lower", "upper"):
        assert matched["tasks"]["same"]["candidate"]["any_pass_only_success"][bound] == summary_core.fraction(
            Fraction()
        )
        assert matched["tasks"]["split"]["candidate"]["any_pass_only_success"][bound] == summary_core.fraction(
            Fraction(1, 3)
        )
        for field in ("any_pass_only_success", "any_pass_only_failure"):
            assert matched["equal_task_bounds"]["candidate"][field][bound] == summary_core.fraction(Fraction(1, 6))


def test_joint_subset_bounds_match_all_completions_of_two_triples():
    statuses = ["task_passed", "task_failed", "invalid_scope"]
    for cells in itertools.product(statuses, repeat=6):
        row, _ = three_condition_report("task", cells[:2], cells[2:4], cells[4:])
        for k in (1, 2):
            actual = target._joint_subset_bounds(row["attempts"], k)["candidate"]
            subsets = list(itertools.combinations(range(2), k))
            samples: dict[str, list[Fraction]] = {metric: [] for metric in actual}
            for completion in itertools.product(
                *[(True, False) if s == statuses[2] else (s == statuses[0],) for s in cells]
            ):
                for metric, rule in (("any_pass", any), ("all_pass", all)):
                    triples = [[rule(completion[i + j] for j in subset) for i in (0, 2, 4)] for subset in subsets]
                    for event, pattern in (
                        ("only_success", [False, True, False]),
                        ("only_failure", [True, False, True]),
                    ):
                        samples[f"{metric}_{event}"].append(Fraction(triples.count(pattern), len(subsets)))
            assert actual == {name: (min(values), max(values)) for name, values in samples.items()}


def test_joint_subsets_match_single_blocks_and_keep_short_tasks_visible():
    good, bad, unknown = "task_passed", "task_failed", "invalid_scope"
    first, definitions = three_condition_report("a", [bad], [good], [unknown])
    second, _ = three_condition_report("b", [good, bad], [bad, unknown], [good, bad])
    report_data = summary_core.aggregate([first, second], [definitions] * 2)
    rows = report_data["tasks"]
    result = target._attempt_subsets(rows, 1)["joint_outcomes"]
    for condition, expected in report_data["joint_outcomes"]["equal_task_weight"].items():
        for metric in ("any_pass", "all_pass"):
            assert result["equal_task_bounds"][condition][f"{metric}_only_success"] == expected["only_pass"]
            assert result["equal_task_bounds"][condition][f"{metric}_only_failure"] == expected["only_failure"]
    short = target._attempt_subsets(rows, 2)["joint_outcomes"]
    assert short["equal_task_bounds"] is None
    assert short["tasks"]["a"] is None and short["tasks"]["b"] is not None
    pair = summary_core.aggregate([report("pair", [good], [bad])], [DEFINITIONS])
    assert "joint_outcomes" not in target._attempt_subsets(pair["tasks"], 1)


def test_subset_cli_preserves_verified_report_and_uses_actual_attempts(capsys):
    plan = (
        Path(__file__).resolve().parents[1]
        / "benchmarks/agent-effectiveness/development/multi-task-historical-example.json"
    )
    assert target.main(["--plan", str(plan), "--attempt-subset-size", "2"]) == 0
    result = json.loads(capsys.readouterr().out)
    extra = result.pop("attempt_subsets")
    assert result == {"ok": True, **target.run_plan(plan)}
    assert extra["k"] == 2
    assert set(extra["equal_task_bounds"]) == {"default", "improved", "karpathy"}
    for cost in extra["stop_after_pass"]["equal_task_bounds"].values():
        assert cost["attempts"]["lower"] == cost["attempts"]["upper"] == summary_core.fraction(Fraction(1))
    for metrics in extra["joint_outcomes"]["equal_task_bounds"].values():
        assert len(metrics) == 4
        assert all(v["lower"] == v["upper"] == summary_core.fraction(Fraction()) for v in metrics.values())
    for metrics in extra["equal_task_bounds"].values():
        for bounds in metrics.values():
            assert bounds["lower"] == bounds["upper"] == summary_core.fraction(Fraction(1))


def test_historical_example_revalidates_recorded_attempts(monkeypatch):
    root = Path(__file__).resolve().parents[1]
    plan = root / "benchmarks/agent-effectiveness/development/multi-task-historical-example.json"
    pair_projections = []

    def count_pair_projections(attempts, conditions):
        if conditions == {"default", "candidate"}:
            pair_projections.append(len(attempts))
        return compare_blocks(attempts, conditions)

    monkeypatch.setattr(summary_core, "compare_blocks", count_pair_projections)
    result = target.run_plan(plan)
    assert pair_projections == [6, 6]
    for baseline in ("default", "karpathy"):
        diagnostic = result["paired_influence"][baseline]["improved"]
        assert diagnostic["workspace_count"] == diagnostic["task_count"] == 1
        assert list(diagnostic["omitting_task"].values()) == [None]
        assert list(diagnostic["omitting_workspace"].values()) == [None]
        assert diagnostic["equal_workspace_weight"]["mean_difference"] == {"numerator": 0, "denominator": 1}
    assert result["task_count"] == 1
    assert result["tasks"][0]["attempt_status_counts"]["default"]["task_passed"] == 3
    assert result["tasks"][0]["provider_model_snapshots"]["default"]["unavailable_attempts"] == 3
    for evidence in result["prompt_runtime_evidence"].values():
        assert evidence["planned_pairs"] == evidence["same_recorded_path"] == 3
        assert evidence["different_recorded_path"] == evidence["unavailable_pairs"] == 0
    assert result["comparisons"]["improved"]["equal_task_weight_mean_difference"] == {
        "numerator": 0,
        "denominator": 1,
    }
    assert result["quality_superiority_established"] is False
    direct = result["non_default_comparisons"]["karpathy"]["improved"]
    assert direct["equal_task_weight_mean_difference"] == {"numerator": 0, "denominator": 1}
    assert direct["paired_outcomes"]["pooled_block_counts"]["both_passed"] == 3
    order = direct["planned_order_outcomes"]["pooled_outcomes_by_planned_order"]
    assert order["baseline_first"]["both_passed"] == 2
    assert order["candidate_first"]["both_passed"] == 1
    assert direct["planned_order_outcomes"]["equal_task_and_order_weight"]["mean_difference"] == {
        "numerator": 0,
        "denominator": 1,
    }
    for evidence in result["planned_order_outcomes"].values():
        assert sum(sum(counts.values()) for counts in evidence["pooled_outcomes_by_planned_order"].values()) == 3


@pytest.mark.parametrize("same_task", [False, True])
def test_two_task_plan_revalidates_each_complete_trial(matched, tmp_path, same_task):
    protocol, trials = matched
    other = tmp_path / "second"
    other.mkdir()
    second_protocol = other / "protocol.json"
    config = json.loads(protocol.read_text(encoding="utf-8"))
    config["task"]["id"] = "another-fixture"
    if not same_task:
        config["task"]["brief"] = "Repair a different declared behavior."
    second_protocol.write_text(json.dumps(config), encoding="utf-8")
    second_hash = single.sha256(second_protocol)
    manifest = json.loads(protocol.with_name("protocol.grading.json").read_text(encoding="utf-8"))
    manifest["protocol_sha256"] = second_hash
    second_protocol.with_name("protocol.grading.json").write_text(json.dumps(manifest), encoding="utf-8")
    second_trials = other / "trials"
    shutil.copytree(trials, second_trials)
    for condition in config["conditions"]:
        directory = second_trials / "repetition-1" / condition
        launch = directory / "launch.json"
        launch.write_text(json.dumps({"protocol_sha256": second_hash}), encoding="utf-8")
        prompt = directory / "prompt.txt"
        prompt.write_text(config["task"]["brief"] + " Runtime: /fixture/python", encoding="utf-8")
        result_path = directory / "result.json"
        result = json.loads(result_path.read_text(encoding="utf-8"))
        result["protocol_sha256"] = second_hash
        result["task_id"] = "another-fixture"
        result["evidence_sha256"]["launch.json"] = single.sha256(launch)
        result["evidence_sha256"]["prompt.txt"] = single.sha256(prompt)
        result_path.write_text(json.dumps(result), encoding="utf-8")
    plan = tmp_path / "multi.json"
    plan.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "tasks": [
                    {
                        "id": "independent-fixture",
                        "protocol": str(protocol),
                        "protocol_sha256": single.sha256(protocol),
                        "trials": str(trials),
                    },
                    {
                        "id": "another-fixture",
                        "protocol": str(second_protocol),
                        "protocol_sha256": second_hash,
                        "trials": str(second_trials),
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    if same_task:
        with pytest.raises(ValueError, match="duplicate declared task"):
            target.run_plan(plan)
        return
    report = target.run_plan(plan)
    assert report["task_count"] == 2
    assert len(report["declared_shared_workspaces"]) == 1
    diagnostic = report["paired_influence"]["default"]["improved"]
    assert diagnostic["task_count"] == 2
    assert diagnostic["workspace_count"] == 1
    assert diagnostic["omitting_workspace"] == {report["declared_shared_workspaces"][0]["workspace_sha256"]: None}
    assert all(value is not None for value in diagnostic["omitting_task"].values())
    assert report["declared_shared_workspaces"][0]["task_ids"] == ["another-fixture", "independent-fixture"]
    assert len({item["sha256"] for item in report["declared_task_signatures"]}) == 2
    assert report["comparisons"]["improved"]["equal_task_weight_mean_difference"] == {"numerator": 0, "denominator": 1}
    (second_trials / "repetition-1/improved/result.json").unlink()
    with pytest.raises(ValueError, match="has not completed"):
        target.run_plan(plan)


def test_plan_rejects_reusing_a_protocol_under_another_task_id(tmp_path, monkeypatch):
    import hashlib

    protocol = tmp_path / "protocol.json"
    protocol.write_text(json.dumps({"conditions": DEFINITIONS}), encoding="utf-8")
    digest = hashlib.sha256(protocol.read_bytes()).hexdigest()
    plan = tmp_path / "plan.json"
    plan.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "tasks": [
                    {"id": "a", "protocol": "protocol.json", "protocol_sha256": digest, "trials": "first"},
                    {"id": "b", "protocol": "protocol.json", "protocol_sha256": digest, "trials": "second"},
                ],
            }
        ),
        encoding="utf-8",
    )
    first = report("a", ["task_passed"], ["task_passed"])
    first["protocol_sha256"] = digest
    monkeypatch.setattr(target, "summarize", lambda *args: first)
    with pytest.raises(ValueError, match="occurs more than once"):
        target.run_plan(plan)


def test_changed_plan_rejected_before_protocol_reads(tmp_path, capsys):
    plan = tmp_path / "plan.json"
    plan.write_text("invalid private content", encoding="utf-8")
    assert target.main(["--plan", str(plan), "--expect-plan-sha256", "0" * 64]) == 1
    assert json.loads(capsys.readouterr().out) == {
        "ok": False,
        "error": "Multi-task plan differs from the expected SHA-256",
    }


def test_expected_digest_preserves_historical_report():
    plan = (
        Path(__file__).resolve().parents[1]
        / "benchmarks/agent-effectiveness/development/multi-task-historical-example.json"
    )
    assert target.run_plan(plan, expected_sha256=single.sha256(plan)) == target.run_plan(plan)


def _budget_row(status, total):
    usage = None if total is None else {"input_tokens": total - 2, "cached_input_tokens": 5, "output_tokens": 2}
    return {"status": status, "usage": usage}


def test_budget_comparison_matches_all_completions():
    def possible(status, total):
        results = {"task_passed": [True], "task_failed": [False]}.get(status, [False, True])
        costs = [10, 11] if total is None else [total]
        return {int(passed and used <= 10) for passed in results for used in costs}

    def bounds(values):
        return {
            "lower": summary_core.fraction(Fraction(min(values))),
            "upper": summary_core.fraction(Fraction(max(values))),
        }

    cases = itertools.product(sorted(summary_core.STATUSES), [9, 10, 11, None])
    for left, right in itertools.product(cases, repeat=2):
        task = report("a", [left[0]], [right[0]])
        for attempt, pair in zip(task["attempts"], (left, right), strict=True):
            attempt.update(_budget_row(*pair))
        outcome = target._pass_within_tokens([task], 10)
        completions = list(itertools.product(possible(*left), possible(*right)))
        result = outcome["comparisons"]["default"]["candidate"]
        assert outcome["equal_task_rates"]["candidate"] == bounds(possible(*right))
        assert result["difference"] == bounds([b - a for a, b in completions])
        assert result["candidate_only"] == bounds([int(b > a) for a, b in completions])
        assert result["baseline_only"] == bounds([int(a > b) for a, b in completions])


def test_budget_comparison_matches_by_repetition_and_weights_tasks_equally():
    passed, failed = "task_passed", "task_failed"
    a, _ = three_condition_report("a", [passed, failed], [failed, passed], [passed, passed])
    b, _ = three_condition_report("b", [failed], [passed], [passed])
    for task in [a, b]:
        for row in task["attempts"]:
            row.update(_budget_row(row["status"], 11 if row["condition"] == "karpathy" else 10))
    a["attempts"][2:4] = reversed(a["attempts"][2:4])
    result = target._pass_within_tokens([a, b], 10)
    pair = result["comparisons"]["default"]["candidate"]
    assert pair["candidate_only"]["lower"] == summary_core.fraction(Fraction(3, 4))
    assert pair["baseline_only"]["upper"] == summary_core.fraction(Fraction(1, 4))
    assert pair["difference"]["lower"] == summary_core.fraction(Fraction(1, 2))
    assert result["comparisons"]["karpathy"]["candidate"]["difference"]["lower"] == summary_core.fraction(
        Fraction(3, 4)
    )
    assert result["counts"]["karpathy"]["over_limit"] == 3
    assert result["counts"]["default"]["failed"] == 2


def test_budget_cli_is_additive_and_rejects_nonpositive_limits(capsys):
    plan = (
        Path(__file__).resolve().parents[1]
        / "benchmarks/agent-effectiveness/development/multi-task-historical-example.json"
    )
    args = ["--plan", str(plan), "--cache-breakdown"]
    assert target.main(args) == 0
    before = json.loads(capsys.readouterr().out)
    assert "pass_within_tokens" not in before
    for limit in ("0", "-1"):
        assert target.main([*args, "--pass-within-tokens", limit]) == 1
        assert json.loads(capsys.readouterr().out)["ok"] is False
    assert target.main([*args, "--pass-within-tokens", "10000"]) == 0
    after = json.loads(capsys.readouterr().out)
    section = after.pop("pass_within_tokens")
    assert before == after
    assert section["limit"] == 10000
    assert section["task_count"] == len(before["tasks"])
    assert target.main([*args, "--pass-within-tokens", "10000", "--verify-only"]) == 0
    assert set(json.loads(capsys.readouterr().out)) == {"ok", "plan_sha256"}
