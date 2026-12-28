"""Transport fixtures exercise accounting and evidence rejection. No fixture contributes a benchmark score."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import _muse_pair as paired
import audit_muse_isolation as audit
import pytest


def test_reviewed_export_covers_every_pair() -> None:
    directory = Path(__file__).resolve().parents[1] / "artifacts/research/2026-12-26/muse-isolation"
    public = json.loads((directory / "cache.json").read_bytes())
    assert [row["study"] for row in public] == ["python", "reasoning", "ifeval", "ifeval-followup", "aime25"]
    switches: Counter[str] = Counter()
    labels = ["EvalPlus", "GSM8K and BBH", "IFEval pilot", "IFEval follow-up", "AIME 2025"]
    table = (directory / "README.md").read_text(encoding="utf-8")
    for row, label, expected in zip(public, labels, [(17, 18), (9, 10), (6, 6), (14, 14), (15, 15)], strict=True):
        key = row["study"]
        assert row["ok"] is True
        assert row["messages_sha256"] == audit.EXPECTED[key]
        assert row["plan_sha256"] == audit.PLANS[key]
        assert row["server_reset_verified"] is False
        assert sum(row["paired_prompt_token_deltas"].values()) * 2 == row["requests"]
        for arm, transitions in zip(paired.ARMS, expected, strict=True):
            all_requests = Counter(row["cached_tokens_histogram"][arm])
            assert all_requests.total() * 2 == row["requests"]
            changed = Counter(row["after_other_condition"][arm])
            assert changed.total() == transitions and changed <= all_requests
            assert max(map(int, changed)) <= 138
            for counts in (changed, all_requests, row["paired_prompt_token_deltas"]):
                assert all(k.isdecimal() and type(v) is int and v > 0 for k, v in counts.items())
        baseline = row["after_other_condition"]["default"]
        switches.update(baseline)
        ((tokens, pairs),) = row["paired_prompt_token_deltas"].items()
        line = f"| {label} | {pairs} | {tokens} in {pairs} | {expected[0]} | {baseline['0']} | "
        assert line + f"{max(map(int, baseline))} | {row['readiness_cached_tokens']} |" in table
    assert sum(row["requests"] for row in public) == 220
    assert switches == {"0": 26, "30": 4, "138": 31}


@pytest.fixture
def study(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    monkeypatch.setattr(paired, "MODEL_SHA256", paired.sha256(b"example"))
    settings = paired.options("example")
    tasks = [("one", False), ("two", True)]
    guide = b"private-guide"
    monkeypatch.setattr(audit, "inputs", lambda name, assets: (tasks, guide))
    monkeypatch.setitem(audit.EXPECTED, "python", audit.fingerprint(tasks, guide))
    control = {**settings, "messages": [{"role": "user", "content": "Reply with the single word READY."}]}
    bodies = [json.dumps(control, separators=(",", ":")).encode()]
    schedule = []
    for i, arm in enumerate(("default", "collection", "collection", "default"), 1):
        content = ("private-guide\n\n" if arm == "collection" else "") + tasks[(i - 1) // 2][0]
        body = paired.encode({**settings, "messages": [{"role": "user", "content": content}]})
        bodies.append(body)
        schedule.append({"position": i, "condition": arm, "request_sha256": paired.sha256(body)})
        (tmp_path / f"{i:03}.request.json").write_bytes(body)
    plan = paired.encode({"options": settings, "schedule": schedule, "guide_sha256": paired.sha256(guide)})
    (tmp_path / "plan.json").write_bytes(plan)
    monkeypatch.setitem(audit.PLANS, "python", paired.sha256(plan))
    for i, cached in enumerate([8, 0, 8, 15, 8]):
        total = 20 if i in (0, 1, 4) else 30
        message = {"role": "assistant", "content": "private-answer" if i else "READY"}
        response = paired.encode(
            {
                "choices": [{"message": message, "finish_reason": "stop"}],
                "id": f"private-id-{i}",
                "model": "example",
                "usage": {
                    "prompt_tokens": total,
                    "prompt_tokens_details": {"cached_tokens": cached},
                    "completion_tokens": 2,
                    "total_tokens": total + 2,
                },
                "timings": {"cache_n": cached, "prompt_n": total - cached, "predicted_n": 2},
            }
        )
        meta = {
            "request_sha256": paired.sha256(bodies[i]),
            "response_sha256": paired.sha256(response),
            "resolved": "example",
            "plan_sha256": paired.sha256(plan),
            "profile_revision": "private-revision",
            "position": i,
            "start": f"2026-01-01T12:00:0{i}+00:00",
        }
        (tmp_path / f"{i:03}.response.json").write_bytes(response)
        (tmp_path / f"{i:03}.meta.json").write_bytes(paired.encode(meta))
    return [
        "--study",
        "python",
        "--assets",
        str(tmp_path),
        "--directory",
        str(tmp_path),
        "--responses",
        str(tmp_path),
        "--json",
    ]


def test_private_replay_has_no_text_or_identifiers(study: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    assert audit.main(study) == 0
    text = capsys.readouterr().out
    assert "private" not in text and "example" not in text
    result = json.loads(text)
    assert result["requests"] == 4 and result["server_reset_verified"] is False
    assert result["paired_prompt_token_deltas"] == {"10": 2}
    assert result["readiness_cached_tokens"] == 8
    assert result["after_other_condition"] == {"default": {"8": 1}, "collection": {"8": 1}}
    assert result["cached_tokens_histogram"]["collection"] == {"8": 1, "15": 1}


def test_audit_uses_the_bound_metadata_snapshot(
    study: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = paired.bound_records

    def records(*args: Any, **kwargs: Any) -> Iterator[tuple[int, bytes, dict[str, Any]]]:
        for n, raw, meta in original(*args, **kwargs):
            (tmp_path / f"{n:03}.meta.json").write_bytes(b"replaced")
            yield n, raw, meta

    monkeypatch.setattr(audit, "bound_records", records)
    assert audit.main(study) == 0
    assert audit.main(study) == 1


@pytest.mark.parametrize("kind", ["oversized", "id", "revision", "position"])
@pytest.mark.parametrize("n", [0, 1])
def test_all_positions_reject_malformed_records(study: list[str], tmp_path: Path, kind: str, n: int) -> None:
    sidecar = tmp_path / f"{n:03}.meta.json"
    meta = json.loads(sidecar.read_bytes())
    if kind == "id":
        path = tmp_path / f"{n:03}.response.json"
        data = json.loads(path.read_bytes())
        data["id"] = " "
        path.write_bytes(paired.encode(data))
        meta["response_sha256"] = paired.sha256(path.read_bytes())
    elif kind == "position":
        meta["position"] = bool(n)
    elif kind == "revision":
        meta["profile_revision"] = 1
    payload = paired.encode(meta)
    sidecar.write_bytes(payload.ljust(8193) if kind == "oversized" else payload)
    assert audit.main(study) == 1


@pytest.mark.parametrize(
    "kind", ["cache", "fresh", "revision", "order", "session", "guide", "history", "control", "reuse"]
)
def test_failed_control_is_private(
    study: list[str], tmp_path: Path, kind: str, capsys: pytest.CaptureFixture[str]
) -> None:
    tag = "000" if kind == "control" else "004"
    file = tmp_path / f"{tag}.response.json"
    sidecar = tmp_path / f"{tag}.meta.json"
    data, meta = json.loads(file.read_bytes()), json.loads(sidecar.read_bytes())
    if kind == "cache":
        data["timings"]["cache_n"] += 1
    elif kind == "fresh":
        data["timings"]["prompt_n"] += 1
    elif kind == "revision":
        meta["profile_revision"] = "other"
    elif kind == "order":
        meta["start"] = "2026-01-01T12:00:01+00:00"
    elif kind == "reuse":
        data["id"] = "private-id-1"
    elif kind == "control":
        data["choices"][0]["message"]["content"] = "wrong"
    else:
        body = tmp_path / "004.request.json"
        request = json.loads(body.read_bytes())
        if kind == "session":
            request["session_id"] = "private"
        elif kind == "history":
            request["messages"].insert(0, {"role": "assistant", "content": "private"})
        else:
            request["messages"][0]["content"] = "private-guide\n\ntwo"
        body.write_bytes(paired.encode(request))
        meta["request_sha256"] = paired.sha256(body.read_bytes())
    file.write_bytes(paired.encode(data))
    meta["response_sha256"] = paired.sha256(file.read_bytes())
    sidecar.write_bytes(paired.encode(meta))
    assert audit.main(study) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}


def serial_study(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    key = "python-transfer"
    monkeypatch.setitem(audit.EXPECTED, key, audit.EXPECTED["python"])
    monkeypatch.setitem(audit.PLANS, key, audit.PLANS["python"])
    for i in range(5):
        path = tmp_path / f"{i:03}.meta.json"
        meta = json.loads(path.read_bytes())
        meta.update(run_id="fixture", elapsed_ms=100, end=meta["start"].replace("+00:00", ".100+00:00"))
        path.write_bytes(paired.encode(meta))
        fields = ("run_id", "position", "start", "plan_sha256", "profile_revision", "request_sha256")
        (tmp_path / f"{i:03}.attempt.json").write_bytes(paired.encode({field: meta[field] for field in fields}))


@pytest.mark.parametrize("change", ["retry", "overlap", "changed", "extra", "missing"])
def test_transfer_requires_one_ordered_uninterrupted_run(
    study: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    key = "python-transfer"
    serial_study(tmp_path, monkeypatch)
    report, digests = audit.verify_responses(key, tmp_path, tmp_path, tmp_path)
    assert report["server_reset_verified"] is False
    assert set(digests) == set(range(1, 5))
    assert all(
        value == paired.sha256((tmp_path / f"{i:03}.response.json").read_bytes()) for i, value in digests.items()
    )
    if change == "retry":
        (tmp_path / "003.retry").touch()
    elif change == "extra":
        (tmp_path / "005.attempt.json").touch()
    elif change == "missing":
        (tmp_path / "001.attempt.json").unlink()
    else:
        path = tmp_path / "001.meta.json"
        meta = json.loads(path.read_bytes())
        if change == "overlap":
            meta["end"] = "2026-01-01T12:00:03+00:00"
        else:
            meta["run_id"] = "replacement"
        path.write_bytes(paired.encode(meta))
    with pytest.raises(ValueError):
        audit.verify_responses(key, tmp_path, tmp_path, tmp_path)


@pytest.mark.parametrize("position", [1, 2, 3, 4])
def test_interruptions_have_no_scorable_output(study, tmp_path, monkeypatch, capsys, position):
    serial_study(tmp_path, monkeypatch)
    study[1] = "python-transfer"
    for i in range(position, 5):
        for kind in ("meta", "response") if i == position else ("meta", "response", "attempt"):
            (tmp_path / f"{i:03}.{kind}.json").unlink()
    assert audit.main(study) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}
    assert audit.main([*study, "--interrupted"]) == 0
    text = capsys.readouterr().out
    assert "private" not in text and "fixture" not in text
    data = json.loads(text)
    assert data["ok"] and not data["scorable"] and not data["complete"]
    assert data["scope"] == "unanswered_attempt"
    assert (data["assigned"], data["completed"], data["unanswered_position"], data["unattempted"]) == (
        4,
        position - 1,
        position,
        4 - position,
    )
    assert data["complete_pairs"] == (position - 1) // 2
    assert "records_sha256" not in data and "grades" not in data
    assert len(data["prefix_sha256"]) == 64
    with pytest.raises((ValueError, OSError)):
        audit.verify_responses("python-transfer", tmp_path, tmp_path, tmp_path)
    assert audit.main([*study, "--interrupted", "--score"]) == 1
    assert audit.main([*study[:-1], "--interrupted"]) == 1


@pytest.mark.parametrize(
    "change",
    [
        "complete",
        "legacy",
        "gap",
        "retry",
        "unplanned",
        "extra",
        "missing",
        "leftover",
        "request",
        "position",
        "run_id",
        "profile_revision",
        "plan_sha256",
        "request_sha256",
        "start",
        "naive",
        "later",
        "field",
    ],
)
def test_invalid_interruption_never_produces_a_report(study, tmp_path, monkeypatch, capsys, change):
    serial_study(tmp_path, monkeypatch)
    if change != "legacy":
        study[1] = "python-transfer"
    if change != "complete":
        (tmp_path / "004.meta.json").unlink()
        if change != "leftover":
            (tmp_path / "004.response.json").unlink()
    attempt = tmp_path / "004.attempt.json"
    if change == "gap":
        for kind in ("meta", "response"):
            (tmp_path / f"001.{kind}.json").unlink()
    elif change == "retry":
        (tmp_path / "004.retry").touch()
    elif change == "extra":
        (tmp_path / "005.attempt.json").touch()
    elif change == "missing":
        attempt.unlink()
    elif change == "request":
        (tmp_path / "004.request.json").write_bytes(b"edited")
    elif change == "unplanned":
        (tmp_path / "006.response.json").touch()
    elif change == "later":
        (tmp_path / "005.meta.json").touch()
    elif change not in ("complete", "legacy", "leftover"):
        raw = json.loads(attempt.read_bytes())
        if change == "naive":
            raw["start"] = "2026-01-01T12:00:04"
        else:
            raw[change] = {"start": "2026-01-01T12:00:03+00:00", "position": 3}.get(change, "changed")
        attempt.write_bytes(paired.encode(raw))
    assert audit.main([*study, "--interrupted"]) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}
