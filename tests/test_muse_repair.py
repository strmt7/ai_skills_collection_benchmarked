"""Public controls for blind task projection, ordered requests and evidence collection."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import _muse_pair as paired
import muse_repair as trial
import pytest


def test_rehearsal_uses_only_the_clean_environment_and_frozen_guide() -> None:
    cases = json.loads(trial.publisher.REPORT.read_bytes())["cases"]
    assert [key for key, case in cases.items() if not case["observed"]["holds"]] == [trial.TASK]
    assert cases[trial.TASK]["inputs"]["base_commit"] == trial.BASE
    assert paired.sha256(trial.GUIDE.read_bytes()) == trial.GUIDE_SHA256


def test_published_replay_distinguishes_an_absent_submission_from_a_failing_patch() -> None:
    record = trial.publisher.ROOT / "artifacts/research/2026-12-27/muse-repair/observations.json"
    result = json.loads(record.read_bytes())
    assert result["scope"] == "public_development" and result["task"] == trial.TASK
    assert result["plan_sha256"] == trial.PLAN_SHA256
    assert not result["isolation"]["server_reset_verified"]
    assert all(not arm["truncated"] for arm in result["isolation"]["usage"].values())
    case = json.loads(trial.publisher.REPORT.read_bytes())["cases"][trial.TASK]
    assert result["controls"]["publisher"] == case["observed"]
    assert result["controls"]["editor"]["native"] == case["observed"]["unchanged"]
    before, after = (result["results"][key] for key in paired.ARMS)
    assert not before["submitted"] and before["native"] is None
    assert after["submitted"] and after["edited_files"] == 1
    assert after["native"] == case["observed"]["unchanged"]


def test_campaign_rejects_task_and_guide_changes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(paired, "MODEL_SHA256", paired.sha256(b"example"))
    monkeypatch.setattr(trial, "TASK_TEXT", paired.sha256(b"task"))
    guide = trial.GUIDE.read_bytes()
    with pytest.raises(ValueError, match="prompt"):
        trial.campaign("example", "task", guide + b"\n")
    with pytest.raises(ValueError, match="prompt"):
        trial.campaign("example", "modified", guide)
    monkeypatch.setattr(trial, "TASK_TEXT", paired.sha256(guide))
    with pytest.raises(ValueError, match="prompt"):
        trial.campaign("example", guide.decode(), guide)


def test_solver_projection_has_no_solution_columns(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    issue = "An unchanged issue\nwith a second line."
    row = {"problem_statement": issue, "instance_id": trial.TASK, "base_commit": trial.BASE}
    monkeypatch.setattr(trial, "ISSUE", paired.sha256(issue.encode()))
    monkeypatch.setattr(trial, "pinned", lambda *_: b"dataset")

    def read(data: bytes, **options: Any) -> Any:
        assert data == b"dataset"
        assert sorted(options["columns"]) == sorted(row)
        assert options["filters"] == [("instance_id", "=", trial.TASK)]
        return SimpleNamespace(to_pylist=lambda: [row])

    monkeypatch.setattr(trial, "import_module", lambda _: SimpleNamespace(read_table=read, BufferReader=bytes))
    assert trial.issue_text(tmp_path / "input") == issue
    row["problem_statement"] += "\nextra"
    with pytest.raises(ValueError):
        trial.issue_text(tmp_path / "input")


@pytest.fixture
def study(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[dict[str, Any], list[bytes]]:
    task = "Public issue\nOriginal code"
    monkeypatch.setattr(paired, "MODEL_SHA256", paired.sha256(b"example"))
    monkeypatch.setattr(trial, "TASK_TEXT", paired.sha256(task.encode()))
    guide = trial.GUIDE.read_bytes()
    plan, requests = trial.campaign("example", task, guide)
    assert [item["condition"] for item in plan["schedule"]] == ["default", "collection"]
    for raw, content in zip(requests, (task, guide.decode() + "\n\n" + task), strict=True):
        assert json.loads(raw) == {**paired.options("example"), "messages": [{"role": "user", "content": content}]}
    plan_hash = paired.save(plan, requests, tmp_path / "paired")["plan_sha256"]
    monkeypatch.setattr(trial, "PLAN_SHA256", plan_hash)
    control = {
        **paired.options("example"),
        "messages": [{"role": "user", "content": "Reply with the single word READY."}],
    }
    for i, body in enumerate([json.dumps(control, separators=(",", ":")).encode(), *requests]):
        prefix = tmp_path / f"{i:03}"
        response = paired.encode(
            {
                "model": "example",
                "id": str(i),
                "choices": [
                    {
                        "message": {"role": "assistant", "content": f"answer-{i}" if i else "READY"},
                        "finish_reason": "length" if i == 2 else "stop",
                    }
                ],
                "timings": {"cache_n": 0, "prompt_n": 5, "predicted_n": 4},
                "usage": {
                    "prompt_tokens": 5,
                    "completion_tokens": 4,
                    "total_tokens": 9,
                    "prompt_tokens_details": {"cached_tokens": 0},
                },
            }
        )
        attempt = {
            "start": f"2026-01-01T00:00:0{i}+00:00",
            "run_id": "trial",
            "profile_revision": "frozen",
            "position": i,
            "plan_sha256": plan_hash,
            "request_sha256": paired.sha256(body),
        }
        meta = {
            **attempt,
            "end": f"2026-01-01T00:00:0{i}.1+00:00",
            "elapsed_ms": 100,
            "resolved": "example",
            "response_sha256": paired.sha256(response),
        }
        prefix.with_suffix(".response.json").write_bytes(response)
        prefix.with_suffix(".attempt.json").write_bytes(paired.encode(attempt))
        prefix.with_suffix(".meta.json").write_bytes(paired.encode(meta))
    return plan, requests


def test_complete_run_preserves_truncation_and_keeps_replies_private(
    study: tuple[dict[str, Any], list[bytes]], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "paired"
    answers, summary = trial.collect(folder, tmp_path, *study)
    assert answers == [b"answer-1", b"answer-2"]
    assert summary["usage"]["collection"]["truncated"]
    assert not summary["server_reset_verified"]
    assert trial.main(["--directory", str(folder), "--json", "audit", "--responses", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "answer-" not in out and "example" not in out and str(tmp_path) not in out
    assert json.loads(out) == {"ok": True, **summary}


@pytest.mark.parametrize("failure", ["missing", "extra", "modified", "retry", "swapped", "revision", "overlap"])
def test_failed_collection_cannot_reach_the_grader(
    study: tuple[dict[str, Any], list[bytes]], tmp_path: Path, failure: str
) -> None:
    folder = tmp_path / "paired"
    if failure == "missing":
        (tmp_path / "001.response.json").unlink()
    elif failure == "extra":
        (tmp_path / "003.attempt.json").touch()
    elif failure == "modified":
        (tmp_path / "002.response.json").write_bytes(b"{}")
    elif failure == "retry":
        (tmp_path / "001.retry").touch()
    elif failure == "swapped":
        (folder / "001.request.json").write_bytes(study[1][1])
    else:
        for kind in ("attempt", "meta"):
            path = tmp_path / f"002.{kind}.json"
            meta = json.loads(path.read_bytes())
            if failure == "revision":
                meta["profile_revision"] = "changed"
            else:
                meta["start"] = "2026-01-01T00:00:01.05+00:00"
            path.write_bytes(paired.encode(meta))
    with pytest.raises((ValueError, FileNotFoundError)):
        trial.audit_files(folder, tmp_path)


def test_invalid_answer_is_not_a_publisher_result() -> None:
    client: Any = None
    outcome = trial._trial(client, None, {}, b"No changes", {}, {}, "Muse")
    assert outcome == {"submitted": False, "reason": "format", "native": None}
