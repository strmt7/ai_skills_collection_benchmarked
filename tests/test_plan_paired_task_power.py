"""Independent numerical checks for prospective paired-task power."""

from __future__ import annotations

import itertools
import json
import math
from decimal import Decimal
from fractions import Fraction

import pytest
from _paired_interval import INTERVAL_GRID, _binomial_cdf_at_most, binomial_upper
from analyze_paired_task_outcomes import exact_p_value, paired_difference_interval
from plan_paired_task_power import (
    _binomial_row,
    _margin_limits,
    _margin_probability,
    binomial_probability,
    critical_tail,
    main,
    power,
)


def enumerate_task_pairs(
    tasks: int, candidate: Fraction, baseline: Fraction, alpha: Fraction, alternative: str = "two-sided"
) -> Fraction:
    """Enumerate every three-state task sequence and its exact null tail."""
    probabilities = {1: candidate, -1: baseline, 0: 1 - candidate - baseline}
    result = Fraction()
    for outcomes in itertools.product((-1, 0, 1), repeat=tasks):
        wins = outcomes.count(1)
        losses = outcomes.count(-1)
        discordant = wins + losses
        if not discordant:
            continue
        if alternative == "greater":
            p_value = Fraction(sum(math.comb(discordant, k) for k in range(wins, discordant + 1)), 2**discordant)
        else:
            smaller = min(wins, losses)
            p_value = Fraction(2 * sum(math.comb(discordant, k) for k in range(smaller + 1)), 2**discordant)
        if p_value <= alpha:
            result += math.prod(probabilities[outcome] for outcome in outcomes)
    return result


@pytest.mark.parametrize("candidate,baseline", [("0.4", "0.1"), ("0.25", "0.25"), ("1", "0")])
@pytest.mark.parametrize("tasks", [4, 5, 6, 7])
def test_small_sample_matches_explicit_sequence_enumeration(tasks: int, candidate: str, baseline: str) -> None:
    alpha = Fraction(1, 8)
    expected = enumerate_task_pairs(tasks, Fraction(candidate), Fraction(baseline), alpha)
    assert power(tasks, Decimal(candidate), Decimal(baseline), alpha) == pytest.approx(float(expected), abs=1e-13)


def test_exact_boundary_and_null_case() -> None:
    assert critical_tail(6, Fraction(1, 32)) == 0
    assert critical_tail(6, Fraction(1, 33)) == -1
    assert power(6, Decimal("0.5"), Decimal("0.5"), Fraction(1, 32)) == pytest.approx(1 / 32)
    assert power(100, Decimal(0), Decimal(0), Fraction(1, 20)) == 0
    assert power(6, Decimal(1), Decimal(0), Fraction(1, 32)) == pytest.approx(1)


def test_direction_symmetry_and_bonferroni() -> None:
    a, b = Decimal("0.35"), Decimal("0.1")
    unadjusted = power(40, a, b, Fraction(1, 20))
    assert power(40, b, a, Fraction(1, 20)) == pytest.approx(unadjusted)
    assert power(40, a, b, Fraction(1, 40)) <= unadjusted


@pytest.mark.parametrize("alpha", [Fraction(1, 8), Fraction(3, 4)])
@pytest.mark.parametrize("candidate,baseline", [("0.4", "0.1"), ("0.1", "0.4"), ("0.25", "0.25"), ("1", "0")])
@pytest.mark.parametrize("tasks", [1, 4, 6])
def test_directional_power_matches_independent_sequence_enumeration(
    tasks: int, candidate: str, baseline: str, alpha: Fraction
) -> None:
    expected = enumerate_task_pairs(tasks, Fraction(candidate), Fraction(baseline), alpha, "greater")
    actual = power(tasks, Decimal(candidate), Decimal(baseline), alpha, "greater")
    assert actual == pytest.approx(float(expected), abs=1e-13)


def test_directional_power_distinguishes_the_reversed_effect() -> None:
    higher = power(40, Decimal("0.35"), Decimal("0.1"), Fraction(1, 20), "greater")
    lower = power(40, Decimal("0.1"), Decimal("0.35"), Fraction(1, 20), "greater")
    assert higher > lower


@pytest.mark.parametrize("alternative", ["greater", "two-sided"])
@pytest.mark.parametrize("alpha", [Fraction(1, 20), Fraction(3, 4)])
def test_power_rejection_regions_match_the_paired_analyzer(alternative: str, alpha: Fraction) -> None:
    for n in range(1, 21):
        cutoff = critical_tail(n, alpha, alternative)
        for wins in range(n + 1):
            rejected = wins >= n - cutoff or (alternative == "two-sided" and wins <= cutoff)
            assert rejected == (exact_p_value(wins, n - wins, alternative) <= alpha)


@pytest.mark.parametrize("alternative", ["greater", "two-sided"])
@pytest.mark.parametrize("n,losses", [(8, 0), (19, 7), (1000, 459), (1000, 499)])
def test_tail_includes_exact_boundary_but_excludes_its_predecessor(alternative, n, losses):
    outcomes = sum(math.comb(n, k) for k in range(losses + 1))
    multiplier = 2 if alternative == "two-sided" else 1
    boundary = Fraction(multiplier * outcomes, 2**n)
    assert critical_tail(n, boundary, alternative) == losses
    assert critical_tail(n, boundary - Fraction(1, 2 ** (n + 1)), alternative) == losses - 1


def test_one_sided_tail_can_track_the_last_excluded_outcome():
    assert critical_tail(1000, 1 - Fraction(1, 2**1000), "greater") == 999


def test_directional_cli_matches_its_analysis_choice(capsys: pytest.CaptureFixture[str]) -> None:
    args = ["--tasks", "20", "--candidate-only", "0.3", "--baseline-only", "0.1", "--alternative", "greater"]
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["alternative"] == "greater"
    assert result["power"] == power(20, Decimal("0.3"), Decimal("0.1"), Fraction(1, 20), "greater")
    assert "greater" in result["method"]


@pytest.mark.parametrize(
    "tasks,candidate,baseline,alpha,expected",
    [
        (20, "0.3", "0.1", "0.05", 0.17370558536171574),
        (40, "0.45", "0.15", "0.05", 0.636285176962004),
        (50, "0.1", "0.3", "0.025", 0.4245057211283559),
        (80, "0.2", "0.2", "0.05", 0.03137762475818667),
    ],
)
def test_scipy_reference_values(tasks: int, candidate: str, baseline: str, alpha: str, expected: float) -> None:
    assert power(tasks, Decimal(candidate), Decimal(baseline), Fraction(alpha)) == pytest.approx(expected, abs=1e-12)


@pytest.mark.parametrize(
    "tasks,candidate,baseline,alpha,expected",
    [
        (20, "0.3", "0.1", "0.05", 0.26254610703540504),
        (40, "0.45", "0.15", "0.025", 0.636284118268727),
        (50, "0.1", "0.3", "0.05", 1.51732752592772e-05),
        (80, "0.2", "0.2", "0.05", 0.03599404426915759),
    ],
)
def test_directional_scipy_reference_values(
    tasks: int, candidate: str, baseline: str, alpha: str, expected: float
) -> None:
    # Independently enumerate conditional outcomes using scipy.stats.binomtest and binom.pmf (SciPy 1.18.1).
    assert power(tasks, Decimal(candidate), Decimal(baseline), Fraction(alpha), "greater") == pytest.approx(
        expected, abs=1e-12
    )


def test_cli_reports_assumptions_and_exact_threshold(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--tasks", "50", "--candidate-only", "0.3", "--baseline-only", "0.1", "--comparisons", "2"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["independent_scored_task_pairs"] == 50
    assert result["assumed_pass_rate_difference"] == {"numerator": 1, "denominator": 5}
    assert result["per_comparison_alpha"] == {"numerator": 1, "denominator": 40}
    assert 0 < result["power"] < 1
    assert any("unscored" in note for note in result["limitations"])


@pytest.mark.parametrize(
    "arguments",
    [
        ["--tasks", "5001", "--candidate-only", "0.3", "--baseline-only", "0.1"],
        ["--tasks", "0", "--candidate-only", "0.3", "--baseline-only", "0.1"],
        ["--tasks", "1", "--candidate-only", "0.9", "--baseline-only", "0.2"],
        [
            "--tasks",
            "1",
            "--candidate-only",
            "0.9999999999999999999999999999",
            "--baseline-only",
            "0.0000000000000000000000000002",
        ],
        ["--tasks", "1", "--candidate-only", "NaN", "--baseline-only", "0.2"],
        ["--tasks", "1", "--candidate-only", "1e-101", "--baseline-only", "0.2"],
        ["--tasks", "1", "--candidate-only", "0.1", "--baseline-only", "0.2", "--alpha", "0"],
        ["--tasks", "1", "--candidate-only", "0.1", "--baseline-only", "0.2", "--comparisons", "0"],
    ],
)
def test_invalid_arguments_fail(arguments: list[str]) -> None:
    with pytest.raises(SystemExit) as error:
        main(arguments)
    assert error.value.code == 2


@pytest.mark.parametrize(
    "discordant,alpha", [(-1, Fraction(1, 20)), (True, Fraction(1, 20)), (6, Fraction(0)), (6, Fraction(1))]
)
def test_direct_critical_tail_rejects_invalid_domains(discordant, alpha):
    with pytest.raises(ValueError):
        critical_tail(discordant, alpha)


@pytest.mark.parametrize(
    "n,k,p", [(-1, 0, 0.0), (3, -1, 0.0), (3, 4, 1.0), (3, 1, float("nan")), (3, 1, -0.1), (3, 1, 1.1)]
)
def test_direct_binomial_probability_rejects_invalid_domains(n, k, p):
    with pytest.raises(ValueError):
        binomial_probability(n, k, p)


@pytest.mark.parametrize(
    "tasks,candidate,baseline,alpha",
    [
        (-1, "0.3", "0.1", Fraction(1, 20)),
        (True, "0.3", "0.1", Fraction(1, 20)),
        (6, "-0.1", "0.2", Fraction(1, 20)),
        (6, "0.3", "NaN", Fraction(1, 20)),
        (6, "0.8", "0.3", Fraction(1, 20)),
        (6, "0", "0", Fraction(0)),
        (6, "0.3", "0.1", Fraction(1)),
        (6, "1e-101", "0.1", Fraction(1, 20)),
    ],
)
def test_direct_power_rejects_invalid_assumptions(tasks, candidate, baseline, alpha):
    with pytest.raises(ValueError):
        power(tasks, Decimal(candidate), Decimal(baseline), alpha)


def test_direct_zero_and_degenerate_distributions_remain_valid():
    assert power(0, Decimal("0.3"), Decimal("0.1"), Fraction(1, 20)) == 0
    assert binomial_probability(0, 0, 0.5) == 1
    assert binomial_probability(4, 0, 0.0) == 1
    assert binomial_probability(4, 4, 1.0) == 1


@pytest.mark.parametrize("alternative", ["greater", "two-sided"])
@pytest.mark.parametrize("gain", ["0", "0.5", "0.500000000000000000000000000001", "1"])
def test_favorable_outcomes_match_independent_sequences(capsys, alternative, gain):
    args = ["--tasks", "8", "--candidate-only", "0.4", "--baseline-only", "0.1", "--alpha", "0.25"]
    assert main([*args, "--alternative", alternative, "--minimum-observed-gain", gain]) == 0
    result = json.loads(capsys.readouterr().out)
    favorable = 0
    for sequence in itertools.product((-1, 0, 1), repeat=8):
        wins, losses = sequence.count(1), sequence.count(-1)
        if wins <= losses or Fraction(wins - losses, 8) < Fraction(gain):
            continue
        n = wins + losses
        tail = Fraction(sum(math.comb(n, k) for k in range(wins, n + 1)), 2**n)
        if tail * (2 if alternative == "two-sided" else 1) <= Fraction(1, 4):
            favorable += 4**wins * 5 ** sequence.count(0)
    assert result["favorable_probability"] == pytest.approx(favorable / 10**8, abs=1e-14)
    assert result["power"] == power(8, Decimal("0.4"), Decimal("0.1"), Fraction(1, 4), alternative)


def test_high_two_sided_power_can_be_entirely_a_regression(capsys):
    args = ["--tasks", "12", "--candidate-only", "0", "--baseline-only", "1"]
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["power"] == 1 and result["favorable_probability"] == 0
    assert "both_favorable_bounds" not in result


def test_shared_passes_can_determine_both_decisions(capsys):
    args = "--tasks 7 --comparisons 2 --candidate-only .5 --baseline-only .1 --second-baseline .5 .4"
    assert main((args + " --candidate-pass-rate .5").split()) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["both_favorable_bounds"] == {"lower": 0, "upper": pytest.approx(1 / 128)}
    # Both decisions require exactly seven candidate passes, each of which defeats both controls.
    shared = result["shared_candidate"]
    assert shared["assumed_pass_rate"] == "0.5"
    assert shared["both_favorable_bounds"] == pytest.approx({"lower": 1 / 128, "upper": 1 / 128})


@pytest.mark.parametrize("rate", ["0", "1"])
def test_deterministic_candidate_preserves_original_bounds(rate, capsys):
    args = f"--tasks 12 --comparisons 2 --candidate-only {rate} --baseline-only 0 --second-baseline 0 0"
    assert main((args + f" --candidate-pass-rate {rate}").split()) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["shared_candidate"]["both_favorable_bounds"] == result["both_favorable_bounds"]


@pytest.mark.parametrize("extra", ["", "--second-baseline .6 .1", "--second-baseline .1 .6"])
def test_candidate_rate_must_fit_both_controls(extra, capsys):
    args = "--tasks 7 --comparisons 2 --candidate-only .2 --baseline-only .1 --candidate-pass-rate .5"
    with pytest.raises(SystemExit):
        main((args + " " + extra).split())
    assert "--candidate-pass-rate" in capsys.readouterr().err


@pytest.mark.parametrize("direction", ["two-sided", "greater"])
def test_shared_bounds_against_exact_four_state_task_counts(direction, capsys):
    # First control always disagrees with the candidate. Given the candidate
    # pass count its decision is fixed, so the two conditional bounds coincide.
    args = (
        "--tasks 20 --comparisons 2 --alpha .4 --candidate-only .75 --baseline-only .25 "
        "--second-baseline .5 .125 --candidate-pass-rate .75 --minimum-observed-gain .5 "
        f"--minimum-population-gain .1 --alternative {direction}"
    )
    assert main(args.split()) == 0
    report = json.loads(capsys.readouterr().out)
    decisions = {}
    for wins in range(21):
        for losses in range(21 - wins):
            lower, _ = paired_difference_interval(wins, losses, 20, Fraction(2, 5), 2)
            reject = wins - losses >= 10 and exact_p_value(wins, losses, direction) <= Fraction(1, 5)
            margin = lower > Fraction(1, 10)
            decisions[wins, losses] = (reject, margin, reject and margin)

    totals = [0, 0, 0]
    for passed in range(21):
        failed = 20 - passed
        first = decisions[passed, failed]
        for wins in range(passed + 1):
            for losses in range(failed + 1):
                # Weights out of eight for pass/win, pass/tie, fail/loss, fail/tie are 4, 2, 1, 1.
                ways = math.comb(20, passed) * math.comb(passed, wins) * math.comb(failed, losses)
                for i, decision in enumerate(decisions[wins, losses]):
                    if first[i] and decision:
                        totals[i] += ways * 4**wins * 2 ** (passed - wins)
    keys = ("both_favorable_bounds", "both_margin_probability_bounds", "both_favorable_and_margin_bounds")
    for key, count in zip(keys, totals, strict=True):
        probability = count / 8**20
        assert report["shared_candidate"][key] == pytest.approx({"lower": probability, "upper": probability}, abs=1e-14)
        assert report[key]["lower"] <= probability <= report[key]["upper"]


def test_joint_bounds_allow_shared_tasks_and_distinct_baselines(capsys):
    args = ["--tasks", "7", "--comparisons", "2", "--candidate-only", "0.95", "--baseline-only", "0"]
    assert main([*args, "--second-baseline", "0.97", "0.02"]) == 0
    result = json.loads(capsys.readouterr().out)
    # At seven tasks with alpha 0.025 only seven wins qualify.
    first, second = 0.95**7, 0.97**7
    assert result["favorable_probability"] == pytest.approx(first)
    assert result["second_baseline"]["favorable_probability"] == pytest.approx(second)
    assert result["both_favorable_bounds"] == pytest.approx({"lower": first + second - 1, "upper": first})


def test_joint_bounds_apply_the_same_gain_and_direction_to_each_comparison(capsys):
    args = [
        "--tasks",
        "10",
        "--comparisons",
        "2",
        "--candidate-only",
        "0.5",
        "--baseline-only",
        "0.1",
        "--second-baseline",
        "0.6",
        "0.2",
        "--alternative",
        "greater",
        "--minimum-observed-gain",
        "0.91",
    ]
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["minimum_net_wins"] == 10
    assert result["favorable_probability"] == pytest.approx(0.5**10)
    second = result["second_baseline"]
    assert second["favorable_probability"] == pytest.approx(0.6**10)
    assert second["power"] == power(10, Decimal("0.6"), Decimal("0.2"), Fraction(1, 40), "greater")
    assert result["both_favorable_bounds"] == pytest.approx({"lower": 0.0, "upper": 0.5**10})


def test_comparison_count_alone_does_not_invent_another_baseline(capsys):
    assert main(["--tasks", "12", "--comparisons", "2", "--candidate-only", "0.2", "--baseline-only", "0.1"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert "second_baseline" not in result and "both_favorable_bounds" not in result
    assert 0 < result["favorable_probability"] < result["power"]


@pytest.mark.parametrize(
    "extra",
    [
        ["--minimum-observed-gain", "1.01"],
        ["--second-baseline", "0.2", "0.1"],
        ["--comparisons", "2", "--second-baseline", "0.3", "0.8"],
        ["--comparisons", "2", "--second-baseline", "0.1", "0.8"],
    ],
)
def test_reject_inconsistent_joint_scenarios(extra):
    with pytest.raises(SystemExit) as exc:
        main(["--tasks", "8", "--candidate-only", "0.3", "--baseline-only", "0.2", *extra])
    assert exc.value.code == 2


def test_population_margin_matches_exact_outcome_counts():
    n, alpha, margin = 10, Fraction(1, 5), Fraction(1, 10)
    limits = _margin_limits(n, alpha / 2, margin)
    expected = Fraction()
    for wins in range(n + 1):
        for losses in range(n - wins + 1):
            lower, _ = paired_difference_interval(wins, losses, n, alpha, 2)
            assert (losses <= limits[wins]) == (lower > margin)
            if lower > margin:
                orders = math.comb(n, wins) * math.comb(n - wins, losses)
                expected += Fraction(orders * 2**wins, 4**n)
    assert 0 < expected < 1
    assert _margin_probability(limits, Fraction(1, 2), Fraction(1, 4)) == pytest.approx(float(expected))


def test_margin_uses_strict_exact_boundary_and_accounts_for_ties():
    alpha = Fraction(1, 20)
    boundary, _ = paired_difference_interval(20, 0, 20, alpha, 1)
    assert boundary > 0
    for shift in (-1, 0, 1):
        limits = _margin_limits(20, alpha, boundary + Fraction(shift, 10**60))
        assert _margin_probability(limits, Fraction(1), Fraction(0)) == int(shift < 0)
        assert _margin_probability(limits, Fraction(0), Fraction(0)) == 0
        assert _margin_probability(limits, Fraction(0), Fraction(1)) == 0


def test_inaccurate_endpoint_proposals_cannot_change_exact_bounds():
    for tail in (Fraction(1, 40), Fraction(1, 10**101)):
        for k in (0, 1, 7, 13, 14):
            exact = binomial_upper(k, 14, tail)
            point = int(exact * INTERVAL_GRID)
            for hint in (0, 1, point - 1, point, point + 1, INTERVAL_GRID):
                assert binomial_upper(k, 14, tail, proposal=hint) == exact


def test_two_margin_probabilities_match_independent_multinomial_reference(capsys):
    # SciPy beta.isf on the same outward grid, summed over all 861 win/loss pairs with multinomial.pmf.
    args = [
        "--tasks",
        "40",
        "--comparisons",
        "2",
        "--candidate-only",
        ".2",
        "--baseline-only",
        ".1",
        "--second-baseline",
        ".3",
        ".2",
    ]
    assert main(args) == 0
    previous = json.loads(capsys.readouterr().out)
    assert "both_margin_probability_bounds" not in previous
    assert main([*args, "--minimum-population-gain", "0.05"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report.pop("minimum_population_gain") == "0.05"
    first = report.pop("lower_bound_exceeds_margin_probability")
    second = report["second_baseline"].pop("lower_bound_exceeds_margin_probability")
    assert first == pytest.approx(0.0009007150124868481, abs=1e-14)
    assert second == pytest.approx(0.0021807830695245753, abs=1e-14)
    assert report.pop("both_margin_probability_bounds") == {"lower": 0.0, "upper": min(first, second)}
    assert report.pop("favorable_and_margin_probability") == first
    assert report["second_baseline"].pop("favorable_and_margin_probability") == second
    assert report.pop("both_favorable_and_margin_bounds") == {"lower": 0.0, "upper": min(first, second)}
    assert report == previous


@pytest.mark.parametrize("direction", ["greater", "two-sided"])
def test_combined_criteria_use_same_outcomes_for_each_control(capsys, direction):
    n, alpha = 20, Fraction(2, 5)
    args = [
        "--tasks",
        "20",
        "--comparisons",
        "2",
        "--alpha",
        ".4",
        "--alternative",
        direction,
        "--candidate-only",
        ".5",
        "--baseline-only",
        ".25",
        "--second-baseline",
        ".75",
        ".125",
        "--minimum-observed-gain",
        ".50",
        "--minimum-population-gain",
        ".1",
    ]
    assert main(args) == 0
    report = json.loads(capsys.readouterr().out)
    expected = []
    for row, weights in [(report, (2, 1, 1)), (report["second_baseline"], (6, 1, 1))]:
        total = 0
        for wins in range(n + 1):
            for losses in range(n - wins + 1):
                lower, _ = paired_difference_interval(wins, losses, n, alpha, 2)
                if (
                    wins - losses >= 10
                    and exact_p_value(wins, losses, direction) <= alpha / 2
                    and lower > Fraction(1, 10)
                ):
                    orders = math.comb(n, wins) * math.comb(n - wins, losses)
                    total += orders * weights[0] ** wins * weights[1] ** losses * weights[2] ** (n - wins - losses)
        expected.append(total / sum(weights) ** n)
        assert row["favorable_and_margin_probability"] == pytest.approx(expected[-1], abs=1e-14)
        # 9 wins and no losses clear only the margin. 15 wins and 5 losses clear only the observed rule.
        assert 0 < expected[-1] < min(row["lower_bound_exceeds_margin_probability"], row["favorable_probability"])
    assert report["both_favorable_and_margin_bounds"] == pytest.approx(
        {"lower": max(0, sum(expected) - 1), "upper": min(expected)}, abs=1e-14
    )


def test_margin_probability_without_ties_matches_binomial_sum():
    limits = _margin_limits(40, Fraction(1, 40), Fraction(1, 20))
    # All tasks discordant makes wins alone binomial. No ties are possible.
    expected = sum(math.comb(40, k) for k in range(41) if 40 - k <= limits[k]) / 2**40
    assert _margin_probability(limits, Fraction(1, 2), Fraction(1, 2)) == pytest.approx(expected)


@pytest.mark.parametrize("bad", ["0", "1", "nan", "-.01", "1e-101"])
def test_invalid_population_margin_is_refused(bad):
    with pytest.raises(SystemExit) as exc:
        main(["--tasks", "20", "--candidate-only", ".4", "--baseline-only", ".2", "--minimum-population-gain", bad])
    assert exc.value.code == 2


def test_power_reuses_one_log_probability_per_distribution(monkeypatch):
    original = math.log
    calls = []

    def observed(value):
        calls.append(value)
        return original(value)

    monkeypatch.setattr(math, "log", observed)
    result = power(80, Decimal("0.3"), Decimal("0.1"), Fraction(1, 20))
    assert 0 < result < 1
    assert len(calls) <= 81


@pytest.mark.parametrize("numerator,denominator", [(1, 2), (1, 100), (9, 10), (997, 1000)])
def test_large_distributions_match_exact_counts(numerator: int, denominator: int) -> None:
    tasks = 1000
    observed = _binomial_row(tasks, Fraction(numerator, denominator))
    total = denominator**tasks
    expected = [
        (math.comb(tasks, k) * numerator**k * (denominator - numerator) ** (tasks - k)) / total
        for k in range(tasks + 1)
    ]
    assert math.fsum(abs(a - b) for a, b in zip(observed, expected, strict=True)) < 2e-15


def test_rare_complement_survives_rounding_to_one() -> None:
    p = Fraction(10**30 - 1, 10**30)
    assert float(p) == 1
    assert _binomial_row(1000, p)[999] == pytest.approx(float(1000 * p**999 * (1 - p)), rel=1e-14, abs=0)


def test_large_one_directional_scenario_preserves_probability_mass() -> None:
    # With no losses, six or more wins reject at two-sided alpha .05.
    expected = 1 - sum(math.comb(1000, k) for k in range(6)) / 2**1000
    assert power(1000, Decimal("0.5"), Decimal(0), Fraction(1, 20)) == pytest.approx(expected, abs=1e-15)


@pytest.mark.parametrize("direction", ["greater", "two-sided"])
@pytest.mark.parametrize("margin", [None, "0.05"])
def test_decision_table_matches_every_analyzer_outcome(capsys, direction, margin):
    n = 20
    args = [
        "--tasks",
        "20",
        "--comparisons",
        "2",
        "--candidate-only",
        "0.20",
        "--baseline-only",
        "0.10",
        "--minimum-observed-gain",
        "0.21",
        "--alternative",
        direction,
    ]
    if margin:
        args.extend(["--minimum-population-gain", margin])
    assert main(args) == 0
    original = json.loads(capsys.readouterr().out)
    assert main([*args, "--decision-table"]) == 0
    report = json.loads(capsys.readouterr().out)
    table = report.pop("decision_table")
    assert report == original
    thresholds = table["minimum_candidate_only_by_baseline_only"]
    assert len(thresholds) == n + 1
    possible = []
    for losses, threshold in enumerate(thresholds):
        for wins in range(n - losses + 1):
            qualifies = wins - losses >= 5 and exact_p_value(wins, losses, direction) <= Fraction(1, 40)
            if margin:
                lower, _ = paired_difference_interval(wins, losses, n, Fraction(1, 20), 2)
                qualifies = qualifies and lower > Fraction(margin)
            assert (threshold is not None and wins >= threshold) == qualifies
            if qualifies:
                possible.append(n - wins)
    assert table["maximum_baseline_passes"] == max(possible)


def test_decision_table_distinguishes_impossibility_from_zero_probability(capsys):
    args = ["--candidate-only", "0", "--baseline-only", "0", "--comparisons", "2", "--decision-table"]
    for n, threshold in [(6, None), (7, 7)]:
        assert main([*args, "--tasks", str(n)]) == 0
        result = json.loads(capsys.readouterr().out)
        assert result["favorable_probability"] == 0
        table = result["decision_table"]
        assert table["minimum_candidate_only_by_baseline_only"] == [threshold] + [None] * n
        assert table["maximum_baseline_passes"] == (None if n == 6 else 0)


def test_large_paired_plan_at_supported_limit(capsys):
    args = "--tasks 5000 --candidate-only .5 --baseline-only .5 --comparisons 4 --decision-table"
    assert main(args.split()) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["independent_scored_task_pairs"] == 5000
    thresholds = report["decision_table"]["minimum_candidate_only_by_baseline_only"]
    assert len(thresholds) == 5001
    assert thresholds[0] == 8 and thresholds[-1] is None
    # Complete discordance. Independent lower-tail check with SciPy 1.18.1 binom.ppf and binom.cdf.
    assert critical_tail(5000, Fraction(1, 80)) == 2411
    expected = 0.006150707903156143
    assert report["favorable_probability"] == pytest.approx(expected, rel=1e-12)
    assert report["power"] == pytest.approx(2 * expected, rel=1e-12)


def test_large_paired_plan_with_ties_and_a_population_margin(capsys):
    # Independent integration over discordant counts and wins with SciPy 1.18.1.
    args = (
        "--tasks 1103 --candidate-only .15 --baseline-only .05 --comparisons 6 "
        "--minimum-observed-gain .05 --minimum-population-gain .05"
    )
    assert main(args.split()) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["favorable_probability"] == pytest.approx(0.9999327783767676, abs=1e-12)
    assert report["favorable_and_margin_probability"] == pytest.approx(0.4691021388869936, abs=1e-12)


@pytest.mark.parametrize("n", [63, 64, 127])
def test_tail_comparison_matches_integer_expansion_on_both_sides_of_the_mode(n):
    for p in (1, INTERVAL_GRID // 3, INTERVAL_GRID // 2, INTERVAL_GRID - 1):
        prefix = 0
        for k in range(n):
            prefix += math.comb(n, k) * p**k * (INTERVAL_GRID - p) ** (n - k)
            for tail in (Fraction(1, 10**80), Fraction(1, 320), Fraction(2, 3)):
                expected = prefix * tail.denominator <= INTERVAL_GRID**n * tail.numerator
                assert _binomial_cdf_at_most(n, k, p, tail) == expected


@pytest.mark.parametrize("numerator", [1, 2**30, 2**31, 2**32 - 1])
def test_tail_comparison_retains_exact_equality(numerator):
    n, k = 72, 31
    p = Fraction(numerator, INTERVAL_GRID)
    cdf = sum((math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1)), Fraction(0))
    epsilon = Fraction(1, 2 * INTERVAL_GRID**n)
    assert _binomial_cdf_at_most(n, k, numerator, cdf)
    assert _binomial_cdf_at_most(n, k, numerator, cdf + epsilon)
    assert not _binomial_cdf_at_most(n, k, numerator, cdf - epsilon)
