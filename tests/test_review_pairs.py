"""Enumerate every possible completion independently of the paired review example."""

import runpy
from itertools import product
from pathlib import Path

import pytest

EXAMPLE = (
    Path(__file__).resolve().parents[1] / "included/improved/skills/support-bot-evaluation/examples/review_pairs.py"
)
compare = runpy.run_path(str(EXAMPLE))["compare"]


def test_all_partial_grades_through_four_conversations():
    for size in range(1, 5):
        roster = tuple(map(str, range(size)))
        for grades in product((False, True, None), repeat=2 * size):
            old = dict(zip(roster, grades[:size], strict=True))
            new = dict(zip(roster, grades[size:], strict=True))
            result = compare(roster, old, new)
            pairs = list(zip(old.values(), new.values(), strict=True))
            assert result.wins == pairs.count((False, True))
            assert result.losses == pairs.count((True, False))
            assert result.ties == pairs.count((True, True)) + pairs.count((False, False))
            assert result.incomplete == sum(None in pair for pair in pairs)
            totals = set()
            for completed in product(*[(False, True) if grade is None else (grade,) for grade in grades]):
                totals.add(sum(completed[size:]) - sum(completed[:size]))
            assert totals == set(range(result.minimum_net, result.maximum_net + 1))


def test_omitted_grades_and_permuted_keys():
    old = {"c": True, "b": False}
    new = {"b": True, "a": False}
    assert compare(["a", "b", "c"], old, new) == (1, 0, 0, 2, -1, 1)
    assert compare(["c", "b", "a"], new, old) == (0, 1, 0, 2, -1, 1)
    assert compare(["a"], {}, {}) == (0, 0, 0, 1, -1, 1)


@pytest.mark.parametrize("roster", [[], "abc", [" "], ["a", "a"], [1]])
def test_invalid_roster(roster):
    with pytest.raises(ValueError):
        compare(roster, {}, {})


@pytest.mark.parametrize("grades", [{"other": None}, {"a": 0}, {"a": 1}, {"a": "False"}])
def test_bad_grades_on_either_side(grades):
    with pytest.raises(ValueError):
        compare(["a"], grades, {})
    with pytest.raises(ValueError):
        compare(["a"], {}, grades)
