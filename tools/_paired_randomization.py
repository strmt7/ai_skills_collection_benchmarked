"""Exact randomization inference for uniformly balanced order assignments."""

from math import comb


def balanced_test(outcomes: list[tuple[bool, bool]], guided_first: list[bool]) -> dict[str, int | float]:
    """Test sharp no effect and no carryover, holding chronological pass pairs fixed.

    The design must choose the guided-first half uniformly among all subsets of that size.
    A fixed alternating schedule does not qualify.
    """
    if type(outcomes) is not list or type(guided_first) is not list:
        raise ValueError("Expected lists of outcomes and assignments")
    n = len(outcomes)
    if not n or n % 2 or len(guided_first) != n:
        raise ValueError("Expected matching, positive even lengths")
    if any(type(lead) is not bool for lead in guided_first) or sum(guided_first) != n // 2:
        raise ValueError("Expected balanced Boolean assignments")
    if any(type(pair) is not tuple or len(pair) != 2 or any(type(x) is not bool for x in pair) for pair in outcomes):
        raise ValueError("Expected chronological pairs of Boolean outcomes")

    observed = sum(a - b if lead else b - a for (a, b), lead in zip(outcomes, guided_first, strict=True))
    first_only = outcomes.count((True, False))
    second_only = outcomes.count((False, True))
    tied = n - first_only - second_only
    extreme = 0
    # Select i first-only and j second-only passes to lead with guidance. Ties fill the remaining slots.
    for i in range(first_only + 1):
        for j in range(second_only + 1):
            remaining = n // 2 - i - j
            net = 2 * (i - j) + second_only - first_only
            if 0 <= remaining <= tied and abs(net) >= abs(observed):
                extreme += comb(first_only, i) * comb(second_only, j) * comb(tied, remaining)
    assignments = comb(n, n // 2)
    return {
        "observed_net": observed,
        "as_extreme": extreme,
        "assignments": assignments,
        "p_two_sided": extreme / assignments,
    }
