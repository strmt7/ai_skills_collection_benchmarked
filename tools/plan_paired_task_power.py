"""Prospective power for an exact paired binary test on independent tasks.

This tool models one scored comparison per independently sampled task. It does
not analyze recorded trials or turn repeated attempts into independent tasks.
"""

from __future__ import annotations

import argparse
import json
import math
from collections.abc import Callable
from decimal import Decimal, InvalidOperation
from fractions import Fraction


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
    total = 1 << discordant
    term = 1
    cumulative = 0
    cutoff = -1
    multiplier = 2 if alternative == "two-sided" else 1
    limit = (discordant + 1) // 2 if alternative == "two-sided" else discordant
    for losses in range(limit):
        cumulative += term
        if multiplier * cumulative * alpha.denominator > total * alpha.numerator:
            break
        cutoff = losses
        term = term * (discordant - losses) // (losses + 1)
    return cutoff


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
    return _binomial_mass(n, p)(k)


def _binomial_mass(n: int, p: float) -> Callable[[int], float]:
    """Reuse the invariant log terms for all outcomes from one distribution."""
    if p == 0:
        return lambda k: float(k == 0)
    if p == 1:
        return lambda k: float(k == n)
    log_n = math.lgamma(n + 1)
    log_p = math.log(p)
    log_q = math.log1p(-p)

    def mass(k: int) -> float:
        return math.exp(log_n - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * log_p + (n - k) * log_q)

    return mass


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
        return 0.0
    discordance = float(discordant_fraction)
    candidate_given_discordance = float(candidate / discordant_fraction)
    discordant_mass = _binomial_mass(tasks, discordance)
    contributions = []
    for count in range(1, tasks + 1):
        cutoff = critical_tail(count, alpha, alternative)
        if cutoff < 0:
            continue
        conditional_mass = _binomial_mass(count, candidate_given_discordance)
        wins = range(count - cutoff, count + 1)
        rejection = math.fsum(conditional_mass(value) for value in wins)
        if alternative == "two-sided":
            rejection += math.fsum(conditional_mass(value) for value in range(cutoff + 1))
        contributions.append(discordant_mass(count) * rejection)
    return min(1.0, max(0.0, math.fsum(contributions)))


def build_parser() -> argparse.ArgumentParser:
    """Build the command parser for prospective paired power.

    Returns
    -------
    argparse.ArgumentParser
        Parser for task count, discordant probabilities, family size, alpha and alternative.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=int, required=True, help="Independent scored task pairs (1 to 1000)")
    parser.add_argument("--candidate-only", type=probability, required=True, help="P(candidate passes, baseline fails)")
    parser.add_argument("--baseline-only", type=probability, required=True, help="P(baseline passes, candidate fails)")
    parser.add_argument("--alpha", type=probability, default=Decimal("0.05"), help="Family significance level")
    parser.add_argument("--comparisons", type=int, default=1, help="Number of prespecified tests (Bonferroni)")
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
    if not 1 <= args.tasks <= 1000:
        parser.error("--tasks must be between 1 and 1000")
    candidate = Fraction(args.candidate_only)
    baseline = Fraction(args.baseline_only)
    if candidate + baseline > 1:
        parser.error("discordant probabilities must sum to at most 1")
    if not 0 < args.alpha < 1:
        parser.error("--alpha must be strictly between 0 and 1")
    if not 1 <= args.comparisons <= 1000:
        parser.error("--comparisons must be between 1 and 1000")
    adjusted = Fraction(args.alpha) / args.comparisons
    difference = candidate - baseline
    result = {
        "method": f"{args.alternative} exact conditional McNemar test with Bonferroni adjustment",
        "alternative": args.alternative,
        "independent_scored_task_pairs": args.tasks,
        "candidate_only_probability": str(args.candidate_only),
        "baseline_only_probability": str(args.baseline_only),
        "assumed_pass_rate_difference": {"numerator": difference.numerator, "denominator": difference.denominator},
        "family_alpha": str(args.alpha),
        "prespecified_comparisons": args.comparisons,
        "per_comparison_alpha": {"numerator": adjusted.numerator, "denominator": adjusted.denominator},
        "power": power(args.tasks, args.candidate_only, args.baseline_only, adjusted, args.alternative),
        "limitations": [
            "Prospective calculation under fixed probabilities; not an observed agent result.",
            "Assumes independent, identically distributed task pairs and one scored comparison per task.",
            "Repeated runs on the same task, unscored outcomes, selection bias and model drift are not modeled.",
            "Power is a modeled rejection probability, not a probability that the candidate is superior.",
            "A two-sided rejection can favor either condition; a greater alternative targets candidate-only passes.",
            "The exact conditional test may be conservative; probability sums use floating-point arithmetic.",
        ],
    }
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
