"""Controller controls only. No model, generated executable or native grader is run here."""

from __future__ import annotations

import json
from argparse import Namespace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import _muse_pair as paired
import muse_evalplus as coding
import muse_evalplus_order as order
import pytest
from _muse_pair import encode, sha256

MODEL = "fixture"
GUIDE = b"private-guide"


def write(path: Path, value: Any) -> str:
    raw = encode(value)
    path.write_bytes(raw)
    return sha256(raw)


def responses(root: Path, plan: dict[str, Any], block: int) -> list[dict[str, Any]]:
    """Construct interleaved positive and negative outcomes independently of the score calculator."""
    root.mkdir(parents=True)
    records = []
    header = dict(paired.options(MODEL), messages=[dict(role="user", content="Reply with the single word READY.")])
    control = sha256(json.dumps(header, separators=(",", ":")).encode())
    for i, slot in enumerate([{"request_sha256": control}, *plan["schedule"]]):
        start = datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=block * 2, seconds=i * 2)
        meta = dict(
            run_id=f"run-{block}",
            position=i,
            start=start.isoformat(),
            plan_sha256=sha256(encode(plan)),
            profile_revision="private-revision",
            request_sha256=slot["request_sha256"],
        )
        write(root / f"{i:03}.attempt.json", meta)
        text = "READY"
        if i:
            # Only the first answer of each HumanEval pair passes. Both MBPP answers always fail.
            text = "ok" if i % 2 and slot["task_id"].startswith("HumanEval/") else "wrong"
        row = dict(
            id=f"private-{block}-{i}",
            model=MODEL,
            choices=[dict(message=dict(role="assistant", content=text), finish_reason="length" if i == 16 else "stop")],
            usage=dict(
                prompt_tokens=20, completion_tokens=2, total_tokens=22, prompt_tokens_details=dict(cached_tokens=4)
            ),
            timings=dict(prompt_n=16, cache_n=4, predicted_n=2),
        )
        meta.update(
            end=(start + timedelta(seconds=1)).isoformat(),
            peak_ram=60,
            elapsed_ms=1000,
            resolved=MODEL,
            response_sha256=write(root / f"{i:03}.response.json", row),
        )
        write(root / f"{i:03}.meta.json", meta)
        records.append(meta)
    return records


@pytest.fixture
def study(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Namespace:
    monkeypatch.setattr(paired, "MODEL_SHA256", sha256(MODEL.encode()))
    monkeypatch.setattr(coding, "ROOT", tmp_path)
    monkeypatch.setattr(order, "ROOT", tmp_path)
    tasks = {
        t: dict(task_id=t, prompt=t, base_input=[0], plus_input=[1])
        for i in range(12)
        for t in (f"HumanEval/{i}", f"Mbpp/{i}")
    }
    plan, requests = coding.campaign(tasks, coding.TRANSFER_SOURCE, GUIDE, MODEL)
    plan["scope"] = coding.TRANSFER_SCOPE
    monkeypatch.setattr(coding, "prepare", lambda *a: (plan, requests, tasks))
    monkeypatch.setattr(coding, "read_pin", lambda p, d: paired.pinned(p, d))
    monkeypatch.setattr(coding, "WHEELS", {})
    monkeypatch.setattr(coding, "PARSERS", {})
    monkeypatch.setitem(order.isolation.PLANS, order.ORIGINAL, sha256(encode(plan)))
    monkeypatch.setattr(order.isolation, "messages", lambda *a: requests)
    schedule = json.loads(order.REHEARSAL.read_bytes())["rehearsal"]
    schedule["original_plan_sha256"] = sha256(encode(plan))
    schedule["request_order_sha256"] = sha256(
        encode([[sha256(requests[n - 1]) for n in group] for group in schedule["blocks"]])
    )
    layout = tmp_path / "layout.json"
    monkeypatch.setattr(order, "REHEARSAL_SHA256", write(layout, dict(rehearsal=schedule)))
    monkeypatch.setattr(order, "REHEARSAL", layout)
    args = Namespace(
        directory=tmp_path / "study",
        previous=tmp_path / "previous",
        responses=tmp_path / "responses",
        assets=tmp_path,
        model_file=tmp_path / "model",
        runtime=tmp_path / "runtime",
        results=tmp_path / ".venv" / "results",
        action="freeze",
    )
    args.model_file.write_bytes(MODEL.encode())
    previous = responses(args.previous, plan, 0)
    monkeypatch.setattr(order, "PREVIOUS_RECORDS", sha256(encode(previous)))
    report = order.execute(args)
    assert report["requests"] == 96
    args.study_sha256 = report["study_sha256"]
    for key in order.BLOCKS:
        responses(args.responses / key, json.loads((args.directory / key / "plan.json").read_bytes()), int(key))
    args.action = "audit"
    return args


def grade(
    assets: Path, runtime: Path, output: Path, task: str, reply: bytes, *, cohort: coding.Cohort
) -> tuple[dict[str, Any], dict[str, Any]]:
    assert cohort is (coding.Cohort.REVISED if int(task.split("/")[1]) >= 24 else coding.Cohort.TRANSFER)
    (output / "extraction").mkdir()
    (output / "extraction/01.py").write_bytes(reply)
    (output / "raw").mkdir()
    result = dict(task_id=task, cases=dict(base=1, plus=1), base="pass", plus="pass" if reply == b"ok" else "fail")
    row = dict(
        result=result,
        worker_sha256=sha256(coding.WORKER.read_bytes()),
        native_sha256=sha256((json.dumps(result) + "\n").encode()),
        packet_sha256="b" * 64,
        solution_sha256=sha256(reply),
    )
    write(output / "raw/grade.json", row)
    return row, row


def test_order_end_to_end_and_independent_effects(study: Namespace, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(coding, "grade_reply", grade)
    study.action = "grade"
    report = order.execute(study)
    study.grades_sha256 = report["grades_sha256"]
    study.action = "score"
    comparison = order.execute(study)
    assert comparison["confirmation_tasks"] == 0 and not comparison["isolation"]["server_reset_verified"]
    assert b"private" not in encode(comparison) and b"HumanEval/" not in encode(comparison)
    datasets = comparison["datasets"]
    human = datasets["HumanEval"]["metrics"]["extracted"]
    assert human["tasks"] == 12 and human["mean_delta_pp"] == 0 and human["order_contrast_pp"] == 200
    assert human["changed_status"] == {"default": 12, "collection": 12}
    assert human["by_first_condition"]["collection"]["wins"] == 12
    assert human["by_first_condition"]["default"]["losses"] == 12
    assert all(r["wins"] == r["losses"] == 6 for r in human["by_period"])
    assert datasets["Mbpp"]["metrics"]["extracted"]["changed_status"] == {"default": 0, "collection": 0}
    assert datasets["HumanEval"]["metrics"]["extracted_base"]["order_contrast_pp"] == 0
    assert sum(counts["truncated"] for data in datasets.values() for counts in data["usage"].values()) == 6
    assert sum(counts["prompt_tokens"] for data in datasets.values() for counts in data["usage"].values()) == 96 * 20
    bad = study.results / "06/016/raw/grade.json"
    original = bad.read_bytes()
    bad.write_bytes(b"{}")
    with pytest.raises(ValueError):
        order.execute(study)
    bad.write_bytes(original)
    (study.results / "03/receipts.json").write_bytes((study.results / "01/receipts.json").read_bytes())
    with pytest.raises(ValueError):
        order.execute(study)


def test_order_mixed_changes_use_task_weights_and_round_once() -> None:
    def pair(a: bool, b: bool) -> paired.Pair:
        return {"default": {"ok": a}, "collection": {"ok": b}}

    win, loss, tie = pair(False, True), pair(True, False), pair(True, True)
    result = order.analyze(
        [
            (win, dict(reversed(list(tie.items())))),
            (dict(reversed(list(win.items()))), tie),
            (loss, dict(reversed(list(win.items())))),
        ],
        "ok",
    )
    assert result["mean_delta_pp"] == 33.33 and result["order_contrast_pp"] == 66.67
    assert result["changed_status"] == {"default": 3, "collection": 1}


def test_order_rejects_late_failure_before_any_grading(study: Namespace, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(coding, "grade_reply", lambda *a, **kw: pytest.fail("Unexpected grade"))
    assert len(order.execute(study)["isolation"]["blocks"]) == 6
    study.action = "grade"
    last = study.responses / "06/016.meta.json"
    original = last.read_bytes()
    last.unlink()
    with pytest.raises(FileNotFoundError):
        order.execute(study)
    assert not study.results.exists()
    last.write_bytes(original)
    folder = study.responses / "02"
    meta = folder / "016.meta.json"
    response = folder / "016.response.json"
    attempt = folder / "016.attempt.json"
    a, m, r = [json.loads(path.read_bytes()) for path in (attempt, meta, response)]
    # Check the reason too, so a broken fixture cannot masquerade as a successful negative test.
    failures = {
        "missing": "Unexpected record inventory",
        "retry": "Unexpected retry",
        "unanswered": "016.meta.json",
        "revision": "Deployment",
        "duplicate": "Reused response",
        "previous": "Reused response",
        "overlap": "overlapping block",
        "run": "Repeated run",
        "peak": "memory",
        "cached": "accounting",
        "metadata": "Invalid metadata",
        "request": "Unbound input",
        "plan": "Unbound input",
        "moved": "017.meta.json",
        "extra": "block inventory",
    }
    for change, reason in failures.items():
        write(attempt, a)
        write(meta, m)
        write(response, r)
        with monkeypatch.context() as patch:
            if change == "missing":
                attempt.unlink()
            if change == "retry":
                (folder / "016.retry").touch()
            if change == "unanswered":
                response.unlink()
                meta.unlink()
            if change == "revision":
                write(meta, dict(m, profile_revision="different"))
                write(attempt, dict(a, profile_revision="different"))
            if change in ("duplicate", "previous", "cached"):
                row = dict(r, id="private-1-0" if change == "duplicate" else "private-0-48")
                if change == "cached":
                    row = dict(r, timings=dict(r["timings"], cache_n=5))
                write(meta, dict(m, response_sha256=write(response, row)))
            if change in ("overlap", "run"):
                path = folder / "000.meta.json"
                start = json.loads(path.read_bytes())
                field = dict(start="2026-01-01T00:02:12+00:00") if change == "overlap" else dict(run_id="run-1")
                write(path, dict(start, **field))
            if change == "peak":
                write(meta, dict(m, peak_ram=90))
            if change == "metadata":
                write(meta, dict(m, position=True))
            if change == "request":
                path = study.directory / "06/016.request.json"
                body = path.read_bytes()
                path.write_bytes(b"wrong")
            if change == "plan":
                patch.setattr(study, "study_sha256", "0" * 64)
            if change == "moved":
                patch.setattr(study, "previous", folder)
            if change == "extra":
                (study.responses / "07").mkdir()
            with pytest.raises((ValueError, OSError), match=reason):
                order.execute(study)
            assert not study.results.exists()
            if change == "extra":
                (study.responses / "07").rmdir()
            if change == "retry":
                (folder / "016.retry").unlink()
            if change in ("overlap", "run"):
                write(folder / "000.meta.json", start)
            if change == "request":
                (study.directory / "06/016.request.json").write_bytes(body)


def test_order_check_is_read_only_and_cli_redacts_errors(study: Namespace, capsys: pytest.CaptureFixture[str]) -> None:
    args = ["--assets", str(study.assets), "--model-file", str(study.model_file), "--directory", str(study.directory)]
    assert order.main([*args, "freeze"]) == 1
    assert order.main([*args, "check", "--study-sha256", study.study_sha256]) == 0
    assert order.main([*args, "check", "--study-sha256", "private-invalid"]) == 1
    assert "private" not in capsys.readouterr().out


def test_revised_order_requires_distinct_history_and_uses_revised_grades(
    study: Namespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    earlier = study.responses
    fingerprints = {
        key: sha256(encode([json.loads((earlier / key / f"{n:03}.meta.json").read_bytes()) for n in range(17)]))
        for key in order.BLOCKS
    }
    monkeypatch.setattr(order, "EARLIER_BLOCKS", sha256(encode(fingerprints)))
    tasks = {
        t: dict(task_id=t, prompt=t, base_input=[0], plus_input=[1])
        for i in range(24, 36)
        for t in (f"HumanEval/{i}", f"Mbpp/{i}")
    }
    revised = b"fixture-revised"
    plan, requests = coding.campaign(tasks, coding.REVISED_SOURCE, revised, MODEL)
    plan.update(
        scope=coding.TRANSFER_SCOPE,
        manifest_sha256=coding.REVISED_MANIFEST,
        evaluator_memory_bytes=coding.TRANSFER_MEMORY_BYTES,
    )
    layout = json.loads(order.REHEARSAL.read_bytes())["rehearsal"]["blocks"]
    digest = sha256(encode([[sha256(requests[n - 1]) for n in block] for block in layout]))
    monkeypatch.setattr(order, "REVISED_PLAN", sha256(encode(plan)))
    monkeypatch.setattr(order, "REVISED_ORDER", digest)
    monkeypatch.setattr(coding, "transfer_tasks", lambda _, cohort: {coding.Cohort.REVISED: tasks}[cohort])
    monkeypatch.setattr(coding, "installed_guide", lambda cohort: {coding.Cohort.REVISED: revised}[cohort])
    monkeypatch.setattr(order.isolation, "messages", lambda name, *args: {"python-revised": requests}[name])
    study.revised = True
    study.action = "check"
    with pytest.raises(ValueError, match="Unexpected study"):
        order.execute(study)
    study.directory = earlier.parent / "revised"
    study.responses = earlier.parent / "new-responses"
    study.action = "freeze"
    study.study_sha256 = order.execute(study)["study_sha256"]
    study.action = "check"
    assert order.execute(study)["scope"] == "python_revised_development"
    for key in order.BLOCKS:
        block = json.loads((study.directory / key / "plan.json").read_bytes())
        assert block["previous_order_sha256"] == order.EARLIER_BLOCKS
        responses(study.responses / key, block, int(key) + 6)
    study.previous_order = None
    study.action = "grade"
    with pytest.raises(ValueError, match="Prior order records required"):
        order.execute(study)
    study.previous_order = earlier
    last = earlier / "06/016.meta.json"
    original = last.read_bytes()
    write(last, dict(json.loads(original), peak_ram=32))
    with pytest.raises(ValueError, match="Prior order metadata drift"):
        order.execute(study)
    last.write_bytes(original)
    assert not study.results.exists()
    # A new timestamp and run ID cannot turn an earlier completion into a new one.
    row = study.responses / "06/016.response.json"
    meta = row.with_name("016.meta.json")
    saved, metadata = row.read_bytes(), meta.read_bytes()
    replaced = write(row, dict(json.loads(saved), id="private-3-4"))
    write(meta, dict(json.loads(metadata), response_sha256=replaced))
    with pytest.raises(ValueError, match="Reused response"):
        order.execute(study)
    assert not study.results.exists()
    row.write_bytes(saved)
    meta.write_bytes(metadata)

    def evaluate(*args, cohort):
        assert cohort is coding.Cohort.REVISED
        return grade(*args, cohort=cohort)

    monkeypatch.setattr(coding, "grade_reply", evaluate)
    study.grades_sha256 = order.execute(study)["grades_sha256"]
    study.action = "score"
    comparison = order.execute(study)
    assert comparison["confirmation_tasks"] == 0
    assert comparison["datasets"]["HumanEval"]["metrics"]["extracted"]["tasks"] == 12
