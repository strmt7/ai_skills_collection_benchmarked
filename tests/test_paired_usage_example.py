"""Verify the standalone evaluation guide's one-task sensitivity example."""

import itertools
import runpy
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1] / "included/improved/skills/eval-harness-integrity/examples/paired_usage.py"
)
compare = runpy.run_path(str(SCRIPT))["compare"]


def attempt(name, repetition, value, status="task_passed"):
    usage = {"input_tokens": value, "cached_input_tokens": value, "output_tokens": 0}
    return {"condition": name, "repetition": repetition, "status": status, "usage": usage}


def test_deletions_match_recomputed_totals_under_every_small_delta_pattern():
    for size in range(1, 6):
        order = [2 * i + 1 for i in range(size)]
        for values in itertools.product((-3, -1, 0, 1, 3), repeat=size):
            rows = [
                attempt(name, i, 2**60 + (delta if name == "new" else 0))
                for name in ("old", "new")
                for i, delta in zip(order, values, strict=True)
            ]
            result = compare(reversed(rows), "old", "new", order)
            assert result["both_passed"] == result["all_pairs"]
            tokens = result["all_pairs"]["input_tokens"]
            assert tokens["total_delta"] == sum(values)
            assert tokens["lower"] == sum(d < 0 for d in values)
            assert tokens["higher"] == sum(d > 0 for d in values)
            assert tokens["same"] == values.count(0)
            assert result["all_pairs"]["uncached_input_tokens"]["total_delta"] == 0
            if size == 1:
                assert tokens["leave_one_out"] is None
                continue
            remaining = {i: sum(values[:j] + values[j + 1 :]) for j, i in enumerate(order)}
            assert tokens["leave_one_out"] == {
                "minimum_total": min(remaining.values()),
                "maximum_total": max(remaining.values()),
                "reversals": [i for i, v in remaining.items() if v < 0 < sum(values) or v > 0 > sum(values)],
            }


def test_incomplete_pairs_and_fast_failures_cannot_masquerade_as_savings():
    rows = [attempt(name, i, 10) for name in ("old", "new") for i in range(1, 6)]
    rows[5] = attempt("new", 1, 12)
    rows[6] = attempt("new", 2, 0, "task_failed")
    rows[2] = attempt("old", 3, 10, "task_failed")
    rows[3]["status"] = rows[8]["status"] = "task_failed"
    rows[9]["status"] = "timed_out"
    result = compare(rows, "old", "new", range(1, 6))
    assert result["outcomes"] == {"gain": 1, "regression": 1, "both_failed": 1, "unscored": 1, "both_passed": 1}
    assert result["all_pairs"]["input_tokens"]["total_delta"] == -8
    assert result["both_passed"]["input_tokens"]["total_delta"] == 2
    rows[9]["usage"] = None
    del rows[5]["usage"]["cached_input_tokens"]
    result = compare(rows, "old", "new", range(1, 6))
    assert result["all_pairs"]["input_tokens"]["missing"] == 1
    assert result["all_pairs"]["input_tokens"]["total_delta"] is None
    assert result["all_pairs"]["input_tokens"]["leave_one_out"] is None
    assert result["both_passed"]["input_tokens"]["total_delta"] == 2
    assert result["both_passed"]["uncached_input_tokens"]["total_delta"] is None
    rows[5]["status"] = "invalid_scope"
    assert compare(rows, "old", "new", range(1, 6))["both_passed"] is None


@pytest.mark.parametrize(
    "usage",
    [
        0,
        {},
        {"input_tokens": True, "output_tokens": 1},
        {"input_tokens": 1, "output_tokens": 0, "cached_input_tokens": 2},
    ],
)
def test_bad_usage_on_unscored_slot_is_rejected(usage):
    rows = [attempt("a", 1, 1), dict(attempt("b", 1, 1, "harness_error"), usage=usage)]
    with pytest.raises(ValueError):
        compare(rows, "a", "b", [1])


def test_unscored_pass_bounds_match_every_binary_completion():
    choices = {
        "task_passed": (1,),
        "task_failed": (0,),
        "harness_error": (0, 1),
        "timed_out": (0, 1),
        "invalid_scope": (0, 1),
    }
    for states in itertools.product(choices, repeat=4):
        rows = [
            attempt(name, rep, 1, state)
            for (name, rep), state in zip(itertools.product(("old", "new"), (2, 4)), states, strict=True)
        ]
        possible = [c + d - a - b for a, b, c, d in itertools.product(*(choices[s] for s in states))]
        expected = {"planned_pairs": 2, "minimum": min(possible), "maximum": max(possible)}
        assert compare(reversed(rows), "old", "new", [4, 2])["pass_count_delta"] == expected


def test_known_side_of_an_unscored_pair_still_constrains_the_range():
    rows = [
        attempt("a", 1, 1, "task_failed"),
        attempt("b", 1, 1),
        attempt("a", 2, 1),
        attempt("b", 2, 1, "timed_out"),
    ]
    result = compare(rows, "a", "b", [1, 2])
    assert result["outcomes"]["gain"] == result["outcomes"]["unscored"] == 1
    assert result["pass_count_delta"] == {"planned_pairs": 2, "minimum": 0, "maximum": 1}


def test_input_schedule_is_independent_of_observed_rows():
    rows = [attempt(name, 1, 1) for name in ("a", "b", "c")]
    assert compare(rows, "a", "b", [1])["outcomes"]["both_passed"] == 1
    for schedule in ([], [True], [1, 1], [1, 2], [2]):
        with pytest.raises(ValueError):
            compare(rows, "a", "b", schedule)
    with pytest.raises(ValueError, match="distinct"):
        compare(rows, "a", "a", [1])
    with pytest.raises(ValueError, match="duplicate"):
        compare(rows + rows, "a", "b", [1])
    with pytest.raises(ValueError, match="status"):
        compare([dict(rows[0], status="success"), rows[1]], "a", "b", [1])
