"""Model-free checks of the paired Muse controller and its reporting denominators."""

from __future__ import annotations

import json
from argparse import Namespace
from pathlib import Path
from typing import Any

import _muse_pair as paired
import muse_evalplus as m
import pytest

SOURCE = "d" * 40
GUIDE = b"guide only"
MODEL = "fixture"


@pytest.fixture(autouse=True)
def bind_control(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(paired, "MODEL_SHA256", m.sha256(MODEL.encode()))


def cohort() -> dict[str, Any]:
    return {
        task: {
            "task_id": task,
            "prompt": f"prompt {task}",
            "canonical_solution": "private reference",
            "base_input": [1],
            "plus_input": [2, 3],
        }
        for i in range(12)
        for task in (f"HumanEval/{i}", f"Mbpp/{i}")
    }


def response() -> dict[str, Any]:
    return {
        "model": MODEL,
        "choices": [
            {
                "message": {"role": "assistant", "content": "answer", "reasoning_content": "private"},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 15, "completion_tokens": 20},
    }


def test_balanced_identical_tasks() -> None:
    plan, requests = m.campaign(cohort(), SOURCE, GUIDE, MODEL)
    assert len(requests) == 48
    for i, task in enumerate(cohort()):
        start = i * 2
        a, b = plan["schedule"][start : start + 2]
        assert a["task_id"] == b["task_id"] == task
        assert {a["condition"], b["condition"]} == set(m.ARMS)
        assert a["condition"] == ("collection" if i % 4 in (1, 2) else "default")
        for slot in (a, b):
            raw = requests[slot["position"] - 1]
            assert m.sha256(raw) == slot["request_sha256"]
            prefix = "guide only\n\n" if slot["condition"] == "collection" else ""
            assert json.loads(raw) == {
                "model": MODEL,
                "stream": False,
                "reasoning_effort": "xhigh",
                "max_tokens": 4096,
                "messages": [{"role": "user", "content": prefix + m.PREFIX + f"prompt {task}"}],
            }
    with pytest.raises(ValueError):
        m.campaign({}, SOURCE, GUIDE, MODEL)
    with pytest.raises(ValueError):
        m.campaign(cohort(), SOURCE, b" ", MODEL)


def test_freeze_is_immutable_and_rechecked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = tmp_path / "study"
    monkeypatch.setattr(m, "WHEELS", {})
    monkeypatch.setattr(m, "PARSERS", {})
    monkeypatch.setattr(m, "problems", lambda _: cohort())
    monkeypatch.setattr(m, "historical_guide", lambda _: GUIDE)
    digest = m.freeze(tmp_path, SOURCE, folder, MODEL)["plan_sha256"]
    assert m.verify_plan(tmp_path, folder, digest)[1] == cohort()
    with pytest.raises(FileExistsError):
        m.freeze(tmp_path, SOURCE, folder, MODEL)
    with pytest.raises(ValueError):
        m.verify_plan(tmp_path, folder, "0" * 64)
    monkeypatch.setattr(m, "historical_guide", lambda _: b"changed")
    with pytest.raises(ValueError, match="Plan differs"):
        m.verify_plan(tmp_path, folder, digest)
    monkeypatch.setattr(m, "historical_guide", lambda _: GUIDE)
    (folder / "048.request.json").write_bytes(b"edited")
    with pytest.raises(ValueError):
        m.verify_plan(tmp_path, folder, digest)


def test_extract_final_only_and_retain_truncation() -> None:
    raw = response()
    text, fields = m.completion(m.encode(raw))
    assert text == b"answer"
    assert fields["transcript_sha256"] == m.sha256(m.encode(raw))
    assert b"private" not in m.encode(fields)
    raw["choices"][0]["finish_reason"] = "length"
    raw["choices"][0]["message"]["content"] = None
    text, fields = m.completion(m.encode(raw))
    assert text == b"" and fields["finish_reason"] == "length"


@pytest.mark.parametrize("change", ["model", "multi", "tools", "role", "extra", "float", "finish", "no_cost"])
def test_fail_closed(change: str) -> None:
    raw = response()
    choice = raw["choices"][0]
    if change == "model":
        raw["model"] = "unexpected"
    elif change == "multi":
        raw["choices"].append(choice)
    elif change == "tools":
        choice["message"]["tool_calls"] = [{}]
    elif change == "role":
        choice["message"]["role"] = "user"
    elif change == "extra":
        raw["usage"]["completion_tokens"] = 4097
    elif change == "float":
        raw["usage"]["completion_tokens"] = 1.0
    elif change == "finish":
        choice["finish_reason"] = "error"
    else:
        raw["usage"]["prompt_tokens"] = 0
    with pytest.raises(ValueError):
        m.completion(m.encode(raw))


def observation(plan: dict[str, Any], n: int, passed: bool) -> dict[str, Any]:
    slot = plan["schedule"][n - 1]
    result = {
        "task_id": slot["task_id"],
        "cases": {"base": 1, "plus": 2},
        "base": "pass",
        "plus": "pass" if passed else "fail",
    }
    evidence = {
        "result": result,
        "worker_sha256": m.sha256(m.WORKER.read_bytes()),
        "native_sha256": m.sha256((json.dumps(result) + "\n").encode()),
        "solution_sha256": "a" * 64,
        "packet_sha256": "b" * 64,
    }
    return {
        **slot,
        "plan_sha256": m.sha256(m.encode(plan)),
        "model": MODEL,
        "transcript_sha256": m.sha256(str(n).encode()),
        "prompt_tokens": 15,
        "generated_tokens": 40,
        "finish_reason": "stop" if passed else "length",
        "raw": evidence,
        "extracted": evidence,
    }


def test_matched_denominators_and_separate_base_results() -> None:
    tasks = cohort()
    plan, _ = m.campaign(tasks, SOURCE, GUIDE, MODEL)
    hits = {n: observation(plan, n, n in (2, 3, 5, 6)) for n in (1, 2, 3, 5, 6)}
    report = m.summarize(plan, tasks, hits)
    assert not report["complete"]
    human, mbpp = report["datasets"].values()
    row = human["metrics"]["extracted"]
    assert row["percent"] == {"default": 50, "collection": 100}
    assert [row[k] for k in ("wins", "losses", "ties", "unresolved", "delta_pp")] == [1, 0, 1, 10, 50]
    assert row["possible_full_delta_pp"] == [-75, 91.67]
    assert human["metrics"]["extracted_base"]["delta_pp"] == 0
    assert human["arms"]["default"]["truncated"] == 1
    assert mbpp["arms"]["collection"]["measured"] == 1
    assert mbpp["metrics"]["raw"]["delta_pp"] is None
    card = m.scorecard(report)
    assert "1/2 (50.00%)" in card and "Pending" in card and "+50.00" in card
    assert "private" not in card and "HumanEval/0" not in card


def test_single_pass_summary_refuses_repeated_or_missing_assignments() -> None:
    tasks = cohort()
    plan, _ = m.campaign(tasks, SOURCE, GUIDE, MODEL)
    rows = plan["schedule"]
    for schedule in (rows * 2, rows[:-1], [rows[1], *rows[1:]]):
        with pytest.raises(ValueError, match="one pair"):
            m.summarize(dict(plan, schedule=schedule), tasks, {})


def test_all_pairs_accounted() -> None:
    plan, _ = m.campaign(cohort(), SOURCE, GUIDE, MODEL)
    hits = {n: observation(plan, n, slot["condition"] == "default") for n, slot in enumerate(plan["schedule"], 1)}
    report = m.summarize(plan, cohort(), hits)
    assert report["complete"]
    for dataset in report["datasets"].values():
        assert dataset["metrics"]["raw"]["losses"] == 12
        assert dataset["metrics"]["extracted"]["possible_full_delta_pp"] == [-100, -100]


@pytest.mark.parametrize("change", ["digest", "reused", "position", "arm", "worker", "plan", "over", "unknown"])
def test_reject_foreign_receipts(change: str) -> None:
    plan, _ = m.campaign(cohort(), SOURCE, GUIDE, MODEL)
    hits = {i: observation(plan, i, True) for i in (1, 2)}
    row = hits[1]
    if change == "digest":
        row["raw"]["result"]["plus"] = "fail"
    elif change == "reused":
        row["transcript_sha256"] = hits[2]["transcript_sha256"]
    elif change == "position":
        row["position"] = True
    elif change == "arm":
        row["condition"] = "collection"
    elif change == "worker":
        row["raw"]["worker_sha256"] = "0" * 64
    elif change == "plan":
        row["plan_sha256"] = "0" * 64
    elif change == "over":
        row["generated_tokens"] = 4097
    else:
        hits[49] = row
    with pytest.raises(ValueError):
        m.summarize(plan, cohort(), hits)


def test_refuse_wrong_request_before_grading() -> None:
    plan, _ = m.campaign(cohort(), SOURCE, GUIDE, MODEL)
    for position in (0, 1, 49):
        with pytest.raises(ValueError):
            m.grade_slot(Namespace(position=position, request_sha256="a" * 64), plan)


def test_rank_windows_preserve_the_original_cohort_and_exclude_it_from_transfer() -> None:
    from _evalplus_pilot import select

    rows = [{"task_id": f"Mbpp/{i}", "prompt": f"Return list {i}"} for i in range(40)]
    expected = sorted(rows, key=lambda row: m.sha256(("python-sequences-v1/" + row["task_id"]).encode()))
    rows.append({"task_id": "extra", "prompt": "integer", "canonical_solution": "list"})
    assert select(rows) == expected[:12]
    assert select(rows[::-1], cohort=m.Cohort.TRANSFER) == expected[12:24]
    assert select(rows[::-1], cohort=m.Cohort.REVISED) == expected[24:36]
    with pytest.raises(ValueError):
        select(rows[:35], cohort=m.Cohort.REVISED)
    with pytest.raises(ValueError):
        select(rows[:23], cohort=m.Cohort.TRANSFER)


def test_installed_transfer_cannot_use_another_source_or_silently_switch_to_pilot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "study"
    selected = cohort()
    exposed = {key + "-prior": dict(item, prompt="old " + key) for key, item in selected.items()}
    monkeypatch.setattr(m, "WHEELS", {})
    monkeypatch.setattr(m, "PARSERS", {})
    monkeypatch.setattr(m, "installed_guide", lambda: GUIDE)
    monkeypatch.setattr(m, "problems", lambda _, *, cohort: selected if cohort is m.Cohort.TRANSFER else exposed)
    monkeypatch.setattr(
        m,
        "development_tasks",
        lambda: {
            name.lower(): [key for group in (exposed, selected) for key in group if key.startswith(name)]
            for name in ("HumanEval", "Mbpp")
        },
    )
    with pytest.raises(ValueError):
        m.freeze(tmp_path, SOURCE, folder, MODEL, followup=True)
    assert not folder.exists()
    digest = m.freeze(tmp_path, m.TRANSFER_SOURCE, folder, MODEL, followup=True)["plan_sha256"]
    plan, tasks = m.verify_plan(tmp_path, folder, digest)
    assert tasks == selected and plan["scope"] == m.TRANSFER_SCOPE
    assert plan["manifest_sha256"] == m.TRANSFER_MANIFEST
    assert len(plan["schedule"]) == 48
    for row in plan["schedule"]:
        data = (folder / f"{row['position']:03}.request.json").read_bytes()
        assert b"private reference" not in data and b"old " not in data
        assert (GUIDE in data) == (row["condition"] == "collection")
    monkeypatch.setattr(m, "historical_guide", lambda _: pytest.fail("unexpected historical lookup"))
    monkeypatch.setattr(m, "installed_guide", lambda: pytest.fail("unexpected package assembly"))
    for patch in (
        {"scope": "public_exposed_development"},
        {"scope": "unknown"},
        {"evaluator_memory_bytes": 1},
        {"manifest_sha256": "0" * 64},
        {"source": SOURCE},
    ):
        raw = m.encode({**plan, **patch})
        (folder / "plan.json").write_bytes(raw)
        with pytest.raises(ValueError):
            m.verify_plan(tmp_path, folder, m.sha256(raw))


@pytest.mark.parametrize("change", ["previous", "repeat", "substitution"])
def test_transfer_rejects_repeated_or_unregistered_prompts(change: str, monkeypatch: pytest.MonkeyPatch) -> None:
    selected = cohort()
    original = {key + "-prior": dict(value, prompt="old " + key) for key, value in selected.items()}
    groups = {
        name.lower(): [key for group in (original, selected) for key in group if key.startswith(name)]
        for name in ("HumanEval", "Mbpp")
    }
    if change == "previous":
        selected["Mbpp/0"]["prompt"] = original["HumanEval/2-prior"]["prompt"]
    elif change == "repeat":
        selected["Mbpp/0"]["prompt"] = selected["HumanEval/0"]["prompt"]
    else:
        groups["mbpp"][-1] = "Mbpp/other"
    monkeypatch.setattr(m, "problems", lambda _, *, cohort: selected if cohort is m.Cohort.TRANSFER else original)
    monkeypatch.setattr(m, "development_tasks", lambda: groups)
    with pytest.raises(ValueError):
        m.transfer_tasks(Path("unused"))


def test_transfer_screen_requires_both_datasets_and_both_deliveries() -> None:
    plan, _ = m.campaign(cohort(), SOURCE, GUIDE, MODEL)
    results = {i: observation(plan, i, False) for i in range(1, 49)}

    def passes() -> bool:
        return m.advances(m.summarize(plan, cohort(), results))

    assert not passes()
    results[2] = observation(plan, 2, True)
    assert passes()
    results[4] = observation(plan, 4, True)
    assert not passes()
    results[4]["extracted"] = observation(plan, 4, False)["extracted"]
    assert not passes()
    del results[4]
    assert not passes()


def test_transfer_requires_every_response_before_any_grade(monkeypatch: pytest.MonkeyPatch) -> None:
    import audit_muse_isolation as isolation

    plan, _ = m.campaign(cohort(), SOURCE, GUIDE, MODEL)
    flags = Namespace(responses=None, assets=None, directory=None)
    assert m.audited_transcripts(flags, plan) == {}
    plan["scope"] = m.TRANSFER_SCOPE
    with pytest.raises(ValueError):
        m.audited_transcripts(flags, plan)
    header = {"plan_sha256": m.sha256(m.encode(plan))}
    values = {n: m.sha256(str(n).encode()) for n in range(1, 49)}
    flags.responses = Path("unused")
    monkeypatch.setattr(isolation, "verify_responses", lambda *a: (header, values))
    assert m.audited_transcripts(flags, plan) == values
    flags.position = 1
    flags.request_sha256 = plan["schedule"][0]["request_sha256"]
    flags.response_sha256 = values[2]
    with pytest.raises(ValueError, match="Unaudited"):
        m.grade_slot(flags, plan, values)
    del values[48]
    with pytest.raises(ValueError, match="Incomplete"):
        m.audited_transcripts(flags, plan)


@pytest.mark.parametrize("changed", [None, "answer", "identity", "result", "cleaned", "allocation"])
def test_summary_uses_the_audited_response_and_both_native_receipts(tmp_path: Path, changed: str | None) -> None:
    transcript = m.encode(response())
    original, meta = m.completion(transcript)
    cleaned = b"pass\n"
    record: dict[str, Any] = dict(meta)
    for name, payload in (("raw", original), ("extracted", cleaned)):
        target = tmp_path / name
        target.mkdir()
        record[name] = {"solution_sha256": m.sha256(payload), "result": "fixture"}
        (target / "grade.json").write_bytes(m.encode(record[name]))
    (tmp_path / "extraction").mkdir()
    candidate = tmp_path / "extraction/01.py"
    candidate.write_bytes(cleaned)
    if changed is None:
        m.check_submission(tmp_path, record, transcript)
        return
    if changed == "answer":
        record["raw"]["solution_sha256"] = m.sha256(cleaned)
    elif changed == "identity":
        record["transcript_sha256"] = "a" * 64
    elif changed == "result":
        record["extracted"]["result"] = "other"
    elif changed == "allocation":
        (tmp_path / "raw/grade.json").write_bytes(b" " * 8193)
    else:
        candidate.write_bytes(original)
    with pytest.raises(ValueError):
        m.check_submission(tmp_path, record, transcript)


@pytest.mark.parametrize("interrupt", [False, True])
def test_serial_transfer_audits_once_but_rechecks_each_payload(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, interrupt: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    plan, _ = m.campaign(cohort(), SOURCE, GUIDE, MODEL)
    plan["scope"] = m.TRANSFER_SCOPE
    digest = m.sha256(m.encode(plan))
    destination = tmp_path / ".venv" / "results"
    args = [
        "--assets",
        str(tmp_path),
        "--directory",
        str(tmp_path),
        "grade-transfer",
        "--plan-sha256",
        digest,
        "--results",
        str(destination),
        "--responses",
        str(tmp_path),
        "--runtime",
        "unused",
    ]
    hashes = {}
    for n in range(1, 49):
        raw = m.encode(dict(response(), id=str(n)))
        hashes[n] = m.sha256(raw)
        (tmp_path / f"{n:03}.response.json").write_bytes(raw)
    calls = []

    def audit_once(flags, expected):
        calls.append("audit")
        assert expected == plan and flags.responses == tmp_path
        return hashes

    def grade(assets, runtime, output, task, reply, *, cohort):
        assert (
            cohort is m.Cohort.TRANSFER
            and reply == b"answer"
            and task == plan["schedule"][int(output.name) - 1]["task_id"]
        )
        calls.append(output.name)
        if interrupt and output.name == "001":
            (tmp_path / "002.response.json").write_bytes(b"changed")
        return {}, {}

    monkeypatch.setattr(m, "ROOT", tmp_path)
    monkeypatch.setattr(m, "verify_plan", lambda *a: (plan, cohort()))
    monkeypatch.setattr(m, "audited_transcripts", audit_once)
    monkeypatch.setattr(m, "grade_reply", grade)
    index = destination / "receipts.json"
    assert m.main(args) == int(interrupt)
    report = json.loads(capsys.readouterr().out)
    if interrupt:
        assert calls == ["audit", "001"] and not index.exists()
        assert (destination / "001/receipt.json").is_file()
        return
    assert calls == ["audit", *[f"{n:03}" for n in range(1, 49)]]
    assert report["graded"] == 48 and report["receipts_sha256"] == m.sha256(index.read_bytes())
    assert json.loads(index.read_bytes()) == {
        str(n): m.sha256((destination / f"{n:03}/receipt.json").read_bytes()) for n in range(1, 49)
    }
    assert m.main(args) == 1
    assert report["receipts_sha256"] == m.sha256(index.read_bytes())
