"""Reconcile the public IFEval controls without requiring the external grader."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import check_ifeval_coverage as check
import pytest


def test_full_frame_control_totals() -> None:
    report = json.loads(check.RESULT.read_bytes())
    assert report["source_revision"] == check.study.SOURCE
    assert report["input_sha256"] == check.study.FRAME
    assert report["packages"] == check.study.PACKAGES
    assert report["publisher_tests_passed"] == 48
    assert report["model_invocations"] == report["blank_requirements_accepted"] == 0
    counts = report["by_type"]
    assert len(counts) == report["instruction_types"] == 25
    assert all(0 <= item["numeric_accepted"] <= item["total"] for item in counts.values())
    assert sum(item["total"] for item in counts.values()) == report["instructions"] == 834
    assert sum(item["numeric_accepted"] for item in counts.values()) == 239
    assert report["prompts"] == 541 and report["numeric_prompts_accepted"] == 96
    assert report["numeric_language_only_prompts_accepted"] == 17
    assert counts[check.LANGUAGE] == {"total": 31, "numeric_accepted": 31}
    # Independently recomputed from Google's evaluation_main strict JSONL.
    assert report["numeric_instruction_grades_sha256"] == (
        "3670bf3e0ffb33742700b5603a3fafdae5d55f190a0985ad2518afc6cb0edf5f"
    )


def test_control_preserves_prompt_grouping(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = [
        {"instruction_id_list": [check.LANGUAGE], "kwargs": [{"language": "fr"}]},
        {"instruction_id_list": [check.LANGUAGE, "other"], "kwargs": [{"language": "fr"}, {}]},
    ]

    def grade(_scorer: object, row: dict[str, Any], text: str) -> list[bool]:
        return [bool(text) and kind == check.LANGUAGE for kind in row["instruction_id_list"]]

    monkeypatch.setattr(check.study, "strict", grade)
    observed = check.exercise(None, rows)
    assert observed["numeric_prompts_accepted"] == observed["numeric_language_only_prompts_accepted"] == 1
    assert observed["requested_languages"] == 1
    assert observed["by_type"][check.LANGUAGE]["numeric_accepted"] == 2
    monkeypatch.setattr(check.study, "strict", lambda *_: [True])
    with pytest.raises(ValueError, match="blank control"):
        check.exercise(None, rows)


def test_reject_modified_publisher_suite(tmp_path: Path) -> None:
    scorer = SimpleNamespace(__file__=str(tmp_path / "scorer.py"))
    (tmp_path / "instructions_test.py").write_text("raise AssertionError()", encoding="utf-8")
    with pytest.raises(ValueError):
        check.original_tests(tmp_path, scorer)


def test_check_compares_full_result(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    args = ["--assets", "private", "--tokenizers", "private", "--check", "--json"]
    report = json.loads(check.RESULT.read_bytes())
    monkeypatch.setattr(check, "observe", lambda *_: report)
    assert check.main(args) == 0
    assert json.loads(capsys.readouterr().out) == {"ok": True, **report}
    report["numeric_prompts_accepted"] += 1
    assert check.main(args) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}
