"""Independent task exposure controls. Examples here are synthetic and never count as model results."""

from __future__ import annotations

import json
from argparse import Namespace
from pathlib import Path
from typing import Any

import check_muse_exposure as exposure
import pytest


@pytest.fixture
def inventory(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[str, list[str]]:
    ids = {
        "bigcodebench": ["BigCodeBench/11"],
        "aime": ["2025/0", "2026/1"],
        "bbh": ["group/3"],
        "gsm8k": ["test.jsonl/10"],
        "humaneval": ["HumanEval/0", "HumanEval/1", "HumanEval/2"],
        "mbpp": ["Mbpp/8", "Mbpp/9", "Mbpp/10"],
        "ifeval": ["1", "2"],
        "swe-bench": ["issue-2", "issue-1"],
        "testeval": ["10"],
        "skillsbench": ["dialogue-parser"],
    }
    monkeypatch.setattr(exposure.libraries, "prompts", lambda path: {"BigCodeBench/11": "complete"})
    monkeypatch.setattr(exposure, "development_tasks", lambda: ids)
    monkeypatch.setattr(
        exposure, "reserved_ids", lambda groups: {i for keys in groups.values() for i in keys} | {"alias"}
    )
    monkeypatch.setattr(
        exposure,
        "problems",
        lambda path, *, cohort: {
            exposure.Cohort.PILOT: {
                "HumanEval/0": {"prompt": "hello\n", "test": "absent"},
                "Mbpp/8": {"prompt": "another"},
            },
            exposure.Cohort.TRANSFER: {"HumanEval/1": {"prompt": "new"}, "Mbpp/9": {"prompt": "newer"}},
            exposure.Cohort.REVISED: {"HumanEval/2": {"prompt": "third"}, "Mbpp/10": {"prompt": "fourth"}},
        }[cohort],
    )
    monkeypatch.setattr(
        exposure.reasoning, "select", lambda path: [[("group/3", "row", "answer")], [("test.jsonl/10", "word", "key")]]
    )
    monkeypatch.setattr(
        exposure.writing,
        "select",
        lambda path, cohort: (
            [{"key": 1, "prompt": "instructions"}]
            if cohort is exposure.writing.PILOT
            else [{"key": 2, "prompt": "follow-up"}]
        ),
    )
    monkeypatch.setattr(exposure.math, "sources", lambda year: (year, "revision", {year: "test"}))
    monkeypatch.setattr(exposure, "historical_programs", lambda path: [("10", "code\n")])
    monkeypatch.setattr(
        exposure, "pinned", lambda path, digest: b"original task" if digest == exposure.SKILLSBENCH else path.name
    )
    monkeypatch.setattr(exposure.math, "frame", lambda raw: [{"id": int(raw == "aime26"), "problem": raw}])
    monkeypatch.setattr(exposure, "issue_statements", lambda path, keys: [("issue-1", "first"), ("issue-2", "second")])
    monkeypatch.setattr(exposure, "REGISTRY", tmp_path / "inventory")
    return ids


def cli() -> list[str]:
    return [
        arg
        for option in (
            "evalplus",
            "reasoning",
            "ifeval",
            "aime25",
            "aime26",
            "parquet",
            "testeval",
            "skillsbench",
            "bigcodebench",
        )
        for arg in ("--" + option, ".")
    ]


def test_hash_exact_task_before_instruction_or_answer(
    inventory: dict[str, list[str]], capsys: pytest.CaptureFixture[str]
) -> None:
    args = cli() + ["--json"]
    output = args + ["--output", str(exposure.REGISTRY)]
    assert exposure.main(output) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["tasks"] == 17
    assert result["reserved_ids"] == 18
    assert exposure.main(output) == 1
    assert exposure.main(args + ["--check"]) == 0
    data = json.loads(exposure.REGISTRY.read_bytes())
    assert {family: list(entries) for family, entries in data.items()} == inventory
    assert data["humaneval"]["HumanEval/0"] == exposure.sha256(b"hello\n")
    assert data["humaneval"]["HumanEval/1"] == exposure.sha256(b"new")
    assert data["mbpp"]["Mbpp/9"] == exposure.sha256(b"newer")
    assert data["humaneval"]["HumanEval/2"] == exposure.sha256(b"third")
    assert data["mbpp"]["Mbpp/10"] == exposure.sha256(b"fourth")
    assert data["bigcodebench"]["BigCodeBench/11"] == exposure.sha256(b"complete")
    assert data["gsm8k"]["test.jsonl/10"] == exposure.sha256(b"word")
    assert data["swe-bench"]["issue-2"] == exposure.sha256(b"second")
    assert data["testeval"]["10"] == exposure.sha256(b"code\n")
    assert data["skillsbench"]["dialogue-parser"] == exposure.sha256(b"original task")
    assert b"answer" not in exposure.REGISTRY.read_bytes()
    exposure.REGISTRY.write_bytes(b"{}")
    assert exposure.main(args + ["--check"]) == 1


@pytest.mark.parametrize(
    "records", [[("issue-1", "first")], [("issue-1", "first")] * 2, [("issue-3", "other")], [("issue-1", " ")]]
)
def test_unexpected_content(
    monkeypatch: pytest.MonkeyPatch, inventory: dict[str, list[str]], records: list[tuple[str, str]]
) -> None:
    monkeypatch.setattr(exposure, "issue_statements", lambda path, ids: records)
    with pytest.raises(ValueError):
        exposure.collect(exposure.build_parser().parse_args(cli() + ["--check"]))


def test_issue_projection_excludes_other_cases_and_solutions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    archive = tmp_path / "input"
    archive.write_bytes(b"pinned")
    monkeypatch.setattr(exposure, "PARQUET", exposure.sha256(b"pinned"))

    class Reader:
        @staticmethod
        def BufferReader(raw: bytes) -> bytes:
            return raw

        @staticmethod
        def read_table(raw: bytes, **kwargs: Any) -> Namespace:
            assert raw == b"pinned"
            assert kwargs == {
                "columns": ["instance_id", "problem_statement"],
                "filters": [("instance_id", "in", ["example"])],
                "use_threads": False,
            }
            return Namespace(to_pylist=lambda: [{"instance_id": "example", "problem_statement": "prompt"}])

    monkeypatch.setattr(exposure, "import_module", lambda name: Reader)
    assert exposure.issue_statements(archive, ["example"]) == [("example", "prompt")]
    archive.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Unbound"):
        exposure.issue_statements(archive, ["example"])


def test_previous_publisher_studies_match_inventory() -> None:
    tasks = exposure.development_tasks()
    allocation = exposure.followup_selection(exposure.pinned(exposure.PILOT / "frame.json", exposure.TESTEVAL_FRAME))
    assert len(allocation["previous_exposures"]) == 13 and len(allocation["selected"]) == 12
    assert tasks["testeval"] == [
        str(row["task_num"]) for row in allocation["previous_exposures"] + allocation["selected"]
    ]
    report = exposure.ROOT / "artifacts/research/2026-11-10/skillsbench-native-preflight/review.json"
    evidence = json.loads(report.read_bytes())
    assert tasks["skillsbench"] == [evidence["development_task"]]
    files = {row["path"]: row["sha256"] for row in evidence["task_files"]}
    assert files["tasks/dialogue-parser/task.md"] == exposure.SKILLSBENCH
    content = json.loads((exposure.ROOT / "data/muse_development_content.json").read_bytes())
    assert content["skillsbench"] == {"dialogue-parser": exposure.SKILLSBENCH}


@pytest.mark.parametrize(
    ("numbers", "valid"), [([1, 2], True), ([1], False), ([1, 1], False), ([True, 2], False), ([1, 2, 2], False)]
)
def test_historical_programs_require_the_exact_dataset_and_allocation(
    numbers: list[int], valid: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dataset = tmp_path / "input"
    raw = b"\n".join(
        json.dumps({"task_num": n, "python_solution": f"program {n}", "description": "other"}).encode()
        for n in [3, *numbers]
    )
    dataset.write_bytes(raw)
    plan = {
        "publisher": {"dataset_sha256": exposure.sha256(raw)},
        "previous_exposures": [{"task_num": 1}],
        "selected": [{"task_num": 2}],
    }
    monkeypatch.setattr(exposure, "followup_selection", lambda frame: plan)
    if valid:
        assert exposure.historical_programs(dataset) == [("1", "program 1"), ("2", "program 2")]
    else:
        with pytest.raises(ValueError, match="TestEval"):
            exposure.historical_programs(dataset)
    dataset.write_bytes(raw + b"\n")
    with pytest.raises(ValueError, match="Unbound"):
        exposure.historical_programs(dataset)
