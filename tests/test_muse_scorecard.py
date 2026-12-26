"""Replay and corruption tests of the shipped aggregate-only comparison."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import muse_scorecard as cards
import pytest


def test_published_comparison() -> None:
    report = cards.measure((cards.REPORT / "measurements.csv").read_bytes())
    assert len(cards.schedule()) == 80
    assert sum(item["metrics"]["primary"]["measured_pairs"] for item in report.values()) == 40
    assert all(item["metrics"]["primary"]["unresolved"] == 0 for item in report.values())
    svg = ET.fromstring(cards.chart(report))
    labels = [node.text for node in svg.iter("{http://www.w3.org/2000/svg}text")]
    assert all(family in labels for family in cards.FAMILIES)
    assert len([text for text in labels if text and text.endswith("%")]) == 12
    assert cards.main(["--check", "--json"]) == 0


def test_complete_chart_reconciles_every_pair() -> None:
    report = cards.all_studies()
    assert sum(row["metrics"]["primary"]["measured_pairs"] for row in report.values()) == 80
    for row in report.values():
        counts = row["outcomes"]
        score = row["metrics"]["primary"]
        assert min(counts.values()) >= 0
        assert sum(counts.values()) == score["measured_pairs"]
        assert counts["both_pass"] + counts["skill_only"] == score["collection"]
        assert counts["both_pass"] + counts["baseline_only"] == score["default"]
    assert cards.main(["--all-studies", "--check", "--json"]) == 0
    svg = ET.fromstring(cards.OVERVIEW.read_bytes())
    labels = [node.text for node in svg.iter("{http://www.w3.org/2000/svg}text")]
    assert all(family in labels for family in report)
    assert len([text for text in labels if text and text.endswith("%")]) == 2 * len(report)


@pytest.mark.parametrize("kind", ["extra", "missing", "wrong_arm", "over", "invalid", "unrelated", "split"])
def test_invalid_public_rows(kind: str) -> None:
    lines = (cards.REPORT / "measurements.csv").read_text(encoding="utf-8").splitlines()
    if kind == "missing":
        lines.pop()
    elif kind == "extra":
        lines.append(lines[-1])
    else:
        n = -1 if kind == "unrelated" else 1
        row = lines[n].split(",")
        if kind == "over":
            row[9] = "4097"
        elif kind == "wrong_arm":
            row[2] = "collection"
        elif kind == "invalid":
            row[3] = "2"
        elif kind == "split":
            row[3:5] = ["1", "0"]
        else:
            row[4] = "0"
        lines[n] = ",".join(row)
    with pytest.raises(ValueError):
        cards.measure("\n".join(lines).encode())


def test_detect_chart_drift(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "measurements.csv").write_bytes((cards.REPORT / "measurements.csv").read_bytes())
    monkeypatch.setattr(cards, "REPORT", tmp_path)
    assert cards.main([]) == 0
    target = tmp_path / "comparison.svg"
    target.write_bytes(b"edited")
    assert cards.main(["--check"]) == 1
    assert target.read_bytes() == b"edited"


@pytest.mark.parametrize("kind", ["source", "plan", "guide", "count", "grade", "percent", "alternate"])
def test_reject_inconsistent_writing_grades(kind: str, tmp_path: Path) -> None:
    _, folder, cohort, digest = cards.WRITING[0]
    original = cards.REPORT.parent / folder / "grades.json"
    data = json.loads(original.read_bytes())
    if kind == "source":
        data["native_source"] = "other"
    elif kind == "plan":
        data["plan_sha256"] = cards.WRITING[1][3]
    elif kind == "guide":
        data["guide_sha256"] = "0" * 64
    elif kind == "count":
        data["grades_in_assignment_order"].pop()
    elif kind == "grade":
        data["grades_in_assignment_order"][0][1] = 1
    elif kind == "percent":
        data["strict_instruction"]["percent"]["default"] = 100
    else:
        data["grades_in_assignment_order"].reverse()
    path = tmp_path / "grades.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    # Reordering can preserve every aggregate. Other cases exercise the checks after admission.
    review = json.loads(original.with_name("review.json").read_bytes())
    if kind != "alternate":
        review["public_grades_sha256"] = cards.sha256(path.read_bytes())
    path.with_name("review.json").write_text(json.dumps(review), encoding="utf-8")
    with pytest.raises(ValueError):
        cards.writing_report(path, cohort, digest)
