"""Verify complete registration, honest control failures and condition separation."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import _muse_pair as paired
import muse_transfer as study
import pytest
import qualify_swebench_multilingual as publisher

DIGEST = "643a84042e860a86248f876599008b8c8c24f954c11d210bc94c8f94be80f69e"
FIRST, HELD, *OTHERS = publisher.TRANSFER_CASES


def test_published_protocol() -> None:
    plan, cases = study.cohort(DIGEST)
    assert paired.pinned(study.GUIDE, plan["guide_sha256"])
    assert set(cases).isdisjoint(publisher.CASES + publisher.NAVIGATION_CASES)
    assert len(publisher.CONTROLS) == 20
    count = 0
    eligible = []
    for key, case in cases.items():
        assert publisher.CONTROLS[key] == study.REPORT
        observed = case["observed"]
        if observed["holds"]:
            assert plan["assignments"][key] is None
            continue
        eligible.append(key)
        count += observed["reference"]["executed"]
        assert observed["reference"]["resolved"] and not observed["unchanged"]["resolved"]
        assert observed["reference"]["statuses"] == {"PASSED": case["inputs"]["pass_to_pass"] + 1}
        assert observed["unchanged"]["statuses"] == {"PASSED": case["inputs"]["pass_to_pass"], "FAILED": 1}
    assert [key[-4:] for key in eligible] == ["7523", "7998", "8064", "8075"]
    assert count == 396


@pytest.mark.parametrize("change", ["drop", "extra", "enable", "disable", "repeat", "unbalance", "digest", "controls"])
def test_population_drift(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str) -> None:
    plan, _ = study.cohort(DIGEST)
    slots = plan["assignments"]
    if change == "drop":
        del slots[HELD]
    elif change == "extra":
        slots["unregistered"] = None
    elif change == "enable":
        slots[HELD] = slots[FIRST]
    elif change == "disable":
        slots[FIRST] = None
    elif change == "repeat":
        slots[FIRST]["plan_sha256"] = next(slot["plan_sha256"] for key, slot in slots.items() if slot and key != FIRST)
    elif change == "unbalance":
        slots[FIRST]["first"] = "collection"
    elif change == "digest":
        slots[FIRST]["plan_sha256"] = "x" * 64
    else:
        plan["controls_sha256"] = "0" * 64
    changed = tmp_path / "manifest"
    changed.write_bytes(paired.encode(plan))
    monkeypatch.setattr(study, "MANIFEST", changed)
    with pytest.raises(ValueError):
        study.cohort(paired.sha256(changed.read_bytes()))


@pytest.mark.parametrize("first", paired.ARMS)
def test_prescribed_order_and_only_guide_difference(
    first: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan, cases = study.cohort(DIGEST)
    plan["assignments"][FIRST]["first"] = first
    files = {"src/A.php": "function change() {}\n"}
    cases[FIRST]["source_count"] = len(files)
    monkeypatch.setattr(paired, "MODEL_SHA256", paired.sha256(b"example"))
    monkeypatch.setattr(study.repair, "project_issue", lambda *_: "change")
    monkeypatch.setattr(study, "sources", lambda *_: files)
    assignment = study.prepare(FIRST, cases[FIRST], plan, tmp_path, tmp_path, "example")
    assignment.save(tmp_path / "paired")
    prompts = {}
    for i, slot in enumerate(assignment.plan["schedule"], 1):
        assert (slot["condition"] == first) == (i <= 2)
        path = tmp_path / "paired" / f"{i:03}.request.json"
        if i % 2:
            raw = path.read_bytes()
            assert paired.sha256(raw) == slot["request_sha256"]
            request = json.loads(raw)
            (message,) = request.pop("messages")
            assert request == assignment.plan["options"] and message["role"] == "user"
            prompts[slot["condition"]] = message["content"]
        else:
            assert slot["depends_on"] == i - 1 and not path.exists()
    guide = study.GUIDE.read_text(encoding="utf-8")
    assert prompts["collection"] == guide + "\n\n" + prompts["default"]
    assert guide not in prompts["default"]
    cases[FIRST]["source_count"] += 1
    with pytest.raises(ValueError, match="inventory drift"):
        study.prepare(FIRST, cases[FIRST], plan, tmp_path, tmp_path, "example")


def test_held_or_modified_input_stops_before_run(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = str(tmp_path / "private")
    for task, digest in [(HELD, DIGEST), (FIRST, "0" * 64)]:
        args = ["--json", "--task", task, "--manifest-sha256", digest, "--run", path, "--parquet", path]
        assert study.main([*args, "--model-file", path, "freeze", "--runtime", path, "--output", path]) == 1
        assert json.loads(capsys.readouterr().out) == {"ok": False}
        assert not Path(path).exists()


def test_incomplete_results_never_grade(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = tmp_path / "log"
    log.write_bytes(b"fixture")
    spec = SimpleNamespace(instance_id="case")
    report: dict[str, Any] = {"patch_successfully_applied": True, "resolved": True}
    grader = SimpleNamespace(
        get_logs_eval=lambda *_: ({"one": "PASSED"}, True),
        get_eval_report=lambda *_: {"case": report},
        parse_test_exit_code=lambda _: 0,
    )
    monkeypatch.setattr(publisher, "import_module", lambda _: grader)
    monkeypatch.setattr(publisher, "test_summary", lambda *_: (0, 2))
    with pytest.raises(publisher.IncompleteLog):
        publisher.summarize_log(spec, log, "patch", {"test_files": 1}, grader)
    logs = {"unchanged": log, "reference": log}
    result = publisher.compare_controls(spec, logs, "patch", {"test_files": 1})
    assert result["holds"] == ["unchanged_incomplete_log", "reference_incomplete_log"]
    assert result["unchanged"] == result["reference"] == {"resolved": None, "test_exit": 0, "executed": 2, "parsed": 1}
    report["resolved"] = 1
    with pytest.raises(ValueError, match="Inconsistent"):
        publisher.compare_controls(spec, logs, "patch", {"test_files": 1})
