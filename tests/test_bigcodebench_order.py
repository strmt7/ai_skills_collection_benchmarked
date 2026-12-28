"""Cross-period controls for the fixed BigCodeBench order diagnostic. No generated grades count as evidence."""

from __future__ import annotations

import json
from itertools import product

import _bigcodebench_order as order
import muse_bigcodebench as study
import pytest
from _muse_pair import ARMS, encode, sha256


def rows():
    return json.loads(order.pinned(order.ORIGINAL, order.ORIGINAL_SHA256))["measurements"]


def test_same_answers_in_reverse_order_do_not_double_the_population():
    old = rows()
    repeat = order.reverse_pairs(old)
    assert order.reverse_pairs(repeat) == old
    groups = order.diagnostics(old, repeat)
    for name in study.bench.GROUPS:
        group = groups[name]
        assert group["tasks"] == 16
        assert group["changed_status"] == dict(default=0, collection=0)
        assert group["guided_first_minus_unguided_first_pp"] == 0
        assert group["positive_in_both_orders"]
        assert group["mean_gain_pp"] == study.summarize(old)["groups"][name]["primary"]["delta_pp"]
        assert sum(t["tasks"] for t in group["transitions"] if t["original"] == t["repeat"]) == 16


def test_first_answer_always_wins_across_both_runs():
    old = rows()
    repeat = order.reverse_pairs(old)
    for run in (old, repeat):
        for i, r in enumerate(run):
            run[i] = {**r, "status": "pass" if i % 2 == 0 else "timeout"}
    for report in order.diagnostics(old, repeat).values():
        assert report["changed_status"] == dict(default=16, collection=16)
        assert report["mean_gain_pp"] == 0
        assert report["guided_first_minus_unguided_first_pp"] == 200
        assert not report["positive_in_both_orders"]
        assert report["by_first_condition"]["default"]["losses"] == 16
        assert report["by_first_condition"]["collection"]["wins"] == 16


def test_each_possible_transition_once_per_group():
    old = rows()
    repeat = order.reverse_pairs(old)
    for i, verdicts in enumerate(product(("pass", "fail"), repeat=4)):
        for j in (0, 1):
            k = i * 4 + j * 2
            for n, run in enumerate((old, repeat)):
                for p in (k, k + 1):
                    run[p] = {**run[p], "status": verdicts[2 * n + ARMS.index(run[p]["condition"])]}
    for report in order.diagnostics(old, repeat).values():
        assert len(report["transitions"]) == 16
        assert all(t["tasks"] == 1 for t in report["transitions"])
        assert report["changed_status"] == dict(default=8, collection=8)
        assert not report["positive_in_both_orders"]


@pytest.mark.parametrize("change", ["same", "short", "extra", "unknown", "misordered"])
def test_wrong_assignment_is_not_a_repeat(change):
    original = rows()
    test = order.reverse_pairs(original)
    if change == "same":
        test = original
    elif change == "short":
        test.pop()
    elif change == "extra":
        test.append(test[-1])
    elif change == "unknown":
        test[1] = {**test[1], "status": "unknown"}
    else:
        test[0], test[1] = test[1], test[0]
    with pytest.raises(ValueError):
        order.diagnostics(original, test)


def fixture(folder, period, change=""):
    folder.mkdir()
    records = []
    for i in range(65):
        identity = f"{period}-{i}"
        if i == 64 and change == "shared":
            identity = "1-63"
        if i == 0 and change == "readiness":
            identity = "1-0"
        if i == 1 and change == "reused":
            identity = "2-0"
        raw = encode(dict(id=identity))
        (folder / f"{i:03}.response.json").write_bytes(raw)
        day = 1 if change == "overlap" else period
        meta = dict(
            position=i,
            run_id=1 if change == "run" else period,
            profile_revision="new" if change == "revision" else "original",
            start=f"2026-01-{day:02}T01:00:00+00:00",
            end=f"2026-01-{day:02}T02:00:00+00:00",
            response_sha256=sha256(raw),
        )
        records.append(meta)
        (folder / f"{i:03}.meta.json").write_bytes(encode(meta))
    return dict(records_sha256=sha256(encode(records)))


@pytest.mark.parametrize(
    "change", ["", "shared", "readiness", "reused", "overlap", "run", "revision", "metadata", "response"]
)
def test_period_binding(tmp_path, monkeypatch, change):
    previous = tmp_path / "prior"
    current = tmp_path / "repeat"
    original = tmp_path / "measurements.json"
    baseline = rows()
    original.write_bytes(encode(dict(isolation=fixture(previous, 1), measurements=baseline)))
    monkeypatch.setattr(order, "ORIGINAL", original)
    monkeypatch.setattr(order, "ORIGINAL_SHA256", sha256(original.read_bytes()))
    audit = fixture(current, 2, change)
    if change == "metadata":
        audit["records_sha256"] = "0" * 64
    elif change == "response":
        (previous / "030.response.json").write_bytes(b"{}")
    if change:
        with pytest.raises(ValueError):
            order.verify_runs(previous, current, audit)
    else:
        assert order.verify_runs(previous, current, audit) == baseline


def test_prepare_binds_requests_and_both_plan_digests(monkeypatch):
    messages = [str(i).encode() for i in range(64)]
    plan = {"schedule": [dict(position=i, request_sha256=sha256(raw)) for i, raw in enumerate(messages, 1)]}
    monkeypatch.setitem(order.PLANS, "bigcodebench", sha256(encode(plan)))
    with pytest.raises(ValueError, match="Original plan"):
        order.prepare(dict(plan, extra=True), messages)
    with pytest.raises(ValueError, match="Original request"):
        order.prepare(plan, [*messages[:-1], b"changed"])
    with pytest.raises(ValueError, match="repeat assignment"):
        order.prepare(plan, messages)
    expected = dict(
        plan,
        scope="library_order_diagnostic",
        original_plan_sha256=order.PLANS["bigcodebench"],
        original_measurements_sha256=order.ORIGINAL_SHA256,
        order_protocol_sha256=order.PROTOCOL_SHA256,
        schedule=[
            dict(position=i + 1, request_sha256=sha256(messages[i + 1 if i % 2 == 0 else i - 1])) for i in range(64)
        ],
    )
    monkeypatch.setitem(order.PLANS, order.STUDY, sha256(encode(expected)))
    assignment, requests = order.prepare(plan, messages)
    assert assignment == expected
    assert requests[::2] == messages[1::2]
    assert requests[1::2] == messages[::2]


def test_repeat_replay_retains_request_order_and_cannot_advance(tmp_path, monkeypatch):
    import audit_muse_isolation as audit

    args = study.build_parser().parse_args(
        [
            "--assets",
            str(tmp_path),
            "--controls",
            str(tmp_path),
            "replay",
            "--directory",
            str(tmp_path),
            "--responses",
            str(tmp_path),
            "--results",
            str(tmp_path),
            "--original-responses",
            str(tmp_path / "original"),
        ]
    )
    baseline = rows()
    repeated = order.reverse_pairs(baseline)
    hashes = {i: str(i) for i in range(1, 65)}
    tasks = [{"position": i} for i in range(32)]
    schedule = [dict(position=i, condition=r["condition"]) for i, r in enumerate(repeated, 1)]
    plan = dict(scope="library_order_diagnostic", schedule=schedule, options=dict(model="fixture"))
    seen: list[str] = []

    def verify(study_name, *args):
        assert study_name == order.STUDY
        return {"records_sha256": "fixture"}, hashes

    def raw(path, digest):
        if path.name == "plan.json":
            return encode(plan)
        if path.name == "index.json":
            assert sha256(encode(seen)) == digest
            return encode(seen)
        assert path.name == f"{int(digest):03}.response.json"
        return digest.encode()

    def replay(out, task, solution):
        pos = int(solution)
        assert out == tmp_path / f"{pos:03}" and task == tasks[(pos - 1) // 2]
        record = {"result": {"status": repeated[pos - 1]["status"]}}
        seen.append(sha256(encode([schedule[pos - 1], str(pos), record])))
        return record

    monkeypatch.setattr(audit, "verify_responses", verify)
    monkeypatch.setattr(study, "pinned", raw)
    monkeypatch.setattr(study, "campaign", lambda *a: (plan, []))
    monkeypatch.setattr(study.coding, "installed_guide", lambda: b"fixture")
    monkeypatch.setattr(order, "prepare", lambda *a: a)
    monkeypatch.setattr(order, "verify_runs", lambda *a: baseline)
    monkeypatch.setattr(study, "completion", lambda raw: (raw, repeated[int(raw) - 1]))
    monkeypatch.setattr(study.native, "replay", replay)
    report = study.score(args, tasks)
    assert "advance_to_validation" not in report
    assert report["scope"] == "library_order_diagnostic"
    assert report["groups"] == study.summarize(baseline)["groups"]
    assert report["order_diagnostics"] == order.diagnostics(baseline, repeated)
    assert [r["condition"] for r in report["measurements"]] == [r["condition"] for r in repeated]
    hashes.pop(64)
    with pytest.raises(ValueError, match="Incomplete"):
        study.score(args, tasks)
    assert len(seen) == 64
