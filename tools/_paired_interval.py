"""Shared exact binomial endpoints for paired design and outcome analysis."""

import math
from fractions import Fraction

# Fixed dyadic grid makes the exact binomial-tail comparisons reproducible.
# Rounding each upper endpoint outward preserves the coverage guarantee.
INTERVAL_GRID = 1 << 32
MAX_PAIRED_TASKS = 5000


def _bounded_cdf(n: int, k: int, p: int, tail: Fraction) -> bool | None:
    """Certify the comparison using truncated relative masses, or defer to exact summation."""
    q = INTERVAL_GRID - p
    mode = (n + 1) * p // INTERVAL_GRID
    # Anchor at a mode so both outward ratios are at most one. Each floor
    # adds less than one unit of error, so a term d steps away loses at
    # most d units. The sum over either side of any cut loses at most
    # 1 + ... + n units. Precision affects speed only, never the verdict.
    scale = 1 << (64 + min(384, tail.denominator.bit_length() - tail.numerator.bit_length()))
    error = n * (n + 1) // 2
    total = scale
    prefix = scale if mode <= k else 0
    weight = scale
    for i in range(mode, 0, -1):
        weight = weight * i * q // ((n - i + 1) * p)
        if not weight:
            break
        total += weight
        if i - 1 <= k:
            prefix += weight
    weight = scale
    for i in range(mode, n):
        weight = weight * (n - i) * p // ((i + 1) * q)
        if not weight:
            break
        total += weight
        if i + 1 <= k:
            prefix += weight

    # Put all missing mass on one side at a time to bracket the true CDF.
    threshold = (total + error) * tail.numerator
    if (prefix + error) * tail.denominator <= threshold:
        return True
    if prefix * tail.denominator > threshold:
        return False
    return None


def _binomial_cdf_at_most(n: int, successes: int, numerator: int, tail: Fraction) -> bool:
    """Compare a binomial CDF on the grid using integer arithmetic only."""
    if numerator == 0:
        return False  # CDF is one; tail is strictly below one.
    if numerator == INTERVAL_GRID:
        return successes < n
    if n >= 64:
        decision = _bounded_cdf(n, successes, numerator, tail)
        if decision is not None:
            return decision
    failure = INTERVAL_GRID - numerator
    term = failure**n
    total = term
    for k in range(successes):
        term = term * (n - k) * numerator // ((k + 1) * failure)
        total += term
    return total * tail.denominator <= INTERVAL_GRID**n * tail.numerator


def _endpoint_hint(n: int, k: int, tail: float) -> int:
    """Locate a likely grid point cheaply. The exact test verifies both neighbors."""
    low, high = 0, INTERVAL_GRID
    log_coefficient = math.log(math.comb(n, k))
    while low + 1 < high:
        middle = (low + high) // 2
        p = middle / INTERVAL_GRID
        if p <= k / n:
            low = middle
            continue
        # Sum from the largest term down. Stop once the tail is already too large.
        term = math.exp(log_coefficient + k * math.log(p) + (n - k) * math.log1p(-p))
        total = term
        for i in range(k, 0, -1):
            if total > tail or not term:
                break
            term *= i * (1 - p) / ((n - i + 1) * p)
            previous = total
            total += term
            if total == previous:
                break
        if total <= tail:
            high = middle
        else:
            low = middle
    return high


def binomial_upper(successes: int, n: int, tail: Fraction, *, proposal: int | None = None) -> Fraction:
    """One-sided Clopper-Pearson bound, rounded up on the fixed grid."""
    if successes == n:
        return Fraction(1)
    if proposal is None:
        proposal = _endpoint_hint(n, successes, float(tail))
    # Monotonicity certifies the exact grid endpoint with two integer comparisons.
    # An inaccurate search hint can only cost time. Full bisection remains authoritative.
    if (
        1 <= proposal <= INTERVAL_GRID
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
