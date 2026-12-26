"""Verify the frozen strict-prompt comparison without access to any private text."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import _muse_pair as paired
import muse_ifeval as study
import pytest


def fixtures() -> list[dict[str, Any]]:
    return [
        {"key": i, "instruction_id_list": ["a", "b", "c"], "kwargs": [{}, {}, {}], "prompt": f"Write example {i}"}
        for i in range(study.COUNT)
    ]


@pytest.fixture
def plan(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    monkeypatch.setattr(paired, "MODEL_SHA256", study.sha256(b"test"))
    return study.campaign(fixtures(), b"guide", "test")[0]


def test_assignment_matches_identical_prompt(plan: dict[str, Any]) -> None:
    rows = fixtures()
    actual, bodies = study.campaign(rows, b"guide", "test")
    assert actual == plan
    assert len(bodies) == len(set(bodies)) == 24
    for i, slot in enumerate(actual["schedule"]):
        expected = "default" if i % 4 in (0, 3) else "collection"
        assert slot["condition"] == expected
        assert slot["position"] == i + 1
        assert slot["key"] == i // 2
        assert study.sha256(bodies[i]) == slot["request_sha256"]
        raw = json.loads(bodies[i])
        prefix = "guide\n\n" if expected == "collection" else ""
        assert raw.pop("messages") == [{"role": "user", "content": prefix + rows[i // 2]["prompt"]}]
        assert raw == actual["options"]


def test_prompt_and_constraint_denominators(plan: dict[str, Any]) -> None:
    grades = [[True, True, True] for _ in range(24)]
    grades[0] = [False, False, False]
    grades[2] = [False, True, True]
    report = study.summarize(grades, plan)
    p = report["strict_prompt"]
    assert (p["wins"], p["losses"], p["ties"], p["delta_pp"]) == (1, 1, 10, 0)
    assert p["percent"] == {"default": 91.67, "collection": 91.67}
    c = report["strict_instruction"]
    assert c["counts"] == {"default": 33, "collection": 35}
    assert c["assigned_per_condition"] == 36 and c["delta_pp"] == 5.56


@pytest.mark.parametrize("bad", ["missing", "partial", "extra", "coerced"])
def test_reject_incomplete_or_invalid_grades(plan: dict[str, Any], bad: str) -> None:
    grades: list[Any] = [[True] * 3 for _ in range(24)]
    if bad == "missing":
        grades.pop()
    elif bad == "partial":
        grades[0] = [True]
    elif bad == "extra":
        grades.append([True] * 3)
    else:
        grades[0] = [1, True, False]
    with pytest.raises(ValueError):
        study.summarize(grades, plan)


def test_disagreement_in_native_results() -> None:
    def native(example: Any, record: dict[str, str]) -> Any:
        assert record == {"Write example 0": "attempt"}
        return SimpleNamespace(follow_all_instructions=True, follow_instruction_list=[True, False, True])

    scorer = SimpleNamespace(InputExample=SimpleNamespace, test_instruction_following_strict=native)
    with pytest.raises(ValueError, match="native grade"):
        study.strict(scorer, fixtures()[0], "attempt")


def test_reject_missing_assets(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(OSError):
        study.select(tmp_path)
    assert (
        study.main(
            [
                "--directory",
                str(tmp_path),
                "--assets",
                str(tmp_path),
                "--tokenizers",
                str(tmp_path),
                "freeze",
                "--model-file",
                str(tmp_path / "private-model"),
            ]
        )
        == 1
    )
    assert "private-model" not in capsys.readouterr().out


def test_invalid_prompt(plan: dict[str, Any]) -> None:
    rows = fixtures()
    rows[0]["key"] = rows[1]["key"]
    with pytest.raises(ValueError):
        study.campaign(rows, b"guide", "test")
    rows = fixtures()
    rows[0]["instruction_id_list"].pop()
    with pytest.raises(ValueError):
        study.campaign(rows, b"guide", "test")


def test_published_results(plan: dict[str, Any]) -> None:
    report = study.ROOT / "artifacts/research/2026-12-26/muse-ifeval"
    data = json.loads((report / "grades.json").read_bytes())
    assert data["native_source"] == study.SOURCE
    assert data["guide_sha256"] == study.sha256(study.GUIDE.read_bytes())
    grades = data["grades_in_assignment_order"]
    summary = study.summarize(grades, plan)
    assert summary["strict_prompt"] == data["strict_prompt"]
    assert summary["strict_instruction"] == data["strict_instruction"]
    text = (report / "README.md").read_text(encoding="utf-8")
    for row, n in [(data["strict_prompt"], 12), (data["strict_instruction"], 36)]:
        counts = row.get("counts", row)
        rates = [f"{counts[k]}/{n} ({row['percent'][k]:.2f}%)" for k in study.ARMS]
        assert f"| {rates[0]} | {rates[1]} | {row['delta_pp']:+.2f} |" in text
    assert data["strict_prompt"]["unresolved"] == 0
