"""Check the packaged examples against independent cohort and snapshot calculations."""

import runpy
from itertools import combinations_with_replacement, product
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[1] / "included/improved/skills"
measure = runpy.run_path(str(SKILLS / "support-queue-metrics/examples/queue_metrics.py"))["measure"]
score = runpy.run_path(str(SKILLS / "support-survey-analysis/examples/survey_scores.py"))["score"]


def test_backlog_matches_snapshots_at_every_cutoff():
    # Generate every sequence of replies and alternating close/reopen transitions
    # through five events after creation. A snapshot only needs the last state.
    for length in range(6):
        for choices in product(("reply", "transition"), repeat=length):
            transitions = iter(["close", "reopen"] * 3)
            actions = ["create", *(next(transitions) if c == "transition" else c for c in choices)]
            events = list(enumerate(actions))
            for start in range(length + 2):
                for end in range(start + 1, length + 3):
                    result = measure([("a", iter(events))], start, end)
                    before = [a for a in actions[:start] if a != "reply"]
                    after = [a for a in actions[:end] if a != "reply"]
                    window = actions[start:end]
                    assert result["opening_backlog"] == int(bool(before) and before[-1] != "close")
                    assert result["closing_backlog"] == int(after[-1] != "close")
                    assert result["created"] == window.count("create")
                    assert result["closes"] == window.count("close")
                    assert result["reopens"] == window.count("reopen")
                    assert result["distinct_closed_at_end_with_close_in_window"] == int(
                        "close" in window and after[-1] == "close"
                    )
                    answered = start == 0 and "reply" in window
                    assert result["new_answered"] == int(answered)
                    assert result["new_unanswered"] == int(start == 0 and not answered)
                    assert result["new_answered_median_seconds"] == (window.index("reply") if answered else None)


def test_first_reply_median_includes_zero_delay_and_excludes_unanswered():
    histories = [
        ("old", [(0, "create"), (12, "reply")]),
        ("same", [(10, "create"), (10, "reply"), (11, "reply")]),
        ("later", [(11, "create"), (18, "reply")]),
        ("waiting", [(15, "create"), (20, "reply")]),
        ("next", [(20, "create")]),
    ]
    result = measure(reversed(histories), 10, 20)
    assert result["new_answered_median_seconds"] == 3.5
    assert result["new_unanswered"] == 1
    assert result["new_answered"] == 2
    assert result["closing_backlog"] == 4
    assert measure([], 0, 1)["new_answered_median_seconds"] is None


@pytest.mark.parametrize(
    "events",
    [
        [],
        [(1, "close")],
        [(1, "create"), (1, "create")],
        [(1, "create"), (2, "reopen")],
        [(1, "create"), (2, "close"), (3, "close")],
        [(1, "create"), (0, "reply")],
        [(False, "create")],
        [(1, "create"), (2, "transfer")],
    ],
)
def test_inconsistent_history_is_not_a_valid_report(events):
    with pytest.raises(ValueError):
        measure([("a", events)], 0, 4)


def test_inconsistent_population_or_window():
    row = ("a", [(0, "create")])
    with pytest.raises(ValueError, match="distinct"):
        measure([row, row], 0, 2)
    with pytest.raises(ValueError, match="window"):
        measure([row], 1, 1)
    with pytest.raises(ValueError, match="distinct"):
        score([("a", 9), ("a", None)], instrument="nps")
    with pytest.raises(ValueError, match="Choose"):
        score([], instrument="unknown")


@pytest.mark.parametrize(
    ("instrument", "weights", "field"),
    [
        ("nps", [-100] * 7 + [0, 0, 100, 100], "nps"),
        ("csat_1_5", [None, 0, 0, 0, 100, 100], "csat_percent"),
    ],
)
def test_survey_scores_match_per_response_weights(instrument, weights, field):
    ratings = [i for i, weight in enumerate(weights) if weight is not None]
    for size in range(5):
        for cohort in combinations_with_replacement([None, *ratings], size):
            valid = [weights[r] for r in cohort if r is not None]
            result = score(((str(i), r) for i, r in enumerate(cohort)), instrument=instrument)
            assert result["invitations"] == size
            assert result["responses"] == len(valid)
            assert result["response_percent"] == (100 * len(valid) / size if size else None)
            assert result[field] == (sum(valid) / len(valid) if valid else None)
            if instrument == "nps":
                assert result["promoters"] == valid.count(100)
                assert result["passives"] == valid.count(0)
                assert result["detractors"] == valid.count(-100)
            else:
                assert result["satisfied"] == valid.count(100)


@pytest.mark.parametrize(
    ("instrument", "value"),
    [("nps", -1), ("nps", 11), ("csat_1_5", 0), ("csat_1_5", 6), ("nps", False), ("nps", "9"), ("nps", 9.0)],
)
def test_invalid_scores_are_not_imputed(instrument, value):
    with pytest.raises(ValueError):
        score([("a", value)], instrument=instrument)
