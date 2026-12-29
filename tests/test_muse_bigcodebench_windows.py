"""Exercise the BigCodeBench window protocol with synthetic, deliberately order-sensitive replies."""

from __future__ import annotations

import json
from argparse import Namespace
from pathlib import Path
from typing import Any

import _muse_pair as paired
import muse_bigcodebench_windows as windows
import pytest
from _muse_pair import encode, sha256
from muse_window_records import MODEL, responses, write


def grade(assets: Path, runtime: Path, out: Path, task: dict[str, Any], solution: bytes) -> None:
    out.mkdir(parents=True)
    write(out / "lease.json", {"container_id": f"private-{out.parent.name}-{out.name}"})
    write(out / "row", {"task": task["task_id"], "module": sha256(solution)})


def replay(out: Path, task: dict[str, Any], solution: bytes) -> dict[str, Any]:
    binding = json.loads((out / "row").read_bytes())
    if binding != {"task": task["task_id"], "module": sha256(solution)}:
        raise ValueError("Wrong task or answer")
    return {"result": {"status": "pass" if solution == b"ok" else "fail"}, **binding}


@pytest.fixture
def study(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Namespace:
    monkeypatch.setattr(paired, "MODEL_SHA256", sha256(MODEL.encode()))
    monkeypatch.setattr(windows.native, "ROOT", tmp_path)
    args = Namespace(
        assets=tmp_path,
        controls=tmp_path,
        model_file=tmp_path / "model",
        directory=tmp_path / "frozen",
        responses=tmp_path / "new",
        previous=tmp_path / "original",
        interrupted=tmp_path / "sealed",
        results=tmp_path / ".venv/grades",
        runtime=tmp_path,
        action="freeze",
        through=16,
    )
    args.model_file.write_text(MODEL)
    tasks = [dict(task_id=f"BigCodeBench/{n}", complete_prompt=f"private prompt {n}") for n in range(32)]
    monkeypatch.setattr(windows.bench, "problems", lambda path: tasks)
    monkeypatch.setattr(windows.study, "development_tasks", lambda: {"bigcodebench": [t["task_id"] for t in tasks]})
    monkeypatch.setattr(windows.study.coding, "installed_guide", lambda: b"test guide")
    monkeypatch.setattr(windows.study, "check_controls", lambda *a: dict(qualified=True, controls_sha256="fixture"))
    plan, bodies = windows.study.campaign(tasks, b"test guide", MODEL)
    original = sha256(encode(plan))
    monkeypatch.setitem(windows.isolation.PLANS, "bigcodebench", original)
    monkeypatch.setattr(windows.isolation, "messages", lambda *a: bodies)
    layout = json.loads(windows.SCHEDULE.read_bytes())
    layout["original_plan_sha256"] = original
    monkeypatch.setattr(windows, "SCHEDULE", tmp_path / "layout")
    monkeypatch.setattr(windows, "SCHEDULE_SHA256", write(windows.SCHEDULE, layout))
    order = [[sha256(bodies[n - 1]) for n in seq] for seq in layout["request_positions"]]
    digest = sha256(encode([order[i] + order[i + 1] for i in range(0, 16, 2)]))
    monkeypatch.setattr(windows, "ORDER_SHA256", digest)
    previous = responses(args.previous, plan, 0)
    monkeypatch.setattr(windows.order, "ORIGINAL", tmp_path / "prior")
    prior = {"isolation": {"records_sha256": sha256(encode(previous))}}
    monkeypatch.setattr(windows.order, "ORIGINAL_SHA256", write(windows.order.ORIGINAL, prior))
    partial = responses(args.interrupted, dict(plan, schedule=plan["schedule"][:35]), 2)
    pending = {
        "position": 36,
        "start": partial[-1]["end"],
        "run_id": partial[-1]["run_id"],
        "profile_revision": partial[-1]["profile_revision"],
        "plan_sha256": partial[-1]["plan_sha256"],
        "request_sha256": sha256(bodies[34]),
    }
    write(args.interrupted / "036.attempt.json", pending)
    stop = dict(unanswered_position=36, prefix_sha256=sha256(encode(dict(completed=partial, unanswered=pending))))
    monkeypatch.setattr(windows, "INTERRUPTION", tmp_path / "stop")
    monkeypatch.setattr(windows, "INTERRUPTION_SHA256", write(windows.INTERRUPTION, stop))
    result = windows.execute(args)
    assert result["requests"] == 128 and result["blocks"] == 16
    args.study_sha256 = result["study_sha256"]
    args.action = "audit"
    return args


def collect(study: Namespace, start: int = 1, end: int = 16) -> None:
    for key in windows.WINDOWS[start - 1 : end]:
        plan = json.loads((study.directory / key / "plan.json").read_bytes())
        responses(study.responses / key, plan, int(key) + 2)


def test_order_effect_cannot_be_mistaken_for_a_gain(study: Namespace, monkeypatch: pytest.MonkeyPatch):
    collect(study)
    monkeypatch.setattr(windows.native, "grade", grade)
    monkeypatch.setattr(windows.native, "replay", replay)
    study.action = "grade"
    result = windows.execute(study)
    assert result["complete"] and "by_order" not in result
    study.grades_sha256 = result["grades_sha256"]
    study.action = "score"
    comparison = windows.execute(study)
    assert not comparison["positive_in_all_cells"] and comparison["confirmation_tasks"] == 0
    assert b"private" not in encode(comparison) and b"BigCodeBench/" not in encode(comparison)
    assert not comparison["isolation"]["server_reset_verified"]
    for group in windows.bench.GROUPS:
        measured = comparison["by_order"][group]
        assert measured["tasks"] == 16 and measured["mean_gain_pp"] == 0
        assert measured["guided_first_minus_unguided_first_pp"] == 200
        assert measured["by_first_condition"]["default"]["losses"] == 16
        assert measured["by_first_condition"]["collection"]["wins"] == 16
        for period in comparison["by_period"]:
            assert period[group]["primary"]["wins"] == period[group]["primary"]["losses"] == 8

    with monkeypatch.context() as patch:
        patch.setattr(study, "grades_sha256", "0" * 64)
        with pytest.raises(ValueError, match="Unbound"):
            windows.execute(study)
    last = study.results / "16/008"
    lease = last / "lease.json"
    original = lease.read_bytes()
    lease.write_bytes((study.results / "01/001/lease.json").read_bytes())
    with pytest.raises(ValueError, match="Reused grading container"):
        windows.execute(study)
    lease.write_bytes(original)
    write(last / "row", {})
    with pytest.raises(ValueError, match="Wrong task"):
        windows.execute(study)


def test_prefix_is_auditable_but_never_gradable(study: Namespace, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(windows.native, "grade", lambda *a: pytest.fail("No grade before the last check"))
    collect(study, end=2)
    study.through = 2
    result = windows.execute(study)
    assert not result["complete"] and len(result["isolation"]["blocks"]) == 2
    study.action = "grade"
    with pytest.raises(ValueError, match="inventory"):
        windows.execute(study)
    collect(study, start=3)
    (study.responses / "16/008.meta.json").unlink()
    with pytest.raises(FileNotFoundError):
        windows.execute(study)
    assert not study.results.exists()


def test_exclude_both_histories_and_prevent_replay(study: Namespace, monkeypatch: pytest.MonkeyPatch):
    collect(study, end=1)
    study.through = 1
    folder = study.responses / "01"
    path, meta = folder / "008.response.json", folder / "008.meta.json"
    answer, record = json.loads(path.read_bytes()), json.loads(meta.read_bytes())
    for old in ("private-0-64", "private-2-35", "private-2-0"):
        write(meta, dict(record, response_sha256=write(path, dict(answer, id=old))))
        with pytest.raises(ValueError, match="Reused response"):
            windows.execute(study)
    write(path, answer)
    write(meta, record)
    with monkeypatch.context() as patch:
        patch.setattr(windows, "ORDER_SHA256", "0" * 64)
        with pytest.raises(ValueError, match="order drift"):
            windows.execute(study)
    unexpected = study.interrupted / "036.response.json"
    write(unexpected, {})
    with pytest.raises(ValueError, match="inventory"):
        windows.execute(study)
    unexpected.unlink()
    write(study.interrupted / "036.attempt.json", {"position": 36})
    with pytest.raises(ValueError, match="Interrupted history drift"):
        windows.execute(study)


def test_cli_validates_digests_without_printing_private_data(study: Namespace, capsys: pytest.CaptureFixture[str]):
    names = ("assets", "controls", "model_file", "directory", "previous", "interrupted")
    args = [s for name in names for s in ("--" + name.replace("_", "-"), str(getattr(study, name)))]
    assert windows.main([*args, "check", "--study-sha256", study.study_sha256]) == 0
    assert json.loads(capsys.readouterr().out)["confirmation_tasks"] == 0
    (study.directory / "16/008.request.json").write_bytes(b"private")
    assert windows.main([*args, "check", "--study-sha256", study.study_sha256]) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}
