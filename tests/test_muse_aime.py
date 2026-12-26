"""Synthetic transport controls only. All live tasks and grades come from the pinned external sources."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import _muse_pair as paired
import muse_aime as study
import pytest


@pytest.fixture
def frozen(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> list[str]:
    monkeypatch.setattr(paired, "MODEL_SHA256", study.sha256(b"example"))
    config = b'doc_to_text: "Question: {{problem}}\\nAnswer:"\n'
    rows = [{"id": str(i), "problem": f"sample {i}", "answer": i + 100} for i in range(30)]
    assets = {
        "test.jsonl": b"\n".join(study.encode(row) for row in rows),
        "aime25.yaml": config,
        "utils.py": b"def process_results(row, answers):\n return {'exact_match': int(answers == [str(row['answer'])])}\n",
    }
    for name, body in assets.items():
        (tmp_path / name).write_bytes(body)
    monkeypatch.setattr(study, "FILES", {k: study.sha256(v) for k, v in assets.items()})
    model = tmp_path / "model"
    model.write_bytes(b"example")
    folder = tmp_path / "frozen"
    opts = ["--assets", str(tmp_path), "--directory", str(folder)]
    receipt = study.run(study.build_parser().parse_args([*opts, "freeze", "--model-file", str(model)]))
    assert receipt["requests"] == 60
    return [*opts, "summarize", "--plan-sha256", receipt["plan_sha256"], "--responses", str(tmp_path)]


def test_same_original_task_and_only_the_guide_changes(tmp_path: Path, frozen: list[str]) -> None:
    plan = json.loads((tmp_path / "frozen/plan.json").read_bytes())
    for i, slot in enumerate(plan["schedule"]):
        arm = "default" if i % 4 in (0, 3) else "collection"
        assert slot["condition"] == arm and slot["row"] == i // 2 and slot["position"] == i + 1
        raw = study.pinned(tmp_path / f"frozen/{i + 1:03d}.request.json", slot["request_sha256"])
        data = json.loads(raw)
        prefix = study.SKILL.read_bytes().decode() + "\n\n" if arm == "collection" else ""
        expected = f"Question: sample {i // 2}\nAnswer:"
        assert data.pop("messages") == [{"role": "user", "content": prefix + expected}]
        assert data == plan["options"]
        truncated = i == 0
        body = study.encode(
            {
                "choices": [
                    {
                        "message": {"role": "assistant", "content": None if truncated else str(i // 2 + 100)},
                        "finish_reason": "length" if truncated else "stop",
                    }
                ],
                "model": "example",
                "id": i,
                "usage": {"prompt_tokens": 15, "completion_tokens": 4096 if truncated else 1},
            }
        )
        (tmp_path / f"{i + 1:03d}.response.json").write_bytes(body)
        (tmp_path / f"{i + 1:03d}.meta.json").write_bytes(
            study.encode(
                {
                    "position": i + 1,
                    "plan_sha256": frozen[-3],
                    "resolved": "example",
                    "request_sha256": slot["request_sha256"],
                    "response_sha256": study.sha256(body),
                }
            )
        )
    args = study.build_parser().parse_args(frozen)
    report = study.run(args)
    assert report["grades_in_assignment_order"] == [False] + [True] * 59
    assert report["usage"]["default"]["truncated"] == 1
    assert report["exact_match"]["measured_pairs"] == 30
    assert report["exact_match"]["delta_pp"] == 3.33
    with_diagnostics = study.run(study.build_parser().parse_args([*frozen, "--format-diagnostics"]))
    flags = with_diagnostics.pop("exploratory_format_checks")
    assert with_diagnostics == report
    assert flags["ascii_digits_only"] == [False] + [True] * 59
    assert not any(flags["failed_last_digit_run_matches_target"])
    reply = json.loads((tmp_path / "002.response.json").read_bytes())
    reply["choices"][0]["message"]["content"] = "Discard 100."
    # A rejected number can be explicitly disclaimed. A match earns no credit.
    raw = study.encode(reply)
    evidence = study.format_checks([{"answer": 100}], {1: raw, 2: raw}, [False, False])
    assert evidence["failed_last_digit_run_matches_target"] == [True, True]
    assert evidence["ascii_digits_only"] == [False, False]
    gap = tmp_path / "003.meta.json"
    response = tmp_path / "003.response.json"
    original, raw_reply = gap.read_bytes(), response.read_bytes()
    gap.unlink()
    with pytest.raises(OSError):
        study.run(args)
    args.action = "progress"
    with pytest.raises(ValueError, match="metadata"):
        study.run(args)
    response.unlink()
    state = study.run(args)
    assert state["missing_positions"] == [3] and state["complete"] is False
    assert state["complete_pairs"] == 29 and state["assigned_pairs"] == 30
    assert state["usage"]["collection"]["received"] == 29
    assert state["usage"]["default"]["truncated"] == 1
    assert "exact_match" not in state and "grades_in_assignment_order" not in state
    gap.write_bytes(original)
    with pytest.raises(OSError):
        study.run(args)
    response.write_bytes(raw_reply)
    assert study.run(args)["complete"] is True
    args.action = "summarize"
    meta = tmp_path / "060.meta.json"
    changed = json.loads(meta.read_bytes())
    changed["response_sha256"] = study.sha256((tmp_path / "059.response.json").read_bytes())
    meta.write_bytes(study.encode(changed))
    with pytest.raises(ValueError, match="reused"):
        study.run(args)


def test_empty_collection_has_no_score(frozen: list[str]) -> None:
    args = study.build_parser().parse_args(frozen)
    args.action = "progress"
    state = study.run(args)
    assert state["complete_pairs"] == 0
    assert state["missing_positions"] == list(range(1, 61))
    assert "exact_match" not in state


@pytest.mark.parametrize(
    "file", ["test.jsonl", "utils.py", "aime25.yaml", "frozen/plan.json", "frozen/001.request.json"]
)
def test_changed_input_or_missing_results(
    tmp_path: Path, frozen: list[str], file: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert study.main(frozen) == 1
    (tmp_path / file).write_bytes(b"modified")
    with pytest.raises(ValueError, match="Unbound"):
        study.run(study.build_parser().parse_args(frozen))
    assert str(tmp_path) not in capsys.readouterr().out


def test_no_subset_alternate_guide_or_grader() -> None:
    with pytest.raises(ValueError):
        study.frame(b"")
    with pytest.raises(ValueError):
        study.campaign(["task"] * 30, b"other", "example")
    with pytest.raises(ValueError):
        study.publisher(b"unverified")

    def invalid_result(row: dict[str, Any], texts: list[str]) -> dict[str, int]:
        return {"exact_match": 2}

    with pytest.raises(ValueError):
        study.grade(invalid_result, {}, "response")
