"""Check the service clock against a discrete reference timeline."""

import runpy
from datetime import UTC, datetime, timedelta, timezone
from itertools import combinations_with_replacement, product
from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parents[1] / "included/improved/skills/support-sla-review/examples/service_clock.py"
assess = runpy.run_path(str(EXAMPLE))["assess"]
START = datetime(2026, 1, 1, tzinfo=UTC)
TICK = timedelta.resolution


def test_overlapping_exclusions_match_discrete_clock():
    intervals = tuple(combinations_with_replacement(range(-1, 7), 2))
    for spans in product(intervals, repeat=2):
        excluded = tuple((START + a * TICK, START + b * TICK) for a, b in spans)
        for finish in (None, 0, 3, 4, 5, 6):
            stop = min(5, finish) if finish is not None else 5
            counted = sum(not any(a <= t < b for a, b in spans) for t in range(stop))
            statuses = ("on_track", "on_track", "on_track", "on_track", "at_risk", "overdue")
            expected = "met" if finish is not None and finish <= 5 and counted <= 4 else statuses[counted]
            if finish == 5 and counted == 5:
                expected = "late"
            completed = None if finish is None else START + finish * TICK
            assert assess(START, START + 5 * TICK, 4 * TICK, 75, completed=completed, excluded=excluded) == (
                expected,
                counted * TICK,
            )


def test_repeated_wall_time_counts_real_elapsed_time():
    first = datetime(2026, 11, 1, 1, 30, tzinfo=timezone(timedelta(hours=-4)))
    second = first.replace(tzinfo=timezone(timedelta(hours=-5)))
    assert assess(first, second, timedelta(hours=1), 75, completed=second) == ("met", timedelta(hours=1))


def test_fractional_threshold_and_large_target():
    assert assess(START, START + TICK, 3 * TICK, 33) == ("at_risk", TICK)
    assert assess(START, START + TICK, 3 * TICK, 34) == ("on_track", TICK)
    assert assess(START, START + TICK, timedelta.max, 100) == ("on_track", TICK)


@pytest.mark.parametrize("warning", [-1, 101, True, 50.5])
def test_bad_percentage(warning):
    with pytest.raises(ValueError, match="percentage"):
        assess(START, START, TICK, warning)


def test_invalid_timeline():
    with pytest.raises(ValueError, match="positive"):
        assess(START, START, timedelta(), 75)
    with pytest.raises(ValueError, match="time zone"):
        assess(START, START.replace(tzinfo=None), TICK, 75)
    with pytest.raises(ValueError, match="after start"):
        assess(START, START - TICK, TICK, 75)
    with pytest.raises(ValueError, match="after start"):
        assess(START, START, TICK, 75, completed=START - TICK)
    with pytest.raises(ValueError, match="Reversed"):
        assess(START, START, TICK, 75, excluded=((START + TICK, START),))
