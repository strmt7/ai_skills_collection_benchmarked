"""Compare binary reviews over a fixed roster without discarding missing grades."""

from collections.abc import Mapping, Sequence
from typing import NamedTuple


class Comparison(NamedTuple):
    wins: int
    losses: int
    ties: int
    incomplete: int
    minimum_net: int
    maximum_net: int


def compare(
    roster: Sequence[str],
    baseline: Mapping[str, bool | None],
    candidate: Mapping[str, bool | None],
) -> Comparison:
    """Bound candidate passes minus baseline passes over every completion of unknown grades."""
    if isinstance(roster, str) or not roster or any(not isinstance(key, str) or not key.strip() for key in roster):
        raise ValueError("Expected a nonempty sequence of conversation IDs")
    keys = set(roster)
    if len(keys) != len(roster):
        raise ValueError("Duplicate conversation ID")
    for grades in (baseline, candidate):
        if not keys.issuperset(grades):
            raise ValueError("Grade outside the roster")
        if any(value is not None and not isinstance(value, bool) for value in grades.values()):
            raise ValueError("Grades must be True, False or None")

    wins = losses = ties = incomplete = lower = upper = 0
    for key in roster:
        before, after = baseline.get(key), candidate.get(key)
        if before is None or after is None:
            incomplete += 1
        elif before == after:
            ties += 1
        elif after:
            wins += 1
        else:
            losses += 1

        # A missing grade can contribute either zero or one pass.
        lower += int(after is True) - int(before is not False)
        upper += int(after is not False) - int(before is True)
    return Comparison(wins, losses, ties, incomplete, lower, upper)
