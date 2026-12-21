"""Cross-check matched three-condition outcomes against all binary completions."""

from fractions import Fraction
from itertools import product

import pytest
from _trial_summary import aggregate

from tests.test_summarize_multi_task_trials import DEFINITIONS, report, three_condition_report

PASS = "task_passed"
FAIL = "task_failed"
UNKNOWN = "timed_out"


@pytest.mark.parametrize("states", product((PASS, FAIL, UNKNOWN), repeat=3))
def test_each_unscored_slot_has_both_possible_outcomes(states):
    row, definitions = three_condition_report("a", *([state] for state in states))
    joint = aggregate([row], [definitions])["joint_outcomes"]
    assert joint["condition_order"] == ["default", "candidate", "karpathy"]
    assert joint["unscored_blocks"] == int(UNKNOWN in states)
    outcomes = product(*[(True, False) if state == UNKNOWN else (state == PASS,) for state in states])
    completions = list(outcomes)
    for index, name in enumerate(joint["condition_order"]):
        for metric, target in (("only_pass", True), ("only_failure", False)):
            possibilities = [v[index] == target and v.count(target) == 1 for v in completions]
            bounds = joint["equal_task_weight"][name][metric]
            assert bounds["lower"] == {"numerator": int(all(possibilities)), "denominator": 1}
            assert bounds["upper"] == {"numerator": int(any(possibilities)), "denominator": 1}


def test_repetitions_match_by_identifier_and_tasks_keep_equal_weight():
    first, definitions = three_condition_report("a", [FAIL], [PASS], [FAIL])
    second, _ = three_condition_report("b", [PASS, FAIL, PASS], [FAIL, PASS, FAIL], [PASS, FAIL, FAIL])
    second["attempts"].reverse()
    result = aggregate([first, second], [definitions, definitions])
    joint = result["joint_outcomes"]
    assert joint["planned_blocks"] == 4
    assert joint["pooled_block_counts"] == {"FPF": 2, "PFP": 1, "PFF": 1}
    candidate = joint["equal_task_weight"]["candidate"]
    assert candidate["only_pass"]["lower"] == {"numerator": 2, "denominator": 3}
    assert candidate["only_failure"]["upper"] == {"numerator": 1, "denominator": 6}


def test_pairwise_comparisons_can_conceal_opposite_overlap():
    even, definitions = three_condition_report(
        "a", [FAIL, FAIL, PASS, PASS], [FAIL, PASS, FAIL, PASS], [FAIL, PASS, PASS, FAIL]
    )
    odd, _ = three_condition_report("b", [FAIL, FAIL, PASS, PASS], [FAIL, PASS, FAIL, PASS], [PASS, FAIL, FAIL, PASS])
    left, right = (aggregate([task], [definitions]) for task in (even, odd))
    assert left["paired_outcomes"] == right["paired_outcomes"]
    assert (
        left["non_default_comparisons"]["candidate"]["karpathy"]["paired_outcomes"]
        == right["non_default_comparisons"]["candidate"]["karpathy"]["paired_outcomes"]
    )
    assert left["joint_outcomes"]["pooled_block_counts"].get("FPF", 0) == 0
    assert right["joint_outcomes"]["pooled_block_counts"]["FPF"] == 1


def test_two_conditions_keep_the_existing_report():
    assert "joint_outcomes" not in aggregate([report("a", [PASS], [FAIL])], [DEFINITIONS])


def test_beating_each_fixed_baseline_can_hide_no_task_leads():
    first, definitions = three_condition_report("a", [PASS], [PASS], [FAIL])
    second, _ = three_condition_report("b", [FAIL] * 4, [PASS] * 3 + [FAIL], [PASS] * 4)
    result = aggregate([first, second], [definitions, definitions])
    # Both baselines average 1/2. Candidate averages 7/8 but never ranks first alone.
    comparison = result["joint_outcomes"]["task_pass_rates"]["candidate"]
    assert comparison == {
        "strictly_best": {"lower": 0, "upper": 0},
        "tied_for_best": {"lower": 1, "upper": 1},
        "below_best": {"lower": 1, "upper": 1},
        "mean_gap_to_best_other": {
            "lower": {"numerator": -1, "denominator": 8},
            "upper": {"numerator": -1, "denominator": 8},
        },
    }


def test_task_lead_bounds_match_every_completion_of_two_repetitions():
    for states in product((PASS, FAIL, UNKNOWN), repeat=6):
        row, definitions = three_condition_report("a", states[:2], states[2:4], states[4:])
        joint = aggregate([row], [definitions])["joint_outcomes"]
        completions = product(*[(0, 1) if s == UNKNOWN else (int(s == PASS),) for s in states])
        totals = [[sum(outcome[i : i + 2]) for i in (0, 2, 4)] for outcome in completions]
        for i, name in enumerate(("default", "candidate", "karpathy")):
            comparison = joint["task_pass_rates"][name]
            gaps = [Fraction(t[i] - max(t[:i] + t[i + 1 :]), 2) for t in totals]
            bounds = comparison["mean_gap_to_best_other"]
            assert Fraction(**bounds["lower"]) == min(gaps)
            assert Fraction(**bounds["upper"]) == max(gaps)
            for key, sign in (("strictly_best", 1), ("tied_for_best", 0), ("below_best", -1)):
                hits = [(gap > 0) - (gap < 0) == sign for gap in gaps]
                assert comparison[key] == {"lower": int(all(hits)), "upper": int(any(hits))}
