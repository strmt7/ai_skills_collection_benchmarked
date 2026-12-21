"""Shared exact binomial endpoints for paired design and outcome analysis."""

from fractions import Fraction

# Fixed dyadic grid makes the exact binomial-tail comparisons reproducible.
# Rounding each upper endpoint outward preserves the coverage guarantee.
INTERVAL_GRID = 1 << 32


def _binomial_cdf_at_most(n: int, successes: int, numerator: int, tail: Fraction) -> bool:
    """Compare a binomial CDF on the grid using integer arithmetic only."""
    if numerator == 0:
        return False  # CDF is one; tail is strictly below one.
    if numerator == INTERVAL_GRID:
        return successes < n
    failure = INTERVAL_GRID - numerator
    term = failure**n
    total = term
    for k in range(successes):
        term = term * (n - k) * numerator // ((k + 1) * failure)
        total += term
    return total * tail.denominator <= INTERVAL_GRID**n * tail.numerator


def binomial_upper(successes: int, n: int, tail: Fraction, *, proposal: int | None = None) -> Fraction:
    """One-sided Clopper-Pearson bound, rounded up on the fixed grid."""
    if successes == n:
        return Fraction(1)
    # Monotonicity certifies the exact grid endpoint with two integer comparisons.
    # An inaccurate search hint can only cost time. Full bisection remains authoritative.
    if (
        proposal is not None
        and 1 <= proposal <= INTERVAL_GRID
        and _binomial_cdf_at_most(n, successes, proposal, tail)
        and not _binomial_cdf_at_most(n, successes, proposal - 1, tail)
    ):
        return Fraction(proposal, INTERVAL_GRID)
    low, high = 0, INTERVAL_GRID
    while low + 1 < high:
        middle = (low + high) // 2
        if _binomial_cdf_at_most(n, successes, middle, tail):
            high = middle
        else:
            low = middle
    return Fraction(high, INTERVAL_GRID)
