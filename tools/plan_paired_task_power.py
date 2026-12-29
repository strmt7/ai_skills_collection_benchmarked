"""Prospective power for an exact paired binary test on independent tasks.

This tool models one scored comparison per independently sampled task. It does
not analyze recorded trials or turn repeated attempts into independent tasks.
"""

from __future__ import annotations

import argparse
import json
import math
from bisect import bisect_left
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from itertools import accumulate

from _paired_interval import MAX_PAIRED_TASKS, binomial_upper


def _decimal_probability_error(value: object) -> str | None:
    if not isinstance(value, Decimal) or not value.is_finite() or not 0 <= value <= 1:
        return "must be a finite probability between 0 and 1"
    exponent = value.as_tuple().exponent
    if len(value.as_tuple().digits) > 100 or not isinstance(exponent, int) or not -100 <= exponent <= 100:
        return "probability precision and exponent must be within 100 decimal places"
    return None


def probability(value: str) -> Decimal:
    """Parse a command-line probability without decimal rounding.

    Parameters
    ----------
    value : str
        Decimal text representing a probability from zero through one.

    Returns
    -------
    decimal.Decimal
        An exact finite decimal with supported precision and exponent.

    Raises
    ------
    argparse.ArgumentTypeError
        If the input is invalid, outside the interval or exceeds the supported precision.
    """
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError("must be a finite probability between 0 and 1") from exc
    if error := _decimal_probability_error(result):
        raise argparse.ArgumentTypeError(error)
    return result


def _validate_alpha(alpha: Fraction) -> None:
    if not isinstance(alpha, Fraction) or not 0 < alpha < 1:
        raise ValueError("alpha must be a Fraction strictly between zero and one")


def _validate_decimal_probability(value: Decimal, name: str) -> None:
    if error := _decimal_probability_error(value):
        raise ValueError(f"{name}: {error}")


def critical_tail(discordant: int, alpha: Fraction, alternative: str = "two-sided") -> int:
    """Find the largest loss count rejected in the candidate-favoring tail.

    Parameters
    ----------
    discordant : int
        Nonnegative count of discordant task pairs.
    alpha : fractions.Fraction
        Per-comparison significance threshold strictly between zero and one.
    alternative : str, optional
        Either greater for the candidate-favoring tail or two-sided.

    Returns
    -------
    int
        The last rejected loss count, or minus one when the tail has no rejection.

    Raises
    ------
    ValueError
        If the task count, alpha or alternative is unsupported.
    """
    if type(discordant) is not int or discordant < 0:
        raise ValueError("discordant must be a nonnegative integer")
    _validate_alpha(alpha)
    if alternative not in {"greater", "two-sided"}:
        raise ValueError("Unsupported alternative")
    return _critical_tails(discordant, alpha, alternative)[-1]


def _critical_tails(tasks: int, alpha: Fraction, alternative: str) -> list[int]:
    """Track the first excluded loss count across successive fair binomials."""
    denominator = alpha.denominator * (2 if alternative == "two-sided" else 1)
    cutoffs = [-1]
    # In row n, below counts outcomes with fewer than k losses and at_k counts exactly k.
    k, below, at_k = 0, 0, 1
    for n in range(1, tasks + 1):
        # Pascal's rule moves the previous row's k-1 outcomes across the boundary.
        crossing = at_k * k // (n - k)
        below = 2 * below - crossing
        at_k += crossing
        # Adding one binary trial can move a quantile by at most one.
        if (below + at_k) * denominator <= alpha.numerator << n:
            below += at_k
            at_k = at_k * (n - k) // (k + 1)
            k += 1
        cutoffs.append(k - 1)
    return cutoffs


def binomial_probability(n: int, k: int, p: float) -> float:
    """Compute the probability of one binomial outcome.

    Parameters
    ----------
    n : int
        Nonnegative number of independent trials.
    k : int
        Number of successes, from zero through n.
    p : float
        Per-trial success probability from zero through one.

    Returns
    -------
    float
        The probability of exactly k successes, evaluated in floating point.

    Raises
    ------
    ValueError
        If the counts or probability are outside their supported domains.
    """
    if type(n) is not int or type(k) is not int or not 0 <= k <= n:
        raise ValueError("binomial counts must be integers with zero <= k <= n")
    if isinstance(p, bool) or not isinstance(p, (int, float)) or not 0 <= p <= 1 or not math.isfinite(p):
        raise ValueError("p must be a finite probability between zero and one")
    if p == 0 or p == 1:
        return float(k == (n if p else 0))
    log_choose = math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
    return math.exp(log_choose + k * math.log(p) + (n - k) * math.log1p(-p))


def _binomial_row(n: int, probability: Fraction) -> list[float]:
    """Normalize adjacent probability ratios around a mode for repeated lookups."""
    yes = probability.numerator
    no = probability.denominator - yes
    mode = min(n, (n + 1) * yes // probability.denominator)
    weights = [0.0] * (n + 1)
    weights[mode] = 1.0
    if not yes or not no:
        return weights
    # Moving outward keeps ratios at most one, even when either tail underflows.
    # Divide integers only after forming the ratio to preserve rare complements.
    for k in range(mode, 0, -1):
        weights[k - 1] = weights[k] * ((k * no) / ((n - k + 1) * yes))
    for k in range(mode, n):
        weights[k + 1] = weights[k] * (((n - k) * yes) / ((k + 1) * no))
    total = math.fsum(weights)
    return [weight / total for weight in weights]


def power(
    tasks: int, candidate_only: Decimal, baseline_only: Decimal, alpha: Fraction, alternative: str = "two-sided"
) -> float:
    """Estimate prospective rejection probability for an exact paired binary test.

    Parameters
    ----------
    tasks : int
        Nonnegative number of independent scored task pairs. Zero yields
        zero power after validating the assumptions.
    candidate_only : decimal.Decimal
        Finite exact Decimal probability that only the candidate passes.
    baseline_only : decimal.Decimal
        Finite exact Decimal probability that only the baseline passes.
        The two discordant probabilities must sum to at most one.
    alpha : fractions.Fraction
        Per-comparison significance threshold after any family adjustment.
    alternative : str, optional
        Either greater for the candidate-favoring tail or two-sided.

    Returns
    -------
    float
        Probability of rejection under the supplied assumptions, constrained to zero through one.

    Raises
    ------
    ValueError
        If the task count, discordant probabilities, alpha or alternative
        are outside their supported domains.
    """
    return _probabilities(tasks, candidate_only, baseline_only, alpha, alternative, 1)[0]


def _probabilities(
    tasks: int,
    candidate_only: Decimal,
    baseline_only: Decimal,
    alpha: Fraction,
    alternative: str,
    minimum_net_wins: int,
) -> tuple[float, float]:
    """Return all rejections and the subset meeting the observed improvement threshold."""
    if type(tasks) is not int or tasks < 0:
        raise ValueError("tasks must be a nonnegative integer")
    _validate_alpha(alpha)
    _validate_decimal_probability(candidate_only, "candidate_only")
    _validate_decimal_probability(baseline_only, "baseline_only")
    if alternative not in {"greater", "two-sided"}:
        raise ValueError("Unsupported alternative")
    candidate = Fraction(candidate_only)
    discordant_fraction = candidate + Fraction(baseline_only)
    if discordant_fraction > 1:
        raise ValueError("discordant probabilities must sum to at most one")
    if not discordant_fraction or tasks == 0:
        return 0.0, 0.0
    candidate_given_discordance = candidate / discordant_fraction
    discordant_mass = _binomial_row(tasks, discordant_fraction)
    favorable = []
    contributions = []
    for count, cutoff in enumerate(_critical_tails(tasks, alpha, alternative)):
        if cutoff < 0:
            continue
        weight = discordant_mass[count]
        if weight == 0:
            continue
        conditional_mass = _binomial_row(count, candidate_given_discordance)
        # With d discordances and w wins, the pass-rate difference is (2w - d) / tasks.
        first = count - cutoff
        threshold = min(count + 1, max(first, (count + minimum_net_wins + 1) // 2))
        masses = conditional_mass[first:]
        # Preserve the same summation order for power at every gain threshold.
        rejection = math.fsum(masses)
        qualifying = rejection if threshold == first else math.fsum(masses[threshold - first :])
        favorable.append(weight * qualifying)
        if alternative == "two-sided":
            rejection += math.fsum(conditional_mass[: cutoff + 1])
        contributions.append(weight * rejection)
    return min(1.0, math.fsum(contributions)), min(1.0, math.fsum(favorable))


def _margin_limits(n: int, adjusted_alpha: Fraction, margin: Fraction) -> list[int]:
    """Largest qualifying loss count for each win count, or -1 if impossible."""
    tail = adjusted_alpha / 4
    bounds = [binomial_upper(k, n, tail) for k in range(n)]
    bounds.append(Fraction(1))
    # The analyzer requires 1 - upper(n - wins) - upper(losses) > margin.
    # The left insertion point excludes equality. Ties still count toward n.
    return [min(n - wins, bisect_left(bounds, 1 - bounds[n - wins] - margin) - 1) for wins in range(n + 1)]


def _combined_limits(limits: list[int], alpha: Fraction, alternative: str, minimum: int) -> list[int]:
    """Intersect the strict interval margin, observed gain and favorable rejection."""
    cutoffs = _critical_tails(len(limits) - 1, alpha, alternative)
    combined = []
    for wins, limit in enumerate(limits):
        losses = min(limit, wins - minimum)
        # With wins fixed, removing a loss can only strengthen the favorable test.
        while losses >= 0 and losses > cutoffs[wins + losses]:
            losses -= 1
        combined.append(max(-1, losses))
    return combined


def _decision_table(limits: list[int]) -> dict[str, object]:
    """Invert exact loss limits into minimum wins for each possible loss count."""
    thresholds: list[int | None] = [None] * len(limits)
    # Each win count covers a prefix of losses. Visit each newly covered loss once.
    covered = -1
    for wins, limit in enumerate(limits):
        for losses in range(covered + 1, limit + 1):
            thresholds[losses] = wins
        covered = max(covered, limit)
    # A perfect candidate ties on all baseline passes and wins every other task.
    minimum = thresholds[0]
    return {
        "minimum_candidate_only_by_baseline_only": thresholds,
        "maximum_baseline_passes": None if minimum is None else len(limits) - 1 - minimum,
    }


def _margin_probability(limits: list[int], wins: Fraction, losses: Fraction) -> float:
    """Integrate over the multinomial task outcomes by conditioning on the wins."""
    n = len(limits) - 1
    if wins == 1:
        return float(limits[n] >= 0)
    win_mass = _binomial_row(n, wins)
    conditional_loss = losses / (1 - wins)
    contributions = []
    for count, limit in enumerate(limits):
        if limit < 0 or not win_mass[count]:
            continue
        remaining = n - count
        qualifying = 1.0 if limit == remaining else math.fsum(_binomial_row(remaining, conditional_loss)[: limit + 1])
        contributions.append(win_mass[count] * qualifying)
    return min(1.0, math.fsum(contributions))


def _joint_bounds(first: float, second: float) -> dict[str, float]:
    """Bound joint success without assuming independence between controls."""
    return {"lower": max(0.0, math.fsum((first, second, -1.0))), "upper": min(first, second)}


def _conditional_events(
    passed: int, failed: int, rates: tuple[Fraction, Fraction], criteria: dict[str, list[int]]
) -> dict[str, float]:
    """Given the candidate outcomes, wins and losses occur on disjoint sets of tasks."""
    candidate, baseline = rates
    weights = _binomial_row(passed, candidate)
    cumulative = list(accumulate(_binomial_row(failed, baseline)))
    cumulative[-1] = 1.0
    return {
        name: min(
            1.0,
            math.fsum(
                weight * cumulative[min(failed, limits[wins])]
                for wins, weight in enumerate(weights)
                if limits[wins] >= 0
            ),
        )
        for name, limits in criteria.items()
    }


def _shared_bounds(
    n: int, rate: Fraction, pairs: list[tuple[Fraction, Fraction]], criteria: dict[str, list[int]]
) -> dict[str, dict[str, float]]:
    """Average conditional Fréchet bounds without specifying dependence between controls."""
    rates = [
        (wins / rate if rate else Fraction(0), losses / (1 - rate) if rate < 1 else Fraction(0))
        for wins, losses in pairs
    ]
    mass = _binomial_row(n, rate)
    terms: dict[str, list[tuple[float, float]]] = {name: [] for name in criteria}
    for passed in range(n + 1):
        weight = mass[passed]
        if not weight:
            continue
        first, second = (_conditional_events(passed, n - passed, pair, criteria) for pair in rates)
        for name in criteria:
            bounds = _joint_bounds(first[name], second[name])
            terms[name].append((weight * bounds["lower"], weight * bounds["upper"]))
    result = {}
    for name, values in terms.items():
        lower, upper = zip(*values, strict=True)
        result[name] = {"lower": min(1.0, math.fsum(lower)), "upper": min(1.0, math.fsum(upper))}
    return result


def build_parser() -> argparse.ArgumentParser:
    """Build the command parser for prospective paired power.

    Returns
    -------
    argparse.ArgumentParser
        Parser for task count, discordant probabilities, family size, alpha and alternative.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tasks", type=int, required=True, help=f"Independent scored task pairs (1 to {MAX_PAIRED_TASKS})"
    )
    parser.add_argument("--candidate-only", type=probability, required=True, help="P(candidate passes, baseline fails)")
    parser.add_argument("--baseline-only", type=probability, required=True, help="P(baseline passes, candidate fails)")
    parser.add_argument("--alpha", type=probability, default=Decimal("0.05"), help="Family significance level")
    parser.add_argument("--comparisons", type=int, default=1, help="Number of prespecified tests (Bonferroni)")
    parser.add_argument(
        "--minimum-observed-gain",
        type=probability,
        default=Decimal(0),
        help="Minimum observed pass-rate gain for a favorable rejection (0.05 means five percentage points)",
    )
    parser.add_argument(
        "--minimum-population-gain",
        type=probability,
        help="Estimate how often the familywise lower endpoint exceeds this margin, alone and with a favorable result",
    )
    parser.add_argument(
        "--second-baseline",
        nargs=2,
        type=probability,
        metavar=("CANDIDATE_ONLY", "BASELINE_ONLY"),
        help="With --comparisons 2, bound favorable results against both baselines on the same tasks",
    )
    parser.add_argument(
        "--candidate-pass-rate",
        type=probability,
        help="With --second-baseline, condition joint bounds on a hypothesized common candidate pass rate",
    )
    parser.add_argument(
        "--decision-table",
        action="store_true",
        help="Show the minimum candidate-only passes for each baseline-only count under all selected criteria",
    )
    parser.add_argument("--alternative", choices=("two-sided", "greater"), default="two-sided")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Print a prospective paired power calculation as JSON.

    Parameters
    ----------
    argv : list of str or None, optional
        Arguments excluding the executable name. None uses the process arguments.

    Returns
    -------
    int
        Zero after printing the probability and its assumptions to standard output.

    Raises
    ------
    SystemExit
        If argparse prints help or rejects the command arguments.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if not 1 <= args.tasks <= MAX_PAIRED_TASKS:
        parser.error(f"--tasks must be between 1 and {MAX_PAIRED_TASKS}")
    candidate = Fraction(args.candidate_only)
    baseline = Fraction(args.baseline_only)
    if candidate + baseline > 1:
        parser.error("discordant probabilities must sum to at most 1")
    if not 0 < args.alpha < 1:
        parser.error("--alpha must be strictly between 0 and 1")
    if not 1 <= args.comparisons <= 1000:
        parser.error("--comparisons must be between 1 and 1000")
    adjusted = Fraction(args.alpha) / args.comparisons
    if args.minimum_population_gain is not None and not 0 < args.minimum_population_gain < 1:
        parser.error("--minimum-population-gain must be strictly between zero and one")
    difference = candidate - baseline
    minimum = max(1, math.ceil(Fraction(args.minimum_observed_gain) * args.tasks))
    if args.second_baseline:
        if args.comparisons != 2:
            parser.error("--second-baseline requires --comparisons 2")
        wins, losses = map(Fraction, args.second_baseline)
        # A common candidate pass rate must lie in both [wins, 1 - losses] intervals.
        if max(candidate, wins) + max(baseline, losses) > 1:
            parser.error("the two scenarios cannot share a candidate pass rate")
    if args.candidate_pass_rate is not None:
        if not args.second_baseline:
            parser.error("--candidate-pass-rate requires --second-baseline")
        rate = Fraction(args.candidate_pass_rate)
        if not max(candidate, wins) <= rate <= 1 - max(baseline, losses):
            parser.error("--candidate-pass-rate is incompatible with the discordant probabilities")
    total, favorable = _probabilities(
        args.tasks, args.candidate_only, args.baseline_only, adjusted, args.alternative, minimum
    )
    result: dict[str, object] = {
        "method": f"{args.alternative} exact conditional McNemar test with Bonferroni adjustment",
        "alternative": args.alternative,
        "independent_scored_task_pairs": args.tasks,
        "candidate_only_probability": str(args.candidate_only),
        "baseline_only_probability": str(args.baseline_only),
        "assumed_pass_rate_difference": {"numerator": difference.numerator, "denominator": difference.denominator},
        "family_alpha": str(args.alpha),
        "prespecified_comparisons": args.comparisons,
        "per_comparison_alpha": {"numerator": adjusted.numerator, "denominator": adjusted.denominator},
        "power": total,
        "minimum_observed_gain": str(args.minimum_observed_gain),
        "minimum_net_wins": minimum,
        "favorable_probability": favorable,
        "limitations": [
            "Prospective calculation under fixed probabilities; not an observed agent result.",
            "Assumes independent, identically distributed task pairs and one scored comparison per task.",
            "Repeated runs on the same task, unscored outcomes, selection bias and model drift are not modeled.",
            "Power is a modeled rejection probability, not a probability that the candidate is superior.",
            "A two-sided rejection can favor either condition; a greater alternative targets candidate-only passes.",
            "The exact conditional test may be conservative; probability sums use floating-point arithmetic.",
            "The observed gain threshold filters rejections. The population margin uses a separate interval criterion.",
        ],
    }
    if args.minimum_population_gain is not None:
        limits = _margin_limits(args.tasks, adjusted, Fraction(args.minimum_population_gain))
        combined = _combined_limits(limits, adjusted, args.alternative, minimum)
        first_margin = _margin_probability(limits, candidate, baseline)
        first_joint = first_margin if combined == limits else _margin_probability(combined, candidate, baseline)
        result["minimum_population_gain"] = str(args.minimum_population_gain)
        result["lower_bound_exceeds_margin_probability"] = first_margin
        result["favorable_and_margin_probability"] = first_joint
    if args.candidate_pass_rate is not None or (args.decision_table and args.minimum_population_gain is None):
        unrestricted = list(range(args.tasks, -1, -1))
        favorable_limits = _combined_limits(unrestricted, adjusted, args.alternative, minimum)
    if args.decision_table:
        result["decision_table"] = _decision_table(
            favorable_limits if args.minimum_population_gain is None else combined
        )
    if args.second_baseline:
        second_candidate, second_baseline = args.second_baseline
        second_total, second_favorable = _probabilities(
            args.tasks, second_candidate, second_baseline, adjusted, args.alternative, minimum
        )
        second = {
            "candidate_only_probability": str(second_candidate),
            "baseline_only_probability": str(second_baseline),
            "power": second_total,
            "favorable_probability": second_favorable,
        }
        result["second_baseline"] = second
        result["both_favorable_bounds"] = _joint_bounds(favorable, second_favorable)
        if args.minimum_population_gain is not None:
            other_margin = _margin_probability(limits, wins, losses)
            other_joint = other_margin if combined == limits else _margin_probability(combined, wins, losses)
            second["lower_bound_exceeds_margin_probability"] = other_margin
            second["favorable_and_margin_probability"] = other_joint
            result["both_margin_probability_bounds"] = _joint_bounds(first_margin, other_margin)
            result["both_favorable_and_margin_bounds"] = _joint_bounds(first_joint, other_joint)
        if args.candidate_pass_rate is not None:
            criteria = {"both_favorable_bounds": favorable_limits}
            if args.minimum_population_gain is not None:
                criteria["both_margin_probability_bounds"] = limits
                criteria["both_favorable_and_margin_bounds"] = combined
            result["shared_candidate"] = {
                "assumed_pass_rate": str(args.candidate_pass_rate),
                **_shared_bounds(args.tasks, rate, [(candidate, baseline), (wins, losses)], criteria),
            }
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
