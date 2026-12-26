"""Exercise the fixed second TestEval cohort without launching subjects."""

from __future__ import annotations

import json
from collections import Counter

import collect_testeval_submission as collector
import prepare_testeval_inputs as prepare
import pytest
import select_testeval_tasks as selection
import summarize_testeval_pilot as summary
from _lib_b.io_utils import dumps_deterministic


def test_followup_preserves_original_schedule_and_excludes_all_exposures():
    original = collector.load_profile()
    raw, profile, second = collector.load_profile(followup=True)
    _, first_profile, first = original
    assert raw == dumps_deterministic(profile).encode()
    assert first_profile["selection_sha256"] != profile["selection_sha256"]
    assert collector.sha256(dumps_deterministic(second).encode()) == profile["selection_sha256"]
    assert first["selection_seed"] == second["selection_seed"]
    assert first["publisher"] == second["publisher"]
    previous = {row["task_num"] for row in first["previous_exposures"] + first["selected"]}
    assert previous == {row["task_num"] for row in second["previous_exposures"]}
    assert previous.isdisjoint(row["task_num"] for row in second["selected"])
    assert Counter(row["publisher_difficulty"] for row in second["selected"]) == {1: 4, 2: 4, 3: 4}
    orders = Counter(tuple(row["condition_order"]) for row in second["selected"])
    assert len(orders) == 6 and set(orders.values()) == {2}
    assert second["execution_admitted"] is False
    assert collector.load_profile() == original


def test_followup_exhaustion_cannot_recycle_tasks():
    frame = json.loads((selection.PILOT / "frame.json").read_bytes())
    frame["previous_exposures"] = []
    frame["tasks_by_difficulty"]["1"] = frame["tasks_by_difficulty"]["1"][:7]
    raw = dumps_deterministic(frame).encode()
    assert selection.select(raw)["planned_attempts"] == 36
    with pytest.raises(ValueError, match="fewer than four"):
        selection.followup_selection(raw)


def test_followup_rejects_replaced_selection(monkeypatch):
    monkeypatch.setattr(collector, "FOLLOWUP_SELECTION", "0" * 64)
    with pytest.raises(ValueError, match="frozen selection"):
        collector.load_profile(followup=True)


def test_shared_assets_keep_both_projections_and_fail_on_corruption(tmp_path, monkeypatch):
    _, first, _ = collector.load_profile()
    _, followup, second = collector.load_profile(followup=True)
    new_name = collector.projection_name(followup)
    assert new_name != collector.projection_name(first)
    assert first["python_environment"] == followup["python_environment"]
    assert first["image_reference"] == followup["image_reference"]
    original = first["publisher_inputs"].copy()
    original.pop("selected.jsonl")
    assert followup["publisher_inputs"] == {**original, new_name: collector.FOLLOWUP_PROJECTION}
    monkeypatch.setattr(prepare, "ROOT", tmp_path)
    output = tmp_path / ".venv" / "assets"
    output.mkdir(parents=True)
    prior = output / "selected.jsonl"
    prior.write_bytes(b"first projection")
    (output / new_name).write_bytes(b"wrong projection")
    monkeypatch.setattr(prepare, "download", lambda *_: pytest.fail("No download expected"))
    read = prepare.read_asset

    def cached(path, digest):
        if path.name == new_name:
            return read(path, digest)
        assert path != prior
        return b"shared inputs"

    monkeypatch.setattr(prepare, "read_asset", cached)
    with pytest.raises(ValueError, match="frozen identity"):
        prepare.prepare(output, followup=True)
    assert prior.read_bytes() == b"first projection"
    assert (output / new_name).read_bytes() == b"wrong projection"
    with pytest.raises(ValueError, match="outside"):
        collector.publisher_inputs(followup, second, {"task_id": second["previous_exposures"][0]["task_num"]}, output)


def test_report_cannot_relabel_the_first_cohort():
    path = collector.ROOT / "artifacts/research/2026-12-26/testeval-comparison/observations.json"
    previous = json.loads(path.read_bytes())
    assert summary.summarize(previous)["arms"]["default"]["attempts"] == 12
    previous["selection_sha256"] = collector.FOLLOWUP_SELECTION
    with pytest.raises(ValueError, match="assignment"):
        summary.summarize(previous)


def test_followup_cli_excludes_unsealed_inputs(capsys):
    options = [
        arg for flag in ("plan", "suite", "defects", "assets", "runtime", "output") for arg in ("--" + flag, "unused")
    ]
    with pytest.raises(SystemExit) as exc:
        collector.main([*options, "--followup"])
    assert exc.value.code == 2
    assert "requires a sealed handoff" in capsys.readouterr().err


def test_followup_receipt_requires_a_distinct_destination(tmp_path, capsys):
    assert selection.main(["--followup"]) == 1
    assert "separate --output" in capsys.readouterr().out
    output = tmp_path / "next.json"
    args = ["--followup", "--output", str(output)]
    assert selection.main(args) == 0
    assert selection.main([*args, "--check"]) == 0
    assert collector.sha256(output.read_bytes()) == collector.FOLLOWUP_SELECTION
    output.write_bytes((selection.PILOT / "selection.json").read_bytes())
    assert selection.main([*args, "--check"]) == 1
