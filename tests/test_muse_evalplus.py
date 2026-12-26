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
