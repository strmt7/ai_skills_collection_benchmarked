"""Validate exact paired analysis with independent finite-outcome enumeration."""

from __future__ import annotations

import copy
import hashlib
import itertools
import json
import math
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

import analyze_paired_task_outcomes as target
import pytest

pytest_plugins = ("test_summarize_agent_trials",)


def analysis_plan(**changes):
    plan = {
        "schema_version": 1,
        "trial_plan_sha256": "a" * 64,
        "partition": "holdout",
        "baseline": "default",
        "candidate": "candidate",
        "alternative": "greater",
        "family_comparisons": 2,
        "family_alpha": "0.05",
    }
    plan.update(changes)
    return plan


def task_report(pairs):
    tasks = []
    for index, (baseline, candidate) in enumerate(pairs):
        tasks.append(
            {
                "task_id": str(index),
                "attempts": [
                    {"condition": "default", "repetition": 1, "status": baseline},
                    {"condition": "candidate", "repetition": 1, "status": candidate},
                ],
            }
        )
    return {
        "plan_sha256": "a" * 64,
        "partition": "holdout",
        "model_requested": "model",
        "reasoning_effort_requested": "high",
        "condition_definitions": {"default": {}, "candidate": {}},
        "task_count": len(tasks),
        "tasks": tasks,
    }


def test_exact_tails_match_independent_coin_flip_enumeration():
    assert target.exact_p_value(0, 0, "greater") == 1
    assert target.exact_p_value(0, 0, "two-sided") == 1
    for n in range(1, 10):
        sample = [sum(sequence) for sequence in itertools.product((0, 1), repeat=n)]
        for wins in range(n + 1):
            greater = Fraction(sum(value >= wins for value in sample), len(sample))
            lower = Fraction(sum(value <= min(wins, n - wins) for value in sample), len(sample))
            assert target.exact_p_value(wins, n - wins, "greater") == greater
            assert target.exact_p_value(wins, n - wins, "two-sided") == min(Fraction(1), 2 * lower)


def test_analysis_preserves_direction_family_and_unverified_assumptions():
    pairs = [("task_failed", "task_passed")] * 8 + [("task_passed", "task_failed")] + [("task_passed", "task_passed")]
    result = target.analyze(task_report(pairs), analysis_plan())
    assert result["outcomes"] == {
        "both_passed": 1,
        "baseline_only_passed": 1,
        "candidate_only_passed": 8,
        "neither_passed": 0,
    }
    assert Fraction(**result["candidate_minus_baseline_pass_rate"]) == Fraction(7, 10)
    assert Fraction(**result["exact_conditional_p_value"]) == Fraction(5, 256)
    assert Fraction(**result["bonferroni_adjusted_p_value"]) == Fraction(5, 128)
    assert result["reject_equal_discordance_under_assumptions"] is True
    assert result["quality_superiority_established"] is False
    assert result["task_independence_verified"] is False
    assert result["preregistration_verified"] is False
    assert result["provider_model_identity_verified"] is False
    assert result["reported_snapshot_pairs"]["incomplete"] == 10
    reverse = target.analyze(task_report(pairs), analysis_plan(baseline="candidate", candidate="default"))
    assert Fraction(**reverse["candidate_minus_baseline_pass_rate"]) == Fraction(-7, 10)
    assert reverse["reject_equal_discordance_under_assumptions"] is False


def test_population_margin_uses_strict_familywise_bound_without_rounding():
    report = task_report([("task_failed", "task_passed")] * 40)
    original = target.analyze(report, analysis_plan())
    assert "minimum_population_gain" not in original
    bound = Fraction(**original["familywise_candidate_minus_baseline_interval"]["lower"])
    assert 0 < bound < 1
    with localcontext() as context:
        context.prec = 70
        exact = Decimal(bound.numerator) / Decimal(bound.denominator)
        assert Fraction(exact) == bound
        for offset in (-1, 0, 1):
            margin = exact + offset * Decimal("1e-50")
            plan = analysis_plan(schema_version=2, minimum_population_gain=str(margin))
            result = target.analyze(report, plan)
            assert result.pop("familywise_lower_bound_exceeds_margin") is (offset < 0)
            assert Fraction(**result.pop("minimum_population_gain")) == Fraction(margin)
            assert result == original
            assert result["quality_superiority_established"] is False


@pytest.mark.parametrize("margin", [None, True, 0.05, "0", "1", "NaN", "-0.1", "1e-101", ""])
def test_versioned_plan_requires_explicit_positive_margin(margin):
    with pytest.raises(ValueError):
        target.parse_plan(analysis_plan(schema_version=2, minimum_population_gain=margin))


def test_margin_cannot_be_implicitly_added_or_removed():
    with pytest.raises(ValueError):
        target.parse_plan(analysis_plan(minimum_population_gain="0.05"))
    with pytest.raises(ValueError):
        target.parse_plan(analysis_plan(schema_version=2))


@pytest.mark.parametrize("gain", [None, True, 0.1, "NaN", "-0.1", "1.01", "1e-101", ""])
def test_combined_plan_requires_exact_observed_gain(gain):
    with pytest.raises(ValueError, match="observed gain"):
        target.parse_plan(analysis_plan(schema_version=3, minimum_population_gain=".1", minimum_observed_gain=gain))


def test_observed_rule_requires_explicit_version_and_both_thresholds():
    for version, fields in [(2, {"minimum_observed_gain": ".1"}), (3, {})]:
        with pytest.raises(ValueError, match="fields"):
            target.parse_plan(analysis_plan(schema_version=version, minimum_population_gain=".1", **fields))
    with pytest.raises(ValueError, match="fields"):
        target.parse_plan(analysis_plan(schema_version=3, minimum_observed_gain=".1"))


@pytest.mark.parametrize("direction", ["greater", "two-sided"])
@pytest.mark.parametrize(
    "wins, losses, favorable, margin", [(9, 0, False, True), (15, 5, True, False), (10, 0, True, True)]
)
def test_combined_decision_requires_both_events_on_the_same_tasks(direction, wins, losses, favorable, margin):
    report = task_report(
        [("task_failed", "task_passed")] * wins
        + [("task_passed", "task_failed")] * losses
        + [("task_passed", "task_passed")] * (20 - wins - losses)
    )
    plan = analysis_plan(
        schema_version=3,
        minimum_population_gain=".1",
        minimum_observed_gain=".5",
        family_alpha=".4",
        alternative=direction,
    )
    result = target.analyze(report, plan)
    assert result["favorable_rejection"] is favorable
    assert result["familywise_lower_bound_exceeds_margin"] is margin
    assert result["favorable_and_margin"] is (favorable and margin)
    assert result["quality_superiority_established"] is False


@pytest.mark.parametrize(
    "gain, both", [("0", True), ("0.75", True), ("0.750000000000000000000000000001", False), ("1", False)]
)
def test_joint_decision_preserves_inclusive_decimal_threshold(gain, both):
    report = task_report([("task_failed", "task_passed")] * 40)
    report["condition_definitions"]["karpathy"] = {}
    for i, task in enumerate(report["tasks"]):
        status = "task_passed" if i < 10 else "task_failed"
        task["attempts"].append({"condition": "karpathy", "repetition": 1, "status": status})
    plan = analysis_plan(
        schema_version=3, minimum_population_gain=".05", minimum_observed_gain=gain, second_baseline="karpathy"
    )
    result = target.analyze(report, plan)
    assert Fraction(**result["minimum_observed_gain"]) == Fraction(gain)
    assert result["both_lower_bounds_exceed_margin"] is True
    assert result["both_favorable_and_margin"] is both
    assert [row["favorable_and_margin"] for row in result["comparisons"]] == [True, both]


@pytest.mark.parametrize("wins, losses, rejected", [(0, 10, True), (1, 0, False), (0, 0, False)])
def test_zero_observed_threshold_still_requires_positive_significant_gain(wins, losses, rejected):
    report = task_report(
        [("task_failed", "task_passed")] * wins
        + [("task_passed", "task_failed")] * losses
        + [("task_failed", "task_failed")]
    )
    plan = analysis_plan(
        schema_version=3, minimum_population_gain=".01", minimum_observed_gain="0", alternative="two-sided"
    )
    result = target.analyze(report, plan)
    assert result["reject_equal_discordance_under_assumptions"] is rejected
    assert result["favorable_rejection"] is False
    assert result["favorable_and_margin"] is False


def test_no_discordance_is_not_evidence_of_an_advantage():
    result = target.analyze(
        task_report([("task_passed", "task_passed"), ("task_failed", "task_failed")]), analysis_plan()
    )
    assert result["exact_conditional_p_value"] == {"numerator": 1, "denominator": 1}
    assert result["reject_equal_discordance_under_assumptions"] is False


@pytest.mark.parametrize("status", ["timed_out", "invalid_scope", "harness_error"])
def test_unscored_pairs_are_not_silently_filtered_or_failed(status):
    with pytest.raises(ValueError, match="Unscored"):
        target.analyze(task_report([("task_passed", status)]), analysis_plan())


def test_repeated_or_unmatched_attempts_are_refused():
    report = task_report([("task_passed", "task_passed")])
    extra = copy.deepcopy(report["tasks"][0]["attempts"][0])
    extra["repetition"] = 2
    report["tasks"][0]["attempts"].append(extra)
    with pytest.raises(ValueError, match="exactly one matched"):
        target.analyze(report, analysis_plan())
    report["tasks"][0]["attempts"].pop()
    report["tasks"][0]["attempts"][1]["repetition"] = 2
    with pytest.raises(ValueError, match="exactly one matched"):
        target.analyze(report, analysis_plan())


@pytest.mark.parametrize(
    "changes",
    [
        {"schema_version": True},
        {"trial_plan_sha256": "A" * 64},
        {"family_comparisons": True},
        {"family_comparisons": 0},
        {"family_comparisons": 1001},
        {"family_alpha": "NaN"},
        {"family_alpha": "0"},
        {"family_alpha": 0.05},
        {"alternative": "less"},
        {"candidate": "default"},
    ],
)
def test_invalid_analysis_plans_are_rejected(changes):
    with pytest.raises(ValueError):
        target.parse_plan(analysis_plan(**changes))


def test_snapshot_sensitivity_matches_all_binary_replacements():
    statuses = ("task_failed", "task_passed")
    pairs = list(itertools.product(statuses, repeat=2))
    for roster in itertools.product(pairs, repeat=3):
        report = task_report(roster)
        original = target.analyze(report, analysis_plan())
        assert original["snapshot_sensitivity"]["lower"] == {"numerator": -1, "denominator": 1}
        assert original["snapshot_sensitivity"]["upper"] == {"numerator": 1, "denominator": 1}
        for task, ids in zip(report["tasks"], (("a", "a"), ("a", "b"), ("a", None)), strict=True):
            for attempt, snapshot in zip(task["attempts"], ids, strict=True):
                attempt["provider_model_snapshot"] = snapshot
        result = target.analyze(report, analysis_plan())
        bounds = result["snapshot_sensitivity"]
        assert "combined_decision_stability" not in bounds
        replacements = []
        for left, right in itertools.product(pairs, repeat=2):
            net = sum((b == "task_passed") - (a == "task_passed") for a, b in (roster[0], left, right))
            replacements.append(Fraction(net, 3))
        assert bounds["uncertain_pairs"] == 2
        assert bounds["net_wins_by_snapshot_pair"] == {
            name: (b == "task_passed") - (a == "task_passed")
            for name, (a, b) in zip(("same", "different", "incomplete"), roster, strict=True)
        }
        for key, value in (("lower", min(replacements)), ("upper", max(replacements))):
            assert bounds[key] == {"numerator": value.numerator, "denominator": value.denominator}
        for key in ("outcomes", "exact_conditional_p_value", "familywise_candidate_minus_baseline_interval"):
            assert result[key] == original[key]


def test_snapshot_sensitivity_keeps_control_specific_disagreement_visible():
    report = task_report([("task_failed", "task_passed")] * 40)
    report["condition_definitions"]["karpathy"] = {}
    for i, task in enumerate(report["tasks"]):
        for row in task["attempts"]:
            row["provider_model_snapshot"] = "a" if i < 20 else "b"
        task["attempts"].append(
            {"condition": "karpathy", "repetition": 1, "status": "task_failed", "provider_model_snapshot": "b"}
        )
    plan = analysis_plan(
        schema_version=3, second_baseline="karpathy", minimum_population_gain=".05", minimum_observed_gain=".10"
    )
    result = target.analyze(report, plan)
    assert result["both_favorable_and_margin"] is True
    first, second = result["comparisons"]
    assert first["snapshot_sensitivity"]["combined_decision_stability"] == "always"
    assert second["snapshot_sensitivity"]["combined_decision_stability"] == "sometimes"
    assert first["distinct_reported_snapshot_identifiers"] == 2
    assert first["snapshot_sensitivity"]["lower"] == first["candidate_minus_baseline_pass_rate"]
    assert second["snapshot_sensitivity"]["lower"] == {"numerator": 0, "denominator": 1}
    assert second["snapshot_sensitivity"]["upper"] == {"numerator": 1, "denominator": 1}
    assert result["quality_superiority_established"] is False


def test_mixed_or_unavailable_snapshot_evidence_is_not_hidden():
    report = task_report([("task_failed", "task_passed")] * 3)
    for task, values in zip(report["tasks"], (("one", "one"), ("one", "two"), (None, "one")), strict=True):
        for attempt, value in zip(task["attempts"], values, strict=True):
            attempt["provider_model_snapshot"] = value
    result = target.analyze(report, analysis_plan())
    assert result["reported_snapshot_pairs"] == {"same": 1, "different": 1, "incomplete": 1}
    assert result["distinct_reported_snapshot_identifiers"] == 2
    assert result["snapshot_sensitivity"]["lower"] == {"numerator": -1, "denominator": 3}
    assert result["provider_model_identity_verified"] is False


@pytest.mark.parametrize(
    ("matched", "version"),
    [(("default", "improved"), 1), (("default", "karpathy", "improved"), 2), (("default", "karpathy", "improved"), 3)],
    indirect=["matched"],
)
def test_cli_revalidates_real_report_fixture_and_binds_the_plan(matched, version, tmp_path: Path, capsys):
    protocol, trials = matched
    plan = tmp_path / "plan.json"
    plan.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "tasks": [
                    {
                        "id": "independent-fixture",
                        "protocol": protocol.name,
                        "protocol_sha256": hashlib.sha256(protocol.read_bytes()).hexdigest(),
                        "trials": trials.name,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    digest = hashlib.sha256(plan.read_bytes()).hexdigest()
    choices = tmp_path / "analysis.json"
    settings = analysis_plan(trial_plan_sha256=digest, partition="development", candidate="improved")
    if version >= 2:
        settings.update(schema_version=version, minimum_population_gain="0.05", second_baseline="karpathy")
    if version == 3:
        settings["minimum_observed_gain"] = "0.10"
    choices.write_text(json.dumps(settings), encoding="utf-8")
    args = ["--plan", str(plan), "--analysis-plan", str(choices)]
    assert target.main(args) == 0
    full = capsys.readouterr().out
    result = json.loads(full)
    assert target.main([*args, "--compact"]) == 0
    compact = capsys.readouterr().out
    assert json.loads(compact) == result
    assert len(compact.splitlines()) == 1 and len(compact) < len(full)
    assert result["ok"] is True
    assert result["plan_sha256"] == digest
    assert target.main([*args, "--compact", "--verify-only"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "ok": True,
        "plan_sha256": digest,
        "analysis_plan_sha256": hashlib.sha256(choices.read_bytes()).hexdigest(),
    }
    assert result["analysis_plan_sha256"] == hashlib.sha256(choices.read_bytes()).hexdigest()
    for pair in result.get("comparisons", [result]):
        assert pair["snapshot_sensitivity"]["uncertain_pairs"] == 1 - pair["reported_snapshot_pairs"]["same"]
    if version == 3:
        assert result["both_favorable_and_margin"] is False
    else:
        assert "both_favorable_and_margin" not in result
    if version >= 2:
        assert result["both_lower_bounds_exceed_margin"] is False
        assert [cell["passed"] for cell in result["joint_outcomes"] if cell["tasks"]] == [
            ["improved", "default", "karpathy"]
        ]
        assert [pair["outcomes"]["both_passed"] for pair in result["comparisons"]] == [1, 1]
    else:
        assert result["outcomes"]["both_passed"] == 1
    settings["trial_plan_sha256"] = "f" * 64
    choices.write_text(json.dumps(settings), encoding="utf-8")
    assert target.main(["--plan", str(plan), "--analysis-plan", str(choices)]) == 1
    failure = json.loads(capsys.readouterr().out)
    assert failure["ok"] is False
    assert target.main([*args, "--compact"]) == 1
    assert json.loads(capsys.readouterr().out) == failure


@pytest.mark.parametrize("second", [None, "", " ", "default", "candidate", 2])
def test_second_baseline_must_be_named_and_distinct(second):
    with pytest.raises(ValueError):
        target.parse_plan(analysis_plan(schema_version=2, minimum_population_gain="0.05", second_baseline=second))


@pytest.mark.parametrize("other_passes", [0, 40])
def test_joint_margin_reuses_one_verified_report(tmp_path, capsys, monkeypatch, other_passes):
    report = task_report([("task_failed", "task_passed")] * 40)
    report["condition_definitions"]["karpathy"] = {}
    for i, task in enumerate(report["tasks"]):
        status = "task_passed" if i < other_passes else "task_failed"
        task["attempts"].append({"condition": "karpathy", "repetition": 1, "status": status})
    plan = analysis_plan(schema_version=2, minimum_population_gain="0.05", second_baseline="karpathy")
    choices = tmp_path / "analysis.json"
    choices.write_text(json.dumps(plan), encoding="utf-8")
    calls = []

    def verified(path, *, expected_sha256):
        assert expected_sha256 == plan["trial_plan_sha256"]
        calls.append(path)
        return report

    monkeypatch.setattr(target, "run_plan", verified)
    assert target.main(["--plan", "trial.json", "--analysis-plan", str(choices), "--compact"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert calls == [Path("trial.json")]
    assert result["analysis_plan_sha256"] == hashlib.sha256(choices.read_bytes()).hexdigest()
    assert result["both_lower_bounds_exceed_margin"] is (other_passes == 0)
    assert result["quality_superiority_established"] is False
    assert [pair["baseline"] for pair in result["comparisons"]] == ["default", "karpathy"]
    for pair in result["comparisons"]:
        separate = target.analyze(
            report, analysis_plan(schema_version=2, minimum_population_gain="0.05", baseline=pair["baseline"])
        )
        assert {k: separate[k] for k in pair} == pair
        assert all(result[k] == v for k, v in separate.items() if k not in pair)
    report["tasks"][-1]["attempts"][-1]["status"] = "unscored"
    with pytest.raises(ValueError, match="Unscored"):
        target.analyze(report, plan)


def test_second_baseline_requires_complete_family_and_both_conditions():
    plan = analysis_plan(schema_version=2, minimum_population_gain="0.05", second_baseline="karpathy")
    with pytest.raises(ValueError, match="family"):
        target.parse_plan({**plan, "family_comparisons": 1})
    report = task_report([("task_passed", "task_passed")])
    with pytest.raises(ValueError, match="conditions"):
        target.analyze(report, plan)
    report["condition_definitions"]["karpathy"] = {}
    with pytest.raises(ValueError, match="matched"):
        target.analyze(report, plan)


def test_non_default_reference_uses_its_own_matched_outcomes():
    report = task_report([("task_passed", "task_passed"), ("task_failed", "task_failed")])
    report["condition_definitions"]["karpathy"] = {}
    for task, status in zip(report["tasks"], ("task_failed", "task_passed"), strict=True):
        task["attempts"].append({"condition": "karpathy", "repetition": 1, "status": status})
    result = target.analyze(report, analysis_plan(baseline="karpathy"))
    assert result["outcomes"]["candidate_only_passed"] == 1
    assert result["outcomes"]["baseline_only_passed"] == 1
    assert result["candidate_minus_baseline_pass_rate"] == {"numerator": 0, "denominator": 1}


def test_partition_identity_and_condition_must_match_verified_report():
    report = task_report([("task_passed", "task_passed")])
    for plan in (
        analysis_plan(partition="development"),
        analysis_plan(trial_plan_sha256="b" * 64),
        analysis_plan(candidate="missing"),
    ):
        with pytest.raises(ValueError):
            target.analyze(report, plan)
    report["tasks"].append(copy.deepcopy(report["tasks"][0]))
    report["task_count"] = 2
    with pytest.raises(ValueError, match="unique"):
        target.analyze(report, analysis_plan())


def test_two_sided_tail_is_symmetric_and_single_sided_tail_is_directional():
    for wins, losses in ((0, 10), (1, 9), (3, 2), (10, 0)):
        assert target.exact_p_value(wins, losses, "two-sided") == target.exact_p_value(losses, wins, "two-sided")
        assert target.exact_p_value(wins, losses, "greater") + target.exact_p_value(losses, wins, "greater") >= 1


def direct_binomial_cdf(n, wins, p):
    return sum(math.comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(wins + 1))


def test_exact_binomial_upper_grid_matches_independent_tail_enumeration():
    tail = Fraction(1, 80)
    grid = 1 << 32
    for n in range(1, 9):
        for wins in range(n):
            upper = target._binomial_upper(wins, n, tail)
            assert (upper * grid).denominator == 1

            assert direct_binomial_cdf(n, wins, upper) <= tail
            assert direct_binomial_cdf(n, wins, upper - Fraction(1, grid)) > tail
        assert target._binomial_upper(n, n, tail) == 1


def test_paired_intervals_cover_small_exact_multinomial_distributions():
    alpha = Fraction(1, 10)
    # Exact enumeration includes negative dependence of the win and loss
    # indicators. It is independent of the implementation's tail inversion.
    for n in range(1, 7):
        intervals = {
            (wins, losses): target.paired_difference_interval(wins, losses, n, alpha, 1)
            for wins in range(n + 1)
            for losses in range(n - wins + 1)
        }
        for a in range(5):
            for b in range(5 - a):
                p, q = Fraction(a, 4), Fraction(b, 4)
                covered = Fraction()
                for (wins, losses), (lower, upper) in intervals.items():
                    probability = (
                        math.comb(n, wins)
                        * math.comb(n - wins, losses)
                        * p**wins
                        * q**losses
                        * (1 - p - q) ** (n - wins - losses)
                    )
                    if lower <= p - q <= upper:
                        covered += probability
                assert covered >= 1 - alpha


def test_interval_direction_and_family_adjustment():
    alpha = Fraction(1, 20)
    lower, upper = target.paired_difference_interval(8, 1, 10, alpha, 1)
    reverse_lower, reverse_upper = target.paired_difference_interval(1, 8, 10, alpha, 1)
    assert (reverse_lower, reverse_upper) == (-upper, -lower)
    assert lower <= Fraction(7, 10) <= upper
    family_lower, family_upper = target.paired_difference_interval(8, 1, 10, alpha, 10)
    assert family_lower <= lower <= upper <= family_upper
    result = target.analyze(
        task_report(
            [("task_failed", "task_passed")] * 8 + [("task_passed", "task_failed")] + [("task_passed", "task_passed")]
        ),
        analysis_plan(),
    )
    interval = result["familywise_candidate_minus_baseline_interval"]
    assert Fraction(**interval["confidence_level"]) == Fraction(19, 20)
    assert (Fraction(**interval["lower"]), Fraction(**interval["upper"])) == (
        target.paired_difference_interval(8, 1, 10, alpha, 2)
    )


@pytest.mark.parametrize(
    "args",
    [
        (-1, 0, 1, Fraction(1, 20), 1),
        (1, 1, 1, Fraction(1, 20), 1),
        (0, 0, 0, Fraction(1, 20), 1),
        (0, 0, 1, Fraction(0), 1),
        (0, 0, 1, Fraction(1, 20), True),
    ],
)
def test_invalid_interval_parameters_are_rejected(args):
    with pytest.raises(ValueError, match="Invalid paired interval"):
        target.paired_difference_interval(*args)


@pytest.mark.parametrize(
    ("n", "wins", "losses", "family", "reference_lower", "reference_upper"),
    [
        (10, 8, 1, 2, -0.168782977526363, 0.9871990651865448),
        (100, 35, 20, 1, -0.05961208699810197, 0.34786956913242717),
        (1000, 500, 200, 2, 0.2266569871313612, 0.3705954548665743),
        (1, 1, 0, 1, -0.975, 1.0),
        (20, 0, 0, 1, -0.19675967970462538, 0.19675967970462538),
    ],
)
def test_interval_matches_independent_beta_quantile_reference(
    n, wins, losses, family, reference_lower, reference_upper
):
    # Reference endpoints were independently generated using SciPy 1.18.1
    # beta quantiles, not the implementation's integer binomial-tail inversion.
    lower, upper = target.paired_difference_interval(wins, losses, n, Fraction(1, 20), family)
    assert float(lower) <= reference_lower + 1e-12
    assert float(upper) >= reference_upper - 1e-12
    assert float(lower) == pytest.approx(reference_lower, abs=5e-10)
    assert float(upper) == pytest.approx(reference_upper, abs=5e-10)


@pytest.mark.parametrize("wins, losses", [(0, 1000), (1, 999), (499, 501), (500, 500), (999, 1), (1000, 0)])
def test_exact_large_tails_match_independent_integer_sums(wins, losses):
    n = wins + losses
    denominator = 1 << n
    upper = sum(math.comb(n, k) for k in range(wins, n + 1))
    lower = sum(math.comb(n, k) for k in range(min(wins, losses) + 1))
    assert target.exact_p_value(wins, losses, "greater") == Fraction(upper, denominator)
    assert target.exact_p_value(wins, losses, "two-sided") == min(Fraction(1), Fraction(2 * lower, denominator))


def test_interval_reuses_identical_exact_bounds(monkeypatch):
    original = target._binomial_upper
    seen = []

    def bound(successes, n, tail):
        seen.append(successes)
        return original(successes, n, tail)

    monkeypatch.setattr(target, "_binomial_upper", bound)
    lower, upper = target.paired_difference_interval(3, 3, 10, Fraction(1, 20), 2)
    assert lower == -upper
    assert seen == [3, 7]


@pytest.mark.parametrize("task_count", [True, 1.0])
def test_analysis_rejects_noninteger_task_counts(task_count):
    report = task_report([("task_passed", "task_passed")])
    report["task_count"] = task_count
    with pytest.raises(ValueError, match="verified tasks"):
        target.analyze(report, analysis_plan())


@pytest.mark.parametrize("repetition", [True, 1.0])
def test_analysis_rejects_noninteger_repetition(repetition):
    report = task_report([("task_passed", "task_passed")])
    report["tasks"][0]["attempts"][0]["repetition"] = repetition
    with pytest.raises(ValueError, match="exactly one matched"):
        target.analyze(report, analysis_plan())


def test_analysis_rejects_invalid_direct_condition_definitions():
    report = task_report([("task_passed", "task_passed")])
    report["condition_definitions"] = ["default", "candidate"]
    with pytest.raises(ValueError, match="not both"):
        target.analyze(report, analysis_plan())


def test_analysis_rejects_whitespace_only_identities():
    report = task_report([("task_passed", "task_passed")])
    report["tasks"][0]["task_id"] = " "
    with pytest.raises(ValueError, match="unique"):
        target.analyze(report, analysis_plan())
    report["tasks"][0]["task_id"] = "task"
    report["tasks"][0]["attempts"][0]["provider_model_snapshot"] = " "
    with pytest.raises(ValueError, match="snapshot identifier"):
        target.analyze(report, analysis_plan())


def three_arm_report(rows):
    def status(passed):
        return "task_passed" if passed else "task_failed"

    report = task_report([(status(first), status(candidate)) for candidate, first, _ in rows])
    report["condition_definitions"]["karpathy"] = {}
    for task, (_, _, second) in zip(report["tasks"], rows, strict=True):
        task["attempts"].append({"condition": "karpathy", "repetition": 1, "status": status(second)})
    return report


def test_identical_pairwise_scores_can_hide_different_shared_outcomes():
    plan = analysis_plan(schema_version=2, minimum_population_gain=".05", second_baseline="karpathy")
    together = [(candidate, passed, passed) for candidate, passed in itertools.product((False, True), repeat=2)]
    apart = [(candidate, first, not second) for candidate, first, second in together]
    shared, split = [target.analyze(three_arm_report(rows), plan) for rows in (together, apart)]
    assert shared["comparisons"] == split["comparisons"]
    for result, expected in [(shared, 1), (split, 0)]:
        cells = result["joint_outcomes"]
        assert len(cells) == 8
        assert sum(cell["tasks"] for cell in cells) == 4
        counts = {tuple(cell["passed"]): cell["tasks"] for cell in cells}
        assert counts[("candidate",)] == counts[("default", "karpathy")] == expected
        assert counts[()] == counts[("candidate", "default", "karpathy")] == expected
        assert result["quality_superiority_established"] is False


def test_joint_cells_preserve_snapshot_overlap_and_reconstruct_both_pairs():
    plan = analysis_plan(
        schema_version=3, minimum_population_gain=".1", minimum_observed_gain=".2", second_baseline="karpathy"
    )
    rows = [row for count, row in enumerate(itertools.product((False, True), repeat=3), 1) for _ in range(count)]
    report = three_arm_report(rows)
    for index, task in enumerate(report["tasks"]):
        for attempt, snapshot in zip(
            task["attempts"], [("a", "a", "a"), ("a", "b", "a"), (None, "b", "a")][index % 3], strict=True
        ):
            attempt["provider_model_snapshot"] = snapshot
        task["attempts"].reverse()
    result = target.analyze(report, plan)
    cells = result["joint_outcomes"]
    assert sum(cell["tasks"] for cell in cells) == len(rows)
    for cell in cells:
        groups = cell["reported_snapshots"]
        assert sum(groups.values()) == cell["tasks"]
        indices = [
            i
            for i, row in enumerate(rows)
            if list(itertools.compress(["candidate", "default", "karpathy"], row)) == cell["passed"]
        ]
        assert groups == {
            name: sum(i % 3 == k for i in indices) for k, name in enumerate(("same", "different", "incomplete"))
        }
    for pair in result["comparisons"]:
        for label, (first, second) in {
            "both_passed": (True, True),
            "baseline_only_passed": (True, False),
            "candidate_only_passed": (False, True),
            "neither_passed": (False, False),
        }.items():
            assert pair["outcomes"][label] == sum(
                cell["tasks"]
                for cell in cells
                if (pair["baseline"] in cell["passed"]) == first and ("candidate" in cell["passed"]) == second
            )
    assert "joint_outcomes" not in target.analyze(report, analysis_plan())


@pytest.mark.parametrize("direction", ["greater", "two-sided"])
@pytest.mark.parametrize("wins, losses", [(0, 18), (8, 0), (10, 0), (13, 1), (18, 0)])
def test_snapshot_decision_matches_every_replacement(direction: str, wins: int, losses: int) -> None:
    passed, failed = "task_passed", "task_failed"
    fixed = [(failed, passed)] * wins + [(passed, failed)] * losses + [(passed, passed)] * (18 - wins - losses)
    plan = analysis_plan(
        schema_version=3,
        minimum_population_gain=".1",
        minimum_observed_gain=".5",
        family_alpha=".4",
        alternative=direction,
    )
    outcomes = list(itertools.product((failed, passed), repeat=2))
    decisions = set()
    labels = set()
    for left, right in itertools.product(outcomes, repeat=2):
        report = task_report([*fixed, left, right])
        for task in report["tasks"][:-1]:
            for attempt in task["attempts"]:
                attempt["provider_model_snapshot"] = "same"
        report["tasks"][-2]["attempts"][0]["provider_model_snapshot"] = "other"
        result = target.analyze(report, plan)
        decisions.add(result["favorable_and_margin"])
        labels.add(result["snapshot_sensitivity"]["combined_decision_stability"])
    expected = "sometimes" if len(decisions) == 2 else "always" if True in decisions else "never"
    assert labels == {expected}


def test_missing_snapshots_do_not_turn_a_positive_gain_into_a_robust_decision():
    plan = analysis_plan(schema_version=3, minimum_population_gain=".1", minimum_observed_gain=".5")
    report = task_report([("task_failed", "task_passed")] * 40)
    for task in report["tasks"][:29]:
        for attempt in task["attempts"]:
            attempt["provider_model_snapshot"] = "same"
    result = target.analyze(report, plan)
    assert result["favorable_and_margin"] is True
    assert result["snapshot_sensitivity"]["lower"] == {"numerator": 9, "denominator": 20}
    assert result["snapshot_sensitivity"]["combined_decision_stability"] == "sometimes"


@pytest.mark.parametrize("alternative", ["greater", "two-sided"])
@pytest.mark.parametrize("minimum", ["0", ".75"])
def test_decision_distance_matches_all_task_replacements(alternative, minimum):
    """Enumerate every reassignment of win, loss or tie on an eight-task roster."""
    plan = analysis_plan(
        schema_version=3,
        minimum_population_gain=".01",
        minimum_observed_gain=minimum,
        family_alpha=".6",
        family_comparisons=1,
        alternative=alternative,
    )
    passed, failed = "task_passed", "task_failed"
    outcomes = [(failed, passed), (passed, failed), (passed, passed)]
    reports = {}
    for wins in range(9):
        for losses in range(9 - wins):
            pairs = [outcomes[0]] * wins + [outcomes[1]] * losses + [outcomes[2]] * (8 - wins - losses)
            reports[wins, losses] = target.analyze(task_report(pairs), plan)
    failing = [
        row
        for row in itertools.product(range(3), repeat=8)
        if not reports[row.count(0), row.count(1)]["favorable_and_margin"]
    ]
    distances = set()
    for (wins, losses), report in reports.items():
        expected = 0
        if report["favorable_and_margin"]:
            original = (0,) * wins + (1,) * losses + (2,) * (8 - wins - losses)
            expected = min(sum(a != b for a, b in zip(original, row, strict=True)) for row in failing)
        assert report["minimum_task_replacements_to_fail"] == expected
        distances.add(expected)
    assert {0, 1, 2} <= distances


@pytest.mark.parametrize("ties", [0, 10, 11])
def test_shared_roster_failure_distance_uses_weaker_comparison(ties):
    report = three_arm_report([(True, False, i < ties) for i in range(40)])
    plan = analysis_plan(
        schema_version=3, minimum_population_gain=".05", minimum_observed_gain=".75", second_baseline="karpathy"
    )
    result = target.analyze(report, plan)
    expected = {0: 6, 10: 1, 11: 0}[ties]
    assert result["minimum_task_replacements_to_fail_either"] == expected
    assert result["comparisons"][0]["minimum_task_replacements_to_fail"] == 6
    assert result["comparisons"][1]["minimum_task_replacements_to_fail"] == expected


def test_replacement_diagnostic_requires_a_combined_decision():
    report = task_report([("task_failed", "task_passed")] * 40)
    for plan in (analysis_plan(), analysis_plan(schema_version=2, minimum_population_gain=".01")):
        assert "minimum_task_replacements_to_fail" not in target.analyze(report, plan)


def shared_snapshot_report(fixed_wins, rows, snapshots):
    # The first 18 tasks match across all three conditions.
    fixed = [(True, False, False)] * fixed_wins + [(False, False, False)] * (18 - fixed_wins)
    report = three_arm_report(fixed + rows)
    for i, task in enumerate(report["tasks"]):
        candidate, first, second = ("a", "a", "a") if i < 18 else snapshots[i - 18]
        for attempt, snapshot in zip(task["attempts"], (first, candidate, second), strict=True):
            attempt["provider_model_snapshot"] = snapshot
        task["attempts"].reverse()
    return report


@pytest.mark.parametrize("passed, wins, label", [(False, 8, "never"), (True, 9, "always")])
def test_pairwise_uncertainty_can_hide_a_fixed_joint_decision(passed, wins, label):
    plan = analysis_plan(
        schema_version=3,
        second_baseline="karpathy",
        minimum_population_gain=".01",
        minimum_observed_gain=".45",
        family_alpha=".4",
    )
    report = shared_snapshot_report(wins, [(passed, passed, passed)] * 2, [("a", "a", "b"), ("a", None, "a")])
    result = target.analyze(report, plan)
    assert result["joint_snapshot_sensitivity"]["combined_decision_stability"] == label
    assert result["joint_snapshot_sensitivity"]["variable_candidate_tasks"] == 0
    for pair in result["comparisons"]:
        assert pair["snapshot_sensitivity"]["combined_decision_stability"] == "sometimes"
        assert pair["snapshot_sensitivity"]["fixed_candidate_passes"] == int(passed)
        assert pair["snapshot_sensitivity"]["fixed_candidate_failures"] == int(not passed)


@pytest.mark.parametrize("alternative", ["greater", "two-sided"])
@pytest.mark.parametrize("wins", [4, 8, 9, 14])
def test_joint_stability_matches_every_consistent_assignment(alternative, wins):
    plan = analysis_plan(
        schema_version=3,
        second_baseline="karpathy",
        minimum_population_gain=".01",
        minimum_observed_gain=".45",
        family_alpha=".4",
        alternative=alternative,
    )
    snapshots = [("a", "a", None), ("a", "b", "a"), (None, "a", "a")]
    rows = [(False, True, False), (True, True, False), (True, False, True)]
    result = target.analyze(shared_snapshot_report(wins, rows, snapshots), plan)
    # First task fixes candidate and default. Second fixes candidate and
    # Karpathy. Third has no matched candidate and permits all eight triples.
    decisions = set()
    for a, b, c, d, e in itertools.product((False, True), repeat=5):
        changed = [(False, True, a), (True, b, False), (c, d, e)]
        report = shared_snapshot_report(wins, changed, [("x", "x", "x")] * 3)
        decisions.add(target.analyze(report, plan)["both_favorable_and_margin"])
    expected = "sometimes" if len(decisions) == 2 else "always" if True in decisions else "never"
    assert result["joint_snapshot_sensitivity"] == {
        "variable_candidate_tasks": 1,
        "combined_decision_stability": expected,
    }


@pytest.mark.parametrize("passed, wins", [(True, 6), (False, 7)])
def test_fixed_candidate_still_allows_tie_at_decision_boundary(passed, wins):
    plan = analysis_plan(
        schema_version=3,
        second_baseline="karpathy",
        minimum_population_gain=".01",
        minimum_observed_gain="0",
        family_alpha=".3",
    )
    # Six wins and no losses fall short. Seven wins pass, but adding a
    # loss breaks that decision. The variable control can tie in both cases.
    rows = [(passed, False, not passed), (True, False, True)]
    result = target.analyze(shared_snapshot_report(wins, rows, [("a", "a", "b"), ("a", "a", "a")]), plan)
    assert result["both_favorable_and_margin"] is passed
    assert result["joint_snapshot_sensitivity"] == {
        "variable_candidate_tasks": 0,
        "combined_decision_stability": "sometimes",
    }


def test_joint_stability_requires_two_baselines_and_both_thresholds():
    report = three_arm_report([(True, False, False)] * 40)
    for plan in (
        analysis_plan(schema_version=2, second_baseline="karpathy", minimum_population_gain=".05"),
        analysis_plan(schema_version=3, minimum_population_gain=".05", minimum_observed_gain=".2"),
    ):
        assert "joint_snapshot_sensitivity" not in target.analyze(report, plan)


def test_large_paired_report_preserves_tiny_probabilities_and_rejects_reuse():
    report = task_report([("task_failed", "task_passed")] * 5000)
    result = json.loads(json.dumps(target.analyze(report, analysis_plan())))
    assert result["tasks"] == 5000
    assert Fraction(**result["exact_conditional_p_value"]) == Fraction(1, 2**5000)
    assert Fraction(**result["bonferroni_adjusted_p_value"]) == Fraction(1, 2**4999)
    assert not result["quality_superiority_established"]
    report["tasks"][-1]["task_id"] = "0"
    with pytest.raises(ValueError, match="unique"):
        target.analyze(report, analysis_plan())


def test_large_paired_limits_are_consistent():
    with pytest.raises(ValueError, match="verified tasks"):
        target.analyze(task_report([("task_failed", "task_passed")] * 5001), analysis_plan())
    with pytest.raises(ValueError):
        target.exact_p_value(2501, 2500, "greater")
    with pytest.raises(ValueError):
        target.paired_difference_interval(1, 1, 5001, Fraction(1, 20), 1)


def test_large_paired_interval_matches_independent_beta_quantiles():
    # scipy.stats.beta.isf(1/320, k+1, 5000-k), rounded outward on the 32-bit grid.
    lower, upper = target.paired_difference_interval(2500, 1177, 5000, Fraction(1, 20), 4)
    assert lower == 1 - Fraction(2230920298 + 1083120170, 2**32)
    assert upper == Fraction(2230920298 + 3353580180, 2**32) - 1
