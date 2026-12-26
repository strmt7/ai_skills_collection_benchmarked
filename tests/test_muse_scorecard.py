"""Replay and corruption tests of the shipped aggregate-only comparison."""

from __future__ import annotations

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
