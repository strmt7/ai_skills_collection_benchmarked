"""Verify the comparison against privately retained evidence without starting any trials."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import _muse_lookup_evidence as evidence
import pytest


def test_private_reader_rejects_malformed_or_ambiguous_evidence(tmp_path: Path) -> None:
    path = tmp_path / "test.json"
    for payload in (b"[]", b'{"value":0,"value":1}', b" " * 1024**2 + b"{}"):
        path.write_bytes(payload)
        with pytest.raises(ValueError):
            evidence.read(path)
    with pytest.raises(ValueError):
        evidence.require({"win": 1}, {"win": True})


def test_stage_equality_distinguishes_feedback_from_submitted_edits() -> None:
    contexts = ["a", "draft", "check", "b", "draft", "check"]
    answers = [b"find", b"edit", b"KEEP", b"find2", b"edit", b"edit"]
    assert evidence.same_steps(contexts, answers, [b"edit", b"edit"]) == {
        "lookup_reply": False,
        "draft_request": True,
        "draft_reply": True,
        "review_request": True,
        "review_reply": False,
        "submission": True,
    }


@pytest.mark.parametrize("change", ["extra", "absent", "cleanup", "exit", "termination", "oversize", "missing", "size"])
def test_verify_job_close_and_byte_counts(tmp_path: Path, change: str) -> None:
    job: dict[str, int | str | None] = dict(
        assigned_before_resume=True,
        kill_on_close=True,
        job_active_processes_after_cleanup=0,
        termination_reason=None,
        exit_code=0,
        output_bytes=1,
        output_limit_bytes=8,
    )
    for name in (
        "base/sources",
        "publisher/unchanged",
        "publisher/reference",
        "publisher/snapshot",
        "editor/submission",
        "editor/snapshot",
        "default/submission",
        "default/snapshot",
    ):
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.with_suffix(".process.json").write_text(json.dumps(job), encoding="utf-8")
        if path.name != "snapshot":
            path.with_suffix(".tar.gz" if path.name == "sources" else ".log").write_bytes(b"x")
    evidence.verify_jobs(tmp_path, {"default"})
    path = tmp_path / "default/submission.process.json"
    if change == "absent":
        path.unlink()
    elif change == "extra":
        path.with_name("another.process.json").write_bytes(path.read_bytes())
    elif change == "missing":
        (tmp_path / "default/submission.log").unlink()
    else:
        updates: dict[str, dict[str, int | str]] = {
            "cleanup": {"job_active_processes_after_cleanup": 1},
            "exit": {"exit_code": 1},
            "termination": {"termination_reason": "timeout"},
            "oversize": {"output_bytes": 9},
            "size": {"output_bytes": 2},
        }
        job.update(updates[change])
        path.write_text(json.dumps(job), encoding="utf-8")
    with pytest.raises((ValueError, FileNotFoundError)):
        evidence.verify_jobs(tmp_path, {"default"})


def test_no_native_verdict_on_rejected_edit(tmp_path: Path) -> None:
    native = evidence.Native(None, {}, {}, "")
    assert native.submission(tmp_path, "Muse", b"invalid", {}) == (
        {"submitted": False, "native": None, "reason": "format"},
        {},
    )
    (tmp_path / "submission.log").write_bytes(b"unrelated log")
    with pytest.raises(ValueError):
        native.submission(tmp_path, "Muse", b"invalid", {})


@pytest.mark.parametrize("change", ["log", "files", "prediction", "grade", "missing", "extra"])
def test_reread_native_grade(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str) -> None:
    spec = SimpleNamespace(FAIL_TO_PASS=["first"], PASS_TO_PASS=["second"], instance_id="example")
    files = {"src/Run.php": "call();\n"}
    edits = b"src/Run.php\n<<<<<<< SEARCH\ncall();\n=======\nfixed();\n>>>>>>> REPLACE\n"
    shown = {"src/Run.php": ["call();\n"]}
    patch, new = evidence.render(edits, files, shown)
    native = evidence.Native(spec, {"inputs": {}}, files, "")
    prediction = {"instance_id": "example", "model_name_or_path": "Muse", "model_patch": patch.decode()}
    log = tmp_path / "submission.log"
    log.write_bytes(b"two cases")
    record: dict[str, Any] = {
        "log_sha256": evidence.sha256(log.read_bytes()),
        "files": {"src/Run.php": evidence.sha256(new["src/Run.php"])},
        "observed": {"resolved": False},
    }
    statuses = {"first": "PASSED", "second": "FAILED"}
    monkeypatch.setattr(evidence, "import_module", lambda _: None)
    monkeypatch.setattr(evidence.publisher, "summarize_log", lambda *a, **k: ({"resolved": False}, statuses))
    (tmp_path / "prediction.jsonl").write_bytes(evidence.encode(prediction))
    (tmp_path / "submission.json").write_bytes(evidence.encode(record))
    result, groups = native.submission(tmp_path, "Muse", edits, shown)
    assert result["submitted"] and not result["native"]["resolved"]
    assert groups == {"fix_cases": {"PASSED": 1}, "preservation_cases": {"FAILED": 1}}
    if change == "log":
        log.write_bytes(b"drift")
    elif change == "files":
        record["files"].clear()
    elif change == "grade":
        record["observed"]["resolved"] = True
    elif change == "prediction":
        prediction["model_patch"] += "changed"
    elif change == "missing":
        del statuses["second"]
    else:
        statuses["more"] = "FAILED"
    (tmp_path / "prediction.jsonl").write_bytes(evidence.encode(prediction))
    (tmp_path / "submission.json").write_bytes(evidence.encode(record))
    with pytest.raises(ValueError):
        native.submission(tmp_path, "Muse", edits, shown)


@pytest.mark.parametrize("kind", ["short", "wrong", "complete", "absent", "undecodable", "changed"])
def test_incomplete_publisher_output_never_yields_a_grade(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    log = tmp_path / "submission.log"
    log.write_bytes(b"failure \xe0\n" if kind == "undecodable" else b"failure\n")
    spec = SimpleNamespace(instance_id="id", FAIL_TO_PASS=["new"], PASS_TO_PASS=["existing"])
    statuses = {"new": "FAILED"}
    if kind == "wrong":
        statuses = {"other": "FAILED"}
    if kind == "complete":
        statuses["existing"] = "PASSED"

    def report(*args: object) -> dict[str, Any]:
        if kind == "changed":
            log.write_bytes(b"changed")
        return {"id": {"resolved": False, "patch_successfully_applied": True}}

    grader = SimpleNamespace(
        get_logs_eval=lambda *_: (statuses, kind != "absent"),
        get_eval_report=report,
        parse_test_exit_code=lambda _: 1,
    )
    monkeypatch.setattr(evidence.publisher, "test_summary", lambda *_: (1, 2))
    if kind not in {"short", "undecodable"}:
        with pytest.raises(ValueError):
            evidence.partial_log(spec, log, {}, 1, grader)
        return
    gap = evidence.partial_log(spec, log, {}, 1, grader)
    assert gap["test_exit"] == 1 and gap["executed"] == 2
    if kind == "short":
        assert gap["parsed"] == gap["missing_preservation"] == 1
        assert gap["publisher_resolved"] is False
    else:
        assert gap["invalid_lines"] == 1 and "publisher_resolved" not in gap
        assert gap["invalid_lines_sha256"] == evidence.sha256(b"failure \xe0")
