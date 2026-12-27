"""Control records for the installed-guide report. Never score these as model replies."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
import report_muse_installed as report
import report_muse_lookup as early_report


@pytest.fixture
def evidence(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    protocol, assignments, cases = report.study.cohort(report.PLANS)
    offers = [{"name": "example", "wrapper_sha256": "a" * 64, "guide_sha256": "b" * 64}]
    monkeypatch.setattr(report, "OFFERS", report.sha256(report.encode(offers)))
    rows = {}
    usage = {"prompt_tokens": 3, "generated_tokens": 2, "cached_tokens": 1, "truncated": False}
    for i, (task, plan) in enumerate(protocol["plans"].items()):
        result: dict[str, Any] = {}
        row = {
            "plan_sha256": plan,
            "records_sha256": str(i) * 64,
            "first": assignments[task]["first"],
            "usage": [usage.copy() for _ in range(6)],
            "readiness_cached_tokens": 0,
            "server_reset_verified": False,
            "results": result,
        }
        case = cases[task]
        inputs = case["inputs"]
        for arm in report.ARMS:
            offered = arm == "collection"
            win = i < 2 if offered else i in {0, 2}
            result[arm] = {
                "selection": "delivered" if offered else "unavailable",
                "delivered": offers[0].copy() if offered else None,
                "navigation": {
                    "requested": 1,
                    "recognized": 1,
                    "matched": 1,
                    "requested_windows": 2,
                    "shown_files": 1,
                    "shown_bytes": 500,
                },
                "draft": {"applicable": True, "searched": 1, "unmatched": 1},
                "kept": True,
                "submitted": True,
                "patch_sha256": "c" * 64,
                "edited_files": 1,
                "native": deepcopy(case["observed"]["reference" if win else "unchanged"]),
                "fix_cases": {"PASSED" if win else "FAILED": inputs["fail_to_pass"]},
                "preservation_cases": {"PASSED": inputs["pass_to_pass"]},
            }
        rows[task] = row
    return {"offers": offers, "issues": rows}


def test_order_and_nonactivation(evidence: dict[str, Any]) -> None:
    for row in evidence["issues"].values():
        row["usage"][0]["truncated"] = True
        if row["first"] == "collection":
            row["results"]["collection"].update(selection="omitted", delivered=None)
    result = report.summarize(evidence)
    assert (result["population"], result["assigned"], result["held"]) == (10, 4, 6)
    assert result["outcomes"]["percent"] == {"default": 50, "collection": 50}
    assert [result["outcomes"][k] for k in ("wins", "losses", "ties")] == [1, 1, 2]
    collection = result["diagnostics"]["collection"]
    assert collection["omitted"] == collection["delivered"] == collection["truncated"] == 2
    assert collection["generated_tokens"] == 24 and collection["prompt_tokens"] == 36
    assert result["diagnostics"]["default"]["truncated"] == 2


def test_rejections_count_even_if_other_drafts_apply(evidence: dict[str, Any]) -> None:
    rows = list(evidence["issues"].values())
    guided = rows[0]["results"]["collection"]
    rows[1]["results"]["collection"].update(draft={"applicable": False, "reason": "format"}, kept=False)
    for field in ("patch_sha256", "edited_files", "fix_cases", "preservation_cases"):
        del guided[field]
    guided.update(submitted=False, native=None, reason="empty", kept=False, selection="invalid", delivered=None)
    result = report.summarize(evidence)
    assert result["outcomes"]["percent"]["collection"] == 25
    assert result["outcomes"]["measured_pairs"] == 4
    assert result["both_grades_available"]["issues"] == 3
    stats = result["diagnostics"]["collection"]
    assert stats["invalid"] == stats["lost_submissions"] == stats["recovered_submissions"] == 1
    guided.update(draft={"applicable": False, "reason": "empty"}, kept=True)
    assert report.summarize(evidence)["diagnostics"]["collection"]["lost_submissions"] == 0


@pytest.mark.parametrize(
    "failure",
    [
        "cohort",
        "offer",
        "ordering",
        "reuse",
        "plan",
        "profile",
        "delivery",
        "guide",
        "baseline",
        "navigation",
        "evidence",
        "verdict",
        "selection",
        "truncation",
        "cache",
        "count",
        "draft",
        "kept",
        "token",
        "missing",
    ],
)
def test_changed_record_fails(evidence: dict[str, Any], failure: str) -> None:
    rows = evidence["issues"]
    row, other, *_ = rows.values()
    result = row["results"]["collection"]
    if failure == "cohort":
        rows.pop(next(iter(rows)))
    elif failure == "offer":
        evidence["offers"][0]["name"] = "unlisted"
    elif failure == "ordering":
        row["first"] = report.ARMS[1 - report.ARMS.index(row["first"])]
    elif failure == "reuse":
        row["records_sha256"] = other["records_sha256"]
    elif failure == "plan":
        row["plan_sha256"] = other["plan_sha256"]
    elif failure == "profile":
        row["server_reset_verified"] = True
    elif failure == "delivery":
        result["delivered"] = None
    elif failure == "guide":
        result["delivered"]["wrapper_sha256"] = "e" * 64
    elif failure == "baseline":
        row["results"]["default"]["delivered"] = result["delivered"]
    elif failure == "navigation":
        result["navigation"]["requested_windows"] = 7
    elif failure == "evidence":
        result["preservation_cases"]["PASSED"] -= 1
    elif failure == "verdict":
        result["native"]["resolved"] = False
    elif failure == "selection":
        result["selection"] = "omitted"
    elif failure == "truncation":
        row["usage"][1]["truncated"] = 0
    elif failure == "cache":
        row["usage"][0]["cached_tokens"] = 4
    elif failure == "count":
        row["usage"].pop()
    elif failure == "draft":
        result["draft"]["unmatched"] = 2
    elif failure == "kept":
        result["draft"] = {"applicable": False, "reason": "format"}
    elif failure == "token":
        row["usage"][0]["generated_tokens"] = report.MAX_TOKENS + 1
    else:
        del row["results"]["default"]
    with pytest.raises(ValueError):
        report.summarize(evidence)


def test_common_cases_exclude_unilateral_and_incomplete_grades(evidence: dict[str, Any]) -> None:
    first, second, third, fourth = [row["results"] for row in evidence["issues"].values()]
    first["default"].update(native=None, reason="incomplete_grader_record")
    second["collection"].update(native=None, reason="incomplete_grader_record")
    failed = fourth["collection"]
    failed["preservation_cases"]["PASSED"] -= 2
    failed["preservation_cases"].update(ERROR=1, SKIPPED=1)
    failed["native"]["statuses"]["PASSED"] -= 2
    failed["native"]["statuses"].update(ERROR=1, SKIPPED=1)
    summary = report.summarize(evidence)
    assert summary["outcomes"]["unresolved"] == 2
    common = summary["both_grades_available"]
    assert common["issues"] == 2
    assert common["previously_passing"] == sum(
        sum(result["default"]["preservation_cases"].values()) for result in (third, fourth)
    )
    assert common["required_fixes"] == sum(sum(result["default"]["fix_cases"].values()) for result in (third, fourth))
    assert common["by_arm"]["default"]["fixes"] == third["default"]["fix_cases"]["PASSED"]
    assert common["by_arm"]["collection"] == {"fixes": 0, "regressions": 1, "skipped_existing": 1}


def test_published_report_matches_the_complete_cohort(capsys: pytest.CaptureFixture[str]) -> None:
    assert report.main(["--check", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["assigned"] + data["held"] == data["population"]
    assert data["outcomes"]["measured_pairs"] + data["outcomes"]["unresolved"] == data["assigned"]


def test_cli_checks_published_arithmetic(
    evidence: dict[str, Any], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(report, "DIRECTORY", tmp_path)
    (tmp_path / "observations.json").write_bytes(report.encode(evidence))
    (tmp_path / "summary.json").write_bytes(report.encode(report.summarize(evidence)))
    assert report.main(["--check", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    (tmp_path / "summary.json").write_bytes(b"{}")
    assert report.main(["--check", "--json"]) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}


@pytest.fixture
def early(evidence: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    plans, _, _ = early_report.lookup.cohort(early_report.PLANS)
    binding = {"route": {"stage": "navigate"}, "offers": evidence["offers"]}
    monkeypatch.setattr(early_report, "ROUTE", report.sha256(report.encode(binding)))
    for key, row in evidence["issues"].items():
        row["plan_sha256"] = plans["plans"][key]
        row["same"] = dict.fromkeys(early_report.STEPS, False)
        row["edit_checks"] = {arm: {"draft": "applicable", "final": "applicable"} for arm in report.ARMS}
    return {**binding, "issues": evidence["issues"]}


def test_early_comparison_keeps_losses_and_context_changes(early: dict[str, Any]) -> None:
    first = next(iter(early["issues"].values()))
    first["same"].update(lookup_reply=True, draft_request=True)
    stats = early_report.summarize(early)
    assert (stats["outcomes"]["wins"], stats["outcomes"]["losses"], stats["outcomes"]["ties"]) == (1, 1, 2)
    assert stats["same"]["draft_request"] == 1
    assert stats["same"]["review_request"] == 0
    assert stats["diagnostics"]["collection"]["matched"] == 4


@pytest.mark.parametrize(
    "bad", ["route", "omitted", "diagnosis", "lookup", "draft", "review", "value", "final", "patch"]
)
def test_impossible_route_or_feedback(early: dict[str, Any], bad: str) -> None:
    row = next(iter(early["issues"].values()))
    collection = row["results"]["collection"]
    if bad == "route":
        early["route"]["stage"] = "draft"
    elif bad == "omitted":
        collection.update(selection="omitted", delivered=None)
    elif bad == "diagnosis":
        row["edit_checks"]["default"]["draft"] = "oversize"
    elif bad == "lookup":
        row["same"]["lookup_reply"] = True
    elif bad == "draft":
        row["same"].update(draft_request=True, draft_reply=True, submission=True)
    elif bad == "review":
        row["same"]["review_reply"] = True
        collection["kept"] = False
    elif bad == "final":
        row["same"]["submission"] = True
    elif bad == "patch":
        row["same"].update(submission=True, draft_reply=True, review_request=True, draft_request=True)
        collection["patch_sha256"] = "f" * 64
    else:
        row["same"]["lookup_reply"] = 0
    with pytest.raises(ValueError):
        early_report.summarize(early)


def test_partial_replay_and_output_privacy(
    tmp_path: Path, early: dict[str, Any], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(early_report, "DIRECTORY", tmp_path)
    (tmp_path / "observations.json").write_bytes(report.encode(early))
    (tmp_path / "summary.json").write_bytes(report.encode(early_report.summarize(early)))
    assert early_report.main(["--check", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["private_replay"] is False
    assert early_report.main(["--json", "--controls", str(tmp_path)]) == 1
    assert capsys.readouterr().out == '{"ok":false}\n'
    paths = [arg for option in early_report.PRIVATE for arg in ("--" + option.replace("_", "-"), str(tmp_path))]
    monkeypatch.setattr(early_report.evidence, "collect", lambda *a, **k: early)
    assert early_report.main(["--check", "--json", *paths]) == 0
    assert json.loads(capsys.readouterr().out)["private_replay"] is True
    monkeypatch.setattr(early_report.evidence, "collect", lambda *a, **k: {"invalid": str(tmp_path)})
    assert early_report.main(["--json", *paths]) == 1
    assert capsys.readouterr().out == '{"ok":false}\n'


@pytest.mark.parametrize("kind", ["encoding", "inventory"])
def test_missing_cases_remain_unresolved_in_full_cohort(early: dict[str, Any], kind: str) -> None:
    issue = next(iter(early["issues"].values()))
    outcome = issue["results"]["default"]
    size = outcome["native"]["executed"]
    gap: dict[str, Any] = {"executed": size, "test_exit": 1}
    if kind == "encoding":
        gap.update(invalid_lines=1, invalid_lines_sha256="b" * 64)
    else:
        gap.update(
            parsed=size - 1,
            publisher_resolved=False,
            missing_fixes=0,
            missing_preservation=1,
            statuses={"FAILED": size - 1},
            case_status_sha256="a" * 64,
        )
    outcome.update(native=None, reason="incomplete_grader_record", partial=gap)
    for field in ("fix_cases", "preservation_cases"):
        del outcome[field]
    result = early_report.summarize(early)
    assert result["outcomes"]["measured_pairs"] == 3 and result["outcomes"]["unresolved"] == 1
    assert result["both_grades_available"]["issues"] == 3
    if kind == "encoding":
        gap["publisher_resolved"] = False
    else:
        gap["missing_preservation"] = 0
    with pytest.raises(ValueError):
        early_report.summarize(early)
