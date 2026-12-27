"""Separate execution failures from publisher parsing failures without scoring missing data."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import _muse_lookup_evidence as evidence
import capture_muse_submissions as runner
import pytest
import report_muse_lookup as report

EDIT = b"src/Run.php\n<<<<<<< SEARCH\ncall();\n=======\nfixed();\n>>>>>>> REPLACE\n"


def trial(arms: tuple[str, str]) -> Any:
    files = {"src/Run.php": "call();\n"}
    schedule = [{"condition": arm} for arm in arms for _ in runner.lookup.study.STAGES]

    def submit(arm: str, answers: list[bytes]) -> tuple[bytes, dict[str, list[str]], dict[str, Any]]:
        assert answers[0] == arm.encode() and len(answers) == 3
        return answers[1], {k: [v] for k, v in files.items()}, {}

    return SimpleNamespace(plan={"schedule": schedule}, task=SimpleNamespace(files=files, submission=submit))


@pytest.mark.parametrize("first", ["default", "collection"])
@pytest.mark.parametrize("reject", [None, "default", "collection"])
def test_collect_before_parsing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, first: str, reject: str | None
) -> None:
    arms = first, "default" if first == "collection" else "collection"
    task = trial(arms)
    answers = [part for arm in arms for part in (arm.encode(), b"invalid" if arm == reject else EDIT, b"KEEP")]
    spec = SimpleNamespace(instance_id="case", eval_script="pinned")
    started = []

    def engine(arm: str) -> Any:
        folder = tmp_path / arm
        folder.mkdir()
        started.append(arm)
        return SimpleNamespace(output=folder)

    def run(client: Any, base: str, script: bytes, patch: bytes, files: dict[str, bytes]) -> Path:
        assert base == "base" and script == b"pinned"
        assert files == {"src/Run.php": b"fixed();\n"}
        prediction = json.loads((client.output / "prediction.jsonl").read_bytes())
        assert prediction == {"instance_id": "case", "model_name_or_path": "Muse", "model_patch": patch.decode()}
        log: Path = client.output / "submission.log"
        log.write_bytes(b"failure \xe0" if len(started) == 1 else b"test output")
        return log

    monkeypatch.setattr(runner, "submission", run)
    monkeypatch.setattr(evidence.publisher, "summarize_log", lambda *_: pytest.fail("Scored during capture"))
    result = runner.capture(engine, spec, "base", task, answers)
    assert list(result) == list(arms) and started == [a for a in arms if a != reject]
    assert result[started[0]]["log_sha256"] == runner.sha256(b"failure \xe0")
    if reject is not None:
        assert result[reject] == {"submitted": False, "reason": "format"}
        assert not (tmp_path / reject).exists()
    else:
        assert result[started[1]]["log_sha256"] == runner.sha256(b"test output")


@pytest.mark.parametrize("change", ["duplicate", "interleave", "missing", "extra"])
def test_require_full_condition_blocks_before_launch(change: str) -> None:
    task = trial(("default", "default" if change == "duplicate" else "collection"))
    answers = [b"default", EDIT, b"KEEP", b"collection", EDIT, b"KEEP"]
    if change == "interleave":
        task.plan["schedule"][1]["condition"] = "collection"
    if change == "missing":
        answers.pop()
    if change == "extra":
        answers.append(b"unexpected")
    with pytest.raises(ValueError, match="schedule"):
        runner.capture(lambda _: pytest.fail("unexpected start"), None, "", task, answers)


@pytest.mark.parametrize("change", ["missing", "null", "wrong", "mixed", "legacy", "unknown"])
def test_require_both_evidence_records(tmp_path: Path, change: str) -> None:
    path = tmp_path / "capture.json"
    records: dict[str, Any] = dict(default={}, collection={})
    expected = {"task": "task"}
    audit = {"id": 1}
    path.write_bytes(runner.encode({**expected, "isolation": audit, "executions": records}))
    assert evidence.captures(tmp_path, expected, audit, captured=True) == records
    if change == "missing":
        del records["collection"]
    if change == "null":
        records["default"] = None
    if change == "unknown":
        records["other"] = {}
    if change == "mixed":
        (tmp_path / "default.json").write_bytes(b"{}")
    path.write_bytes(runner.encode({**expected, "isolation": audit, "executions": records}))
    if change == "wrong":
        audit["id"] = 2
    with pytest.raises(ValueError):
        evidence.captures(tmp_path, expected, audit, captured=change != "legacy")


@pytest.mark.parametrize("change", ["patch", "log", "files", "extra", "summary"])
def test_check_raw_bytes_before_using_a_verdict(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str) -> None:
    task = trial(("default", "collection")).task
    reply, shown, _ = task.submission("default", [b"default", EDIT, b"KEEP"])
    patch, edits = runner.render(reply, task.files, shown)
    spec = SimpleNamespace(instance_id="id", FAIL_TO_PASS=["new"], PASS_TO_PASS=["old"])
    native = evidence.Native(spec, {"inputs": {}}, task.files, "")
    prediction = {"instance_id": "id", "model_name_or_path": "Muse", "model_patch": patch.decode()}
    (tmp_path / "prediction.jsonl").write_bytes(runner.encode(prediction))
    (tmp_path / "submission.log").write_bytes(b"tests")
    record: dict[str, Any] = {
        "submitted": True,
        "log_sha256": runner.sha256(b"tests"),
        "files": {p: runner.sha256(data) for p, data in edits.items()},
        "patch_sha256": runner.sha256(patch),
    }
    monkeypatch.setattr(evidence, "import_module", lambda _: None)
    grades = {"new": "FAILED", "old": "PASSED"}
    monkeypatch.setattr(evidence.publisher, "summarize_log", lambda *a, **k: ({"resolved": False}, grades))
    result, groups = native.submission(tmp_path, "Muse", reply, shown, capture=record)
    assert result["native"]["resolved"] is False and groups["preservation_cases"] == {"PASSED": 1}
    if change in {"patch", "log"}:
        record[change + "_sha256"] = "a" * 64
    elif change == "summary":
        (tmp_path / "submission.json").write_bytes(b"{}")
    else:
        record[change] = {}
    with pytest.raises(ValueError):
        native.submission(tmp_path, "Muse", reply, shown, capture=record)


def test_require_private_inputs_for_capture_replay(capsys: pytest.CaptureFixture[str]) -> None:
    assert report.main(["--captured", "--json"]) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}
