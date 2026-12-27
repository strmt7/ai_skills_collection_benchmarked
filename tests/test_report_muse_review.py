"""Audit review-only comparisons without private transcripts or executable submissions."""

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any

import pytest
import report_muse_review as report
from _muse_pair import ARMS, encode


def inputs() -> dict[str, Any]:
    return dict(json.loads((report.review.DIRECTORY / "inputs.json").read_bytes()))


def recorded() -> dict[str, Any]:
    """Synthetic failure controls. Separate from the comparison observations."""
    return {
        "plan_sha256": report.PLAN,
        "isolation": {
            "records_sha256": "a" * 64,
            "server_reset_verified": False,
            "readiness_cached_tokens": 0,
            "usage": [
                {"prompt_tokens": n + 1, "generated_tokens": 2, "cached_tokens": 0, "truncated": False}
                for n in range(8)
            ],
        },
        "results": {
            k: {arm: {"submitted": False, "reason": "format", "native": None, "kept": False} for arm in ARMS}
            for k in inputs()
        },
    }


def test_rejections_stay_in_order_and_in_denominator() -> None:
    data = recorded()
    data["isolation"]["usage"][2]["truncated"] = True
    summary = report.summarize(data)
    assert summary["held"] == 6 and summary["assigned"] == summary["outcomes"]["ties"] == 4
    assert summary["diagnostics"]["collection"]["truncated"] == 1
    assert summary["diagnostics"]["default"]["truncated"] == 0
    assert all(c["no_submission"] == 4 for c in summary["diagnostics"].values())


@pytest.mark.parametrize("arm", ARMS)
def test_known_patch_cannot_inherit_success_without_the_cases(arm: str) -> None:
    data = recorded()
    key = next(iter(inputs()))
    row = data["results"][key][arm]
    row.update(submitted=True, patch_sha256=inputs()[key]["draft"]["patch_sha256"], edited_files=1, kept=True)
    del row["reason"]
    _, _, cases = report.review.study.cohort(report.original.PLANS)
    original = cases[key]["observed"]["unchanged"]
    row.update(native=original, fix_cases={"FAILED": 1}, preservation_cases={"PASSED": original["executed"] - 1})
    summary = report.summarize(data)
    assert summary["diagnostics"][arm]["same_patch"] == 1
    assert summary["outcomes"]["ties"] == 4
    row["native"]["resolved"] = True
    with pytest.raises(ValueError):
        report.summarize(data)


def test_partial_pair_preserves_known_rejection() -> None:
    data = recorded()
    key = next(iter(inputs()))
    _, _, cases = report.review.study.cohort(report.original.PLANS)
    size = cases[key]["observed"]["unchanged"]["executed"]
    data["results"][key]["default"] = {
        "submitted": True,
        "kept": False,
        "edited_files": 1,
        "patch_sha256": "a" * 64,
        "native": None,
        "reason": "incomplete_grader_record",
        "partial": {
            "test_exit": 1,
            "executed": size,
            "invalid_lines": 1,
            "invalid_lines_sha256": "b" * 64,
        },
    }
    outcomes = report.summarize(data)["outcomes"]
    assert outcomes["measured_pairs"] == 3 and outcomes["unresolved"] == 1
    assert outcomes["possible_full_delta_pp"] == [-25, 0]


def test_bounds_match_exhaustive_completions() -> None:
    """An unknown verdict cannot change the other arm's already known result."""
    for slots in itertools.product((True, False, None), repeat=4):
        pairs: list[report.Pair] = [
            {arm: {"solved": value} for arm, value in zip(ARMS, slots[i : i + 2], strict=True) if value is not None}
            for i in (0, 2)
        ]
        possible = []
        for values in itertools.product(*[(False, True) if x is None else (x,) for x in slots]):
            possible.append((50 * (values[0] + values[2]), 50 * (values[1] + values[3])))
        measured = report.outcomes(pairs)
        for j, arm in enumerate(ARMS):
            scores = [s[j] for s in possible]
            assert measured["possible_full_percent"][arm] == [min(scores), max(scores)]
        deltas = [guided - original for original, guided in possible]
        assert measured["possible_full_delta_pp"] == [min(deltas), max(deltas)]


@pytest.mark.parametrize(
    "change",
    ["original", "reset", "oversize", "missing", "extra", "condition", "reason", "wrong_edit", "truncated", "kept"],
)
def test_do_not_silently_change_a_pair(change: str) -> None:
    data = recorded()
    results = data["results"]
    key = next(iter(results))
    audit = data["isolation"]
    if change == "original":
        data["plan_sha256"] = "b" * 64
    elif change == "reset":
        audit["server_reset_verified"] = True
    elif change == "oversize":
        audit["usage"][0]["cached_tokens"] = 2
    elif change == "missing":
        audit["usage"].pop()
    elif change == "extra":
        results["extra"] = {}
    elif change == "condition":
        del results[key]["default"]
    elif change == "reason":
        results[key]["default"]["reason"] = "unknown"
    elif change == "wrong_edit":
        results[key]["collection"]["kept"] = True
    elif change == "truncated":
        audit["usage"][0]["truncated"] = 1
    else:
        results[key]["default"]["kept"] = 0
    with pytest.raises(ValueError):
        report.summarize(data)


def test_check_compares_the_published_totals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(report, "DIRECTORY", tmp_path)
    rows = recorded()
    target = tmp_path / "summary.json"
    (tmp_path / "observations.json").write_bytes(encode(rows))
    exact = report.summarize(rows)
    target.write_bytes(encode(exact))
    assert report.main(["--check", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {"ok": True, **exact}
    exact["outcomes"]["wins"] = 1
    target.write_bytes(encode(exact))
    assert report.main(["--check", "--json"]) == 1
    assert capsys.readouterr().out == '{"ok":false}\n'
