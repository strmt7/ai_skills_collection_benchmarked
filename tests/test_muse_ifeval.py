"""Verify the frozen strict-prompt comparison without access to any private text."""

from __future__ import annotations

import json
from argparse import Namespace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import _muse_pair as paired
import muse_ifeval as study
import pytest


def fixtures(count: int = study.COUNT) -> list[dict[str, Any]]:
    return [
        {"key": i, "instruction_id_list": ["a", "b", "c"], "kwargs": [{}, {}, {}], "prompt": f"Write example {i}"}
        for i in range(count)
    ]


@pytest.fixture
def plan(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    monkeypatch.setattr(paired, "MODEL_SHA256", study.sha256(b"test"))
    return study.campaign(fixtures(), b"guide", "test")[0]


def test_disjoint_cohorts_cover_the_eligible_frame(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rows = fixtures(541)
    for i, row in enumerate(rows[40:]):
        row["instruction_id_list"] = [["a"], ["b", "c", "language:x"], ["change_case:english_x", "d", "e"]][i % 3]
    target = tmp_path / "input_data.jsonl"

    def save_frame() -> None:
        raw = b"".join(study.encode(row) + b"\n" for row in reversed(rows))
        target.write_bytes(raw)
        monkeypatch.setattr(study, "FRAME", study.sha256(raw))

    save_frame()
    ordered = sorted(rows[:40], key=lambda x: study.sha256(f"parallel-constraints-v1/{x['key']}".encode()))
    assert study.select(tmp_path) == ordered[:12]
    assert study.select(tmp_path, study.FOLLOWUP) == ordered[12:]
    rows[0]["key"] = rows[1]["key"]
    save_frame()
    with pytest.raises(ValueError, match="frame"):
        study.select(tmp_path, study.FOLLOWUP)


def test_cohort_cli_and_followup_schedule(monkeypatch: pytest.MonkeyPatch) -> None:
    opts = ["--assets", "assets", "--directory", "out", "--tokenizers", "resources"]
    action = ["freeze", "--model-file", "id"]
    parse = study.build_parser().parse_args
    assert parse(opts + action).cohort == "pilot"
    cohort = study.COHORTS[parse(opts + ["--cohort", "followup"] + action).cohort]
    monkeypatch.setattr(paired, "MODEL_SHA256", study.sha256(b"test"))
    guide = cohort.guide.read_bytes()
    rows = fixtures(28)
    frozen, bodies = study.campaign(rows, guide, "test", cohort)
    assert frozen["skill"] == "budgeted-writing"
    assert frozen["guide_sha256"] == study.sha256(guide) != study.sha256(study.GUIDE.read_bytes())
    assert len(set(bodies)) == len(bodies) == 56
    assert [s["condition"] for s in frozen["schedule"]] == ["default", "collection", "collection", "default"] * 14
    grades = [[True] * 3 for _ in bodies]
    grades[-1][0] = False
    report = study.summarize(grades, frozen)
    assert report["strict_prompt"]["delta_pp"] == 3.57
    assert report["strict_instruction"]["counts"] == {"default": 83, "collection": 84}
    with pytest.raises(ValueError, match="sample"):
        study.campaign(rows, guide, "test")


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


@pytest.mark.parametrize("cohort", ["pilot", "followup"])
def test_frozen_plan_rejects_another_cohort(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, cohort: str) -> None:
    monkeypatch.setattr(paired, "MODEL_SHA256", study.sha256(b"test"))
    monkeypatch.setattr(study, "qualify", lambda scorer: None)
    monkeypatch.setattr(study, "select", lambda assets, c: fixtures(40)[c.start : c.stop])
    monkeypatch.setattr(study, "strict", lambda scorer, row, text: [False] * 3)
    model = tmp_path / "model"
    model.write_bytes(b"test")
    args = Namespace(cohort=cohort, assets=tmp_path, action="freeze", model_file=model, directory=tmp_path / "frozen")
    saved = study.run(args, None)
    args.action = "progress"
    args.responses = tmp_path
    args.plan_sha256 = saved["plan_sha256"]
    progress = study.run(args, None)
    assert progress["missing_positions"] == list(range(1, saved["requests"] + 1))
    args.cohort = "pilot" if cohort == "followup" else "followup"
    with pytest.raises(ValueError, match="Plan mismatch"):
        study.run(args, None)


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


@pytest.mark.parametrize(("folder", "cohort"), [("muse-ifeval", study.PILOT), ("muse-ifeval-followup", study.FOLLOWUP)])
def test_published_results(folder: str, cohort: study.Cohort, monkeypatch: pytest.MonkeyPatch) -> None:
    report = study.ROOT / "artifacts/research/2026-12-26" / folder
    size = cohort.stop - cohort.start
    guide = cohort.guide.read_bytes()
    monkeypatch.setattr(paired, "MODEL_SHA256", study.sha256(b"test"))
    plan, _ = study.campaign(fixtures(size), guide, "test", cohort)
    data = json.loads((report / "grades.json").read_bytes())
    assert data["native_source"] == study.SOURCE
    assert data["guide_sha256"] == study.sha256(guide)
    grades = data["grades_in_assignment_order"]
    summary = study.summarize(grades, plan)
    assert summary["strict_prompt"] == data["strict_prompt"]
    assert summary["strict_instruction"] == data["strict_instruction"]
    text = (report / "README.md").read_text(encoding="utf-8")
    for row, n in [(data["strict_prompt"], size), (data["strict_instruction"], 3 * size)]:
        counts = row.get("counts", row)
        rates = [f"{counts[k]}/{n} ({row['percent'][k]:.2f}%)" for k in study.ARMS]
        assert f"| {rates[0]} | {rates[1]} | {row['delta_pp']:+.2f} |" in text
    assert data["strict_prompt"]["unresolved"] == 0
    if cohort == study.FOLLOWUP:
        flags = data["truncated_in_assignment_order"]
        assert all(type(v) is bool for v in flags)
        pairs = list(zip(plan["schedule"], flags, strict=True))
        for arm in study.ARMS:
            assert sum(v for s, v in pairs if s["condition"] == arm) == data["usage"][arm]["truncated"]
