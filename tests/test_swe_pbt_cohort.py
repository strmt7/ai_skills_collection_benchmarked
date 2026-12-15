"""Verify that task comparisons never silently discard mismatched assignments."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import check_swe_pbt_cohort as cohort
import pytest


def fingerprint(rows: list[str]) -> str:
    return hashlib.sha256(("\n".join(sorted(rows)) + "\n").encode("ascii")).hexdigest()


@pytest.fixture
def inputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path, Path]:
    selected, verified, lite = (tmp_path / key for key in ("selection", "verified", "lite"))
    names = ["Org__alpha-1", "Org__beta-2", "Org__gamma-3"]
    selected.write_bytes("\r\n".join(names[:2]).encode())
    verified.write_bytes(("\n".join(reversed(names)) + "\n").encode())
    lite.write_bytes((names[0] + "\n").encode())
    monkeypatch.setattr(cohort, "SELECTION", fingerprint(names[:2]))
    monkeypatch.setattr(cohort, "SPLITS", {fingerprint(names): "Verified", fingerprint(names[:1]): "Lite"})
    return selected, verified, lite


def test_full_frame_is_order_and_newline_independent(inputs: tuple[Path, Path, Path], tmp_path: Path) -> None:
    selected, verified, _ = inputs
    grading = tmp_path / "reordered"
    grading.write_bytes(b"Org__alpha-1\r\nOrg__gamma-3\r\nOrg__beta-2")
    result = cohort.compare(selected, verified, grading)
    assert result["ok"] and not result["errors"]
    assert result["scope_of_plan"] == "full"
    assert result["planned"] == result["common"] == result["selected"] == 2
    assert result["membership_sha256"]["plan"] == result["membership_sha256"]["common"] == cohort.SELECTION


def test_subsets_are_explicit_and_never_justify_switching_splits(inputs: tuple[Path, Path, Path]) -> None:
    selected, verified, lite = inputs
    mixed = cohort.compare(selected, verified, lite)
    assert not mixed["ok"] and mixed["common"] == 1 and mixed["planned"] == 2
    assert mixed["stages"]["grading"] == {"split": "Lite", "available": 1, "missing": 1}
    restricted = cohort.compare(selected, verified, lite, plan=lite)
    assert not restricted["ok"] and restricted["planned"] == restricted["common"] == 1
    assert restricted["errors"] == ["Generation and grading use different splits"]
    aligned = cohort.compare(selected, lite, lite, plan=lite)
    assert aligned["ok"] and aligned["scope_of_plan"] == "subset" and aligned["excluded"] == 1
    assert not cohort.compare(selected, verified, verified, plan=verified)["ok"]


def test_membership_is_bound_even_if_counts_match(inputs: tuple[Path, Path, Path]) -> None:
    selected, verified, _ = inputs
    verified.write_bytes(verified.read_bytes().replace(b"gamma", b"delta"))
    result = cohort.compare(selected, verified, verified)
    assert result["common"] == result["planned"] and not result["ok"]
    assert len(result["errors"]) == 2
    selected.write_bytes(selected.read_bytes().replace(b"alpha", b"Alpha"))
    assert any("Selection" in entry for entry in cohort.compare(selected, verified, verified)["errors"])


@pytest.mark.parametrize(
    "content",
    [b"", b"\n", b"a__b-1\n\n", b"a__b-1\na__b-1", b"a__b-1 ", b"a__b-1\r", b"\xff", b"x" * (128 * 1024 + 1)],
)
def test_invalid_inputs_are_reported_together_without_disclosing_records(
    inputs: tuple[Path, Path, Path], content: bytes, capsys: pytest.CaptureFixture[str]
) -> None:
    selected, verified, lite = inputs
    selected.write_bytes(content)
    lite.unlink()
    args = ["--json", "--selection", str(selected), "--generation", str(verified), "--grading", str(lite)]
    assert cohort.main(args) == 1
    raw = capsys.readouterr().out
    result = json.loads(raw)
    assert len(result["errors"]) == 2 and not result["ok"]
    assert str(lite) not in raw and "a__b-1" not in raw


def test_console_result_is_a_gate(inputs: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str]) -> None:
    selected, verified, lite = inputs
    args = ["--selection", str(selected), "--generation", str(verified), "--grading"]
    assert cohort.main([*args, str(verified)]) == 0
    assert "2 of 2" in capsys.readouterr().out
    assert cohort.main([*args, str(lite)]) == 1
    assert "1 of 2" in capsys.readouterr().out
