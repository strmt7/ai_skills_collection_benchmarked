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
    assert sum(row["metrics"]["primary"]["measured_pairs"] for row in report.values()) == 110
    assert report["AIME 2025"]["metrics"]["primary"]["measured_pairs"] == 30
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
    assert any(label and "Formatting may explain" in label for label in labels)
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
    (tmp_path / "review.json").write_bytes((cards.REPORT / "review.json").read_bytes())
    monkeypatch.setattr(cards, "REPORT", tmp_path)
    assert cards.main([]) == 0
    target = tmp_path / "comparison.svg"
    target.write_bytes(b"edited")
    assert cards.main(["--check"]) == 1
    assert target.read_bytes() == b"edited"


def test_reject_cost_change_even_if_bars_match(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lines = (cards.REPORT / "measurements.csv").read_text(encoding="utf-8").splitlines()
    fields = lines[1].split(",")
    fields[-1] = str(int(fields[-1]) + 1)
    lines[1] = ",".join(fields)
    raw = ("\n".join(lines) + "\n").encode()
    assert cards.chart(cards.measure(raw)) == (cards.REPORT / "comparison.svg").read_bytes()
    (tmp_path / "measurements.csv").write_bytes(raw)
    (tmp_path / "review.json").write_bytes((cards.REPORT / "review.json").read_bytes())
    monkeypatch.setattr(cards, "REPORT", tmp_path)
    assert cards.main([]) == 1
    assert not (tmp_path / "comparison.svg").exists()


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


@pytest.mark.parametrize("kind", ["source", "dataset", "missing", "extra", "type", "changed", "truncation", "flag"])
def test_reject_inconsistent_math_export(tmp_path: Path, kind: str) -> None:
    directory = cards.REPORT.parent / "muse-aime"
    data = json.loads((directory / "grades.json").read_bytes())
    grades = data["grades_in_assignment_order"]
    if kind == "source":
        data["native_source"] = "unverified"
    elif kind == "dataset":
        data["dataset_revision"] = "changed"
    elif kind == "missing":
        grades.pop()
        data["truncated_in_assignment_order"].pop()
    elif kind == "extra":
        grades.append(False)
        data["truncated_in_assignment_order"].append(False)
    elif kind == "type":
        grades[0] = int(grades[0])
    elif kind == "changed":
        grades[-1] = not grades[-1]
    elif kind == "truncation":
        data["usage"]["collection"]["truncated"] += 1
    else:
        data["truncated_in_assignment_order"][1] = 1
    body = cards.encode(data)
    review = {"plan_sha256": cards.AIME_PLAN, "public_grades_sha256": cards.sha256(body)}
    (tmp_path / "review.json").write_bytes(cards.encode(review))
    path = tmp_path / "grades.json"
    path.write_bytes(body)
    with pytest.raises(ValueError):
        cards.math_report(path)


def test_math_table_matches_public_pairs() -> None:
    directory = cards.REPORT.parent / "muse-aime"
    data = json.loads((directory / "grades.json").read_bytes())
    grades = data["grades_in_assignment_order"]
    assert len(grades) == 60
    pairs = [grades[n : n + 2] if n % 4 == 0 else grades[n : n + 2][::-1] for n in range(0, 60, 2)]
    both, wins, losses, neither = [
        pairs.count(pair) for pair in ([True, True], [False, True], [True, False], [False, False])
    ]
    text = (directory / "README.md").read_text(encoding="utf-8")
    assert f"| {both} | {wins} | {losses} | {neither} |" in text
    a, b = both + losses, both + wins
    assert f"| {a}/30 ({100 * a / 30:.2f}%) | {b}/30 ({100 * b / 30:.2f}%) | {100 * (b - a) / 30:+.2f} |" in text
    flags = data["exploratory_format_checks"]
    for key in ("ascii_digits_only", "failed_last_digit_run_matches_target"):
        assert len(flags[key]) == len(grades)
        assert all(type(v) is bool for v in flags[key])
    baseline = [i if i % 4 == 0 else i + 1 for i in range(0, 60, 2)]
    guided = [i ^ 1 for i in baseline]
    matches = flags["failed_last_digit_run_matches_target"]
    assert not any(hit and passed for hit, passed in zip(matches, grades, strict=True))
    assert sum(matches[i] and grades[i ^ 1] for i in baseline) == wins == 9
    assert [sum(matches[i] for i in arm) for arm in (baseline, guided)] == [12, 1]
    assert [sum(flags["ascii_digits_only"][i] for i in arm) for arm in (baseline, guided)] == [7, 18]
    for subset in (pairs[::2], pairs[1::2]):
        cells = [subset.count(pair) for pair in ([True, True], [False, True], [True, False], [False, False])]
        assert "| " + " | ".join(map(str, cells)) + " |" in text
    for i, truncated in enumerate(data["truncated_in_assignment_order"]):
        if truncated:
            assert pairs[i // 2] == [False, False]
