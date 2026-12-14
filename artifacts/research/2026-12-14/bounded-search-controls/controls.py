"""Run from a private directory containing the extracted test_boundary.py example."""

from __future__ import annotations

import importlib
import json
from bisect import bisect_left, bisect_right
from operator import itemgetter

import hypothesis
import test_boundary
from hypothesis import Phase, settings

DEFECTS = ("right bias", "lost lower offset", "ignored upper bound", "wrong key", "changed input")


def trial(defect: str | None, phase: Phase) -> dict[str, object]:
    calls = 0

    def search(rows, probe, lo, hi, *, key):
        nonlocal calls
        calls += 1
        if defect == "right bias":
            return bisect_right(rows, probe, lo, hi, key=key)
        if defect == "ignored upper bound":
            hi = len(rows)
        if defect == "wrong key":
            key = itemgetter(1)
        index = bisect_left(rows, probe, lo, hi, key=key)
        if defect == "changed input":
            rows.append((probe, 0))
        if defect == "lost lower offset":
            return index - lo
        return index

    check = importlib.reload(test_boundary).test_left_boundary
    scenario = settings(max_examples=100, database=None, derandomize=True, phases=(phase,), report_multiple_bugs=False)
    test_boundary.bisect_left = search
    try:
        try:
            scenario(check)()
        except AssertionError:
            if defect is None or calls == 0:
                raise
            return {"defect": defect, "outcome": "assertion failed", "calls": calls}
        if calls != (4 if phase == Phase.explicit else 100):
            raise RuntimeError(f"Unexpected result for {defect!r} in {phase}: {calls} calls")
        return {"defect": defect, "outcome": "passed" if defect is None else "survived", "calls": calls}
    finally:
        test_boundary.bisect_left = bisect_left


if __name__ == "__main__":
    result = {
        "hypothesis": hypothesis.__version__,
        "explicit": [trial(defect, Phase.explicit) for defect in (None, *DEFECTS)],
        "generated": [trial(defect, Phase.generate) for defect in (None, *DEFECTS)],
    }
    print(json.dumps(result, indent=2))
    if any(row["outcome"] == "survived" for phase in ("explicit", "generated") for row in result[phase]):
        raise SystemExit(1)
