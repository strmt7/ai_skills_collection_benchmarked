"""Control cases for the public repair report. These fixtures never count as observations."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
import report_muse_navigation as report


def test_published_results_match_the_frozen_cohort() -> None:
    assert report.main(["--check", "--json"]) == 0


def patch(outcome: dict[str, Any], inputs: dict[str, Any]) -> dict[str, Any]:
    return {
        "submitted": True,
        "patch_sha256": "a" * 64,
        "edited_files": 1,
        "native": deepcopy(outcome),
        "fix_cases": {"PASSED" if outcome["resolved"] else "FAILED": inputs["fail_to_pass"]},
        "preservation_cases": {"PASSED": inputs["pass_to_pass"]},
    }


@pytest.fixture
def rows() -> dict[str, Any]:
    inputs = json.loads(report.study.publisher.NAVIGATION_REPORT.read_bytes())["cases"]
    plans = json.loads(report.study.MANIFEST.read_bytes())
    records = {}
    for i, (key, case) in enumerate(inputs.items()):
        results = {}
        for arm in report.ARMS:
            status = (
                "reference" if (arm == "collection" and i < 2) or (arm == "default" and i in (0, 2)) else "unchanged"
            )
            results[arm] = {
                "navigation": {"requested": 5, "recognized": 4, "matched": 1, "shown_files": 2},
                "reference_files_shown": 1,
                **patch(case["observed"][status], case["inputs"]),
            }
        records[key] = {
            "first": report.ARMS[i % 2],
            "records_sha256": f"{i:064x}",
            "plan_sha256": plans[key],
            "reference": {"mentioned": 1, "available": 1, "lexical": 0},
            "regions": {"hunks": 2, "lexical": 1, "default": 1, "collection": 2},
            "results": results,
        }
    return records


def test_paired_percentage_counts_issues_once(rows: dict[str, Any]) -> None:
    result = report.summarize(rows)
    outcomes = result["outcomes"]
    assert outcomes["percent"] == {"default": 28.57, "collection": 28.57}
    assert [outcomes[key] for key in ("wins", "losses", "both", "neither")] == [1, 1, 1, 4]
    assert result["reference_files"] == {"mentioned": 7, "available": 7, "lexical": 0}
    assert result["diagnostics"]["default"]["native_verdicts"] == 7
    assert result["complete_context_regions"] == {"hunks": 14, "lexical": 7, "default": 7, "collection": 14}


def test_excess_regions_are_rejected(rows: dict[str, Any]) -> None:
    next(iter(rows.values()))["regions"]["default"] = 3
    with pytest.raises(ValueError):
        report.summarize(rows)


def test_rejection_and_missing_grade_use_different_denominators(rows: dict[str, Any]) -> None:
    row = list(rows.values())[1]["results"]["collection"]
    for field in ("patch_sha256", "edited_files", "fix_cases", "preservation_cases"):
        del row[field]
    row.update(submitted=False, reason="empty", native=None)
    rejected = report.summarize(rows)
    assert rejected["outcomes"]["delta_pp"] == -14.29
    assert rejected["outcomes"]["measured_pairs"] == 7
    assert rejected["diagnostics"]["collection"]["no_submission"] == 1
    row.update(submitted=True, edited_files=1, patch_sha256="b" * 64, reason="incomplete_grader_record")
    missing = report.summarize(rows)
    assert missing["outcomes"]["measured_pairs"] == 6
    assert missing["outcomes"]["possible_full_delta_pp"] == [-28.57, 0.0]
    assert missing["diagnostics"]["collection"]["unresolved"] == 1


def test_report_preserves_native_skip_semantics(rows: dict[str, Any]) -> None:
    first = next(iter(rows.values()))["results"]["default"]
    for counts in (first["preservation_cases"], first["native"]["statuses"]):
        counts["PASSED"] -= 1
        counts["SKIPPED"] = 1
    result = report.summarize(rows)
    assert result["outcomes"]["both"] == 1
    assert result["diagnostics"]["default"]["skipped"] == 1


@pytest.mark.parametrize(
    "error", ["missing", "reordered", "first", "plan", "receipt", "grade", "tests", "lookup", "path"]
)
def test_missing_or_changed_records_fail(rows: dict[str, Any], error: str) -> None:
    first, second = list(rows.values())[:2]
    answer = first["results"]["default"]
    if error == "missing":
        rows.popitem()
    elif error == "reordered":
        rows = dict(reversed(rows.items()))
    elif error == "first":
        first["first"] = "collection"
    elif error == "plan":
        first["plan_sha256"] = second["plan_sha256"]
    elif error == "receipt":
        first["records_sha256"] = second["records_sha256"]
    elif error == "grade":
        answer["native"]["resolved"] = False
    elif error == "tests":
        answer["fix_cases"] = {}
    elif error == "lookup":
        answer["navigation"]["matched"] = 5
    else:
        answer["reference_files_shown"] = 2
    with pytest.raises(ValueError):
        report.summarize(rows)


def test_cli_catches_stale_totals(
    rows: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(report, "DIRECTORY", tmp_path)
    (tmp_path / "observations.json").write_bytes(report.encode(rows))
    (tmp_path / "summary.json").write_bytes(report.encode(report.summarize(rows)))
    assert report.main(["--check", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    (tmp_path / "summary.json").write_text("{}", encoding="ascii")
    assert report.main(["--check", "--json"]) == 1
    assert not json.loads(capsys.readouterr().out)["ok"]
