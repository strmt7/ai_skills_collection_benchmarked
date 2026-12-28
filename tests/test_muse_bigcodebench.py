"""Offline contracts for the library pilot. Synthetic values here never count as observations."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

import _bigcodebench as bench
import _bigcodebench_runtime as native
import muse_bigcodebench as study
import pytest


def test_independent_selection_and_scope() -> None:
    rows = [
        dict(
            task_id=f"BigCodeBench/{n}",
            complete_prompt=f"Order a list ({n})",
            libs="['numpy']" if n % 2 else "['itertools']",
        )
        for n in range(50)
    ]
    picked = bench.select(rows)
    assert len(picked) == 32
    assert all(int(key.split("/")[1]) % 2 == 1 - i % 2 for i, key in enumerate(picked))
    for row in rows:
        row.update(canonical_solution="irrelevant", test="irrelevant")
    rows.extend(
        [
            dict(task_id=f"BigCodeBench/{n}", complete_prompt=p, libs=lib)
            for n, p, lib in (
                (51, "A sequence from a file", "['numpy']"),
                (52, "A sequence", "['os']"),
                (53, "Compute a mean", "['math']"),
            )
        ]
    )
    assert bench.select(rows[::-1]) == picked
    with pytest.raises(ValueError, match="repeated"):
        bench.select([*rows, rows[0]])
    with pytest.raises(ValueError, match="Incomplete"):
        bench.select(rows[:25])
    for row in rows[:50]:
        row["complete_prompt"] = "Repeated list"
    with pytest.raises(ValueError, match="Repeated"):
        bench.select(rows)


def test_paired_requests_use_installed_text_only_on_one_side(monkeypatch: pytest.MonkeyPatch) -> None:
    ids = study.development_tasks()[study.STUDY]
    tasks = [dict(task_id=k, complete_prompt=f"Independent prompt {i}") for i, k in enumerate(ids)]
    monkeypatch.setattr(study, "options", lambda model: {"model": model})
    plan, requests = study.campaign(tasks, b"guide", "fixture")
    assert len(requests) == 64
    for i, slot in enumerate(plan["schedule"]):
        arm = ("default", "collection", "collection", "default", "collection", "default", "default", "collection")[
            i % 8
        ]
        assert slot == dict(
            position=i + 1, condition=arm, task_id=ids[i // 2], request_sha256=study.sha256(requests[i])
        )
        text = ("guide\n\n" if arm == "collection" else "") + study.coding.PREFIX + tasks[i // 2]["complete_prompt"]
        assert json.loads(requests[i]) == {"model": "fixture", "messages": [{"role": "user", "content": text}]}
    with pytest.raises(ValueError):
        study.campaign(tasks[::-1], b"guide", "fixture")


@pytest.mark.parametrize(("wins", "losses", "advance"), [(1, 0, False), (2, 0, True), (5, 1, False)])
def test_screen_requires_two_passes_and_no_group_loss(wins: int, losses: int, advance: bool) -> None:
    rows = []
    for i in range(32):
        for arm in study.ARMS[::-1] if i % 4 in (1, 2) else study.ARMS:
            ok = (
                i % 2 == 0
                and i // 2 < wins
                and arm == "collection"
                or i % 2 == 1
                and i // 2 < losses
                and arm == "default"
            )
            rows.append(
                dict(
                    condition=arm,
                    status="pass" if ok else "timeout",
                    prompt_tokens=5,
                    generated_tokens=4096,
                    finish_reason="length",
                )
            )
    result = study.summarize(rows)
    assert result["advance_to_validation"] is advance
    assert result["groups"]["numpy_or_pandas"]["primary"]["wins"] == wins
    assert result["groups"]["other"]["primary"]["losses"] == losses
    assert result["groups"]["other"]["usage"]["default"]["truncated"] == 16
    with pytest.raises(ValueError):
        study.summarize(rows[:-1])
    rows[0], rows[1] = rows[1], rows[0]
    with pytest.raises(ValueError):
        study.summarize(rows)


def example() -> dict[str, Any]:
    return dict(
        task_id="fixture",
        complete_prompt="original",
        canonical_solution="ref",
        test="class TestCases:\n def test_value(self): pass",
    )


@pytest.mark.parametrize(
    "change",
    [
        "identity",
        "missing",
        "status",
        "issues",
        "solution",
        "lease",
        "packet",
        "native",
        "worker",
        "orphan",
        "aborted",
        "different_container",
        "unacknowledged",
    ],
)
def test_grade_requires_original_submission_and_native_evidence(tmp_path: Path, change: str) -> None:
    (tmp_path / "client").mkdir()
    (tmp_path / "packet").mkdir()
    stream = tmp_path / "client/010-evaluate.stdout.native"
    ack = tmp_path / "packet/stdout.native"
    lease = tmp_path / "lease.json"
    grade = tmp_path / "grade.json"
    result: dict[str, Any] = dict(task_id="fixture", status="pass", declared_tests=1, reported_issues=0)
    task = example()
    stream.write_bytes(study.encode(result))
    ack.write_bytes(study.encode(dict(sha256="a" * 64, uid=0, bytes=123)))
    process = dict(exit_code=0, termination_reason=None, job_active_processes_after_cleanup=0)
    identity = "c" * 64
    processes = tmp_path / "client/processes.json"
    transfer = tmp_path / "packet/process.json"
    transfer.write_bytes(study.encode(dict(process=process, argv=["container", "exec", identity])))
    run = dict(
        argv=["container", "exec", identity, "python", "-I", "-B", "/tmp/benchmark-inputs/worker.py"], process=process
    )
    processes.write_bytes(study.encode([run]))
    payload = dict(stage="closed", container_id=identity, resources=asdict(native.LIMITS), image_id=native.IMAGE_ID)
    lease.write_bytes(study.encode(payload))
    row = dict(
        worker_sha256=study.sha256(native.WORKER.read_bytes()),
        solution_sha256=study.sha256(b"text"),
        result=result,
        packet_sha256="a" * 64,
        native_sha256=study.sha256(stream.read_bytes()),
    )
    grade.write_bytes(study.encode(row))
    assert native.replay(tmp_path, task, b"text") == row
    if change == "lease":
        lease.write_bytes(study.encode({**payload, "stage": "running"}))
    elif change == "packet":
        ack.write_bytes(study.encode(dict(sha256="b" * 64)))
    elif change == "orphan":
        process["job_active_processes_after_cleanup"] = 1
        processes.write_bytes(study.encode([run]))
    elif change == "aborted":
        process["exit_code"] = 1
        processes.write_bytes(study.encode([run]))
    elif change == "different_container":
        lease.write_bytes(study.encode({**payload, "container_id": "d" * 64}))
    elif change == "unacknowledged":
        ack.write_bytes(study.encode(dict(sha256="a" * 64, uid=1, bytes=123)))
    elif change == "native":
        stream.write_bytes(b"diagnostic" + stream.read_bytes())
    elif change == "worker":
        row["worker_sha256"] = "b" * 64
    elif change != "solution":
        mutations: dict[str, dict[str, object]] = {
            "identity": {"task_id": "other"},
            "missing": {"declared_tests": 0},
            "status": {"status": "pending"},
            "issues": {"reported_issues": 1},
        }
        result.update(mutations[change])
        stream.write_bytes(study.encode(result))
        row["native_sha256"] = study.sha256(stream.read_bytes())
    grade.write_bytes(study.encode(row))
    with pytest.raises(ValueError):
        native.replay(tmp_path, task, b"edited" if change == "solution" else b"text")


def test_failed_reference_or_ineffective_negative_blocks_all_requests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bench, "problems", lambda path: [example() for _ in range(32)])
    calls = []

    def replay(out: Path, task: dict[str, Any], solution: bytes) -> dict[str, Any]:
        calls.append(solution)
        return {"result": {"status": "pass" if not solution else "fail"}}

    monkeypatch.setattr(native, "replay", replay)
    monkeypatch.setattr(study, "read_model", lambda path: pytest.fail("inadmissible freeze"))
    out = tmp_path / "unwritten"
    assert study.main(["--assets", ".", "--controls", ".", "freeze", "--model-file", "x", "--directory", str(out)]) == 1
    assert calls == [b"original\nref", b""] * 32
    assert not out.exists()


def test_matching_verdict_counts_do_not_admit_substituted_controls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def replay(out: Path, task: dict[str, Any], solution: bytes) -> dict[str, Any]:
        return {"result": {"status": "pass" if solution else "fail"}, "packet_sha256": "a" * 64}

    monkeypatch.setattr(native, "replay", replay)
    report = study.check_controls([example() for _ in range(32)], tmp_path, tmp_path)
    assert report["references"] == report["invalid_rejected"] == 32
    assert not report["qualified"]


def test_paired_failures_distinguish_timeouts_and_truncated_passes():
    rows = []
    for i in range(32):
        order = study.ARMS[::-1] if i % 4 in (1, 2) else study.ARMS
        for arm in order:
            status = "timeout" if i % 2 == 0 and arm == "default" else "fail" if i % 2 == 0 else "pass"
            rows.append(
                dict(
                    condition=arm,
                    status=status,
                    prompt_tokens=12,
                    generated_tokens=4096,
                    finish_reason="length" if arm == "collection" or i == 0 else "stop",
                )
            )
    result = study.summarize(rows)
    left, right = (result["groups"][name] for name in study.bench.GROUPS)
    assert left["paired_status"] == [
        dict(
            default="timeout",
            collection="fail",
            pairs=16,
            default_truncated=1,
            collection_truncated=16,
            both_truncated=1,
        )
    ]
    assert right["paired_status"] == [
        dict(
            default="pass", collection="pass", pairs=16, default_truncated=0, collection_truncated=16, both_truncated=0
        )
    ]
    assert right["primary"]["collection"] == 16 and left["primary"]["ties"] == 16
    assert not result["advance_to_validation"]
    rows[0]["finish_reason"] = "unknown"
    with pytest.raises(ValueError):
        study.summarize(rows)
