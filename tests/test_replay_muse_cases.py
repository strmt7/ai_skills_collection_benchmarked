"""Case replay diagnostics cannot modify or replace paired task grades."""

from __future__ import annotations

import hashlib
import io
import json
import tarfile
from dataclasses import asdict

import pytest
import replay_muse_cases as cases


def grade(base="pass", plus="fail"):
    return {"base": base, "plus": plus, "cases": {"base": 1, "plus": 3}}


@pytest.mark.parametrize(
    "trace",
    [
        None,
        [],
        {},
        {"base": ["pass", [1]]},
        {"base": ["pass", [1]], "plus": ["fail", []], "extra": 0},
        {"base": ["pass", []], "plus": ["fail", [0, 1, 0]]},
        {"base": ["pass", [True]], "plus": ["fail", [0, 1, 0]]},
        {"base": ["fail", [0]], "plus": ["fail", [0, 1, 0]]},
        {"base": ["pass", [1]], "plus": ["fail", [1, 1, 1]]},
        {"base": ["pass", [1]], "plus": ["fail", [0, 1]]},
        {"base": ["pass", [1]], "plus": ["fail", [0, 1, 0, 1]]},
        {"base": ["pass", [1]], "plus": ["fail", [0, 1, 2]]},
        {"base": ["pass", [1]], "plus": ["fail", [0, 1, 1.0]]},
        {"base": ["pass", [1]], "plus": ["fail", "011"]},
        {"base": ["pass", [1]], "plus": ["fail"]},
        {"base": ["pass", [1]], "plus": ["timeout", []]},
    ],
)
def test_incomplete_or_contradictory_evidence_fails(trace):
    with pytest.raises(ValueError):
        cases.validate(trace, grade())


def test_pre_case_failure_has_no_case_outcomes():
    row = cases.validate({"base": ["pass", [1]], "plus": ["fail", []]}, grade())
    assert cases.overlap(row["plus"], [1, 0, 1], 3) == {"cases": 3, "unobserved_pairs": 3}
    assert cases.overlap([], [], 3) == {"cases": 3, "unobserved_pairs": 3}


def test_complete_traces_preserve_direction_and_intersection():
    assert cases.overlap([1, 1, 0, 0, 1], [1, 0, 1, 0, 0], 5) == {
        "cases": 5,
        "unobserved_pairs": 0,
        "both_failed": 1,
        "both_passed": 1,
        "default_only_passed": 2,
        "collection_only_passed": 1,
    }
    with pytest.raises(ValueError):
        cases.overlap([0, 1], [0, 1], 3)


def pair():
    return {
        1: {"condition": "collection", "task_id": "sample", "extracted": {"result": grade()}},
        2: {"condition": "default", "task_id": "sample", "extracted": {"result": grade(plus="pass")}},
    }


def test_pair_selection_keeps_both_answers_to_any_miss():
    records = pair()
    assert cases.selected_pairs(records) == [(1, 2)]
    records[1]["extracted"]["result"] = grade(plus="pass")
    assert cases.selected_pairs(records) == []
    records[2]["extracted"]["result"] = grade(base="fail", plus="pass")
    assert cases.selected_pairs(records) == [(1, 2)]
    records[1]["condition"] = "default"
    with pytest.raises(ValueError, match="Unmatched"):
        cases.selected_pairs(records)


@pytest.mark.parametrize("size", [0, 1, 511, 512, 513, 8192, 10240])
def test_packet_identity_matches_independent_archive(size):
    files = {"worker.py": b"payload", "input": b"*" * size}
    body = io.BytesIO()
    with tarfile.open(fileobj=body, mode="w|", format=tarfile.PAX_FORMAT) as stream:
        for name, value in sorted(files.items()):
            entry = tarfile.TarInfo(name)
            entry.mode = 0o444
            entry.size = len(value)
            stream.addfile(entry, io.BytesIO(value))
    raw = body.getvalue()
    assert cases.packet_identity(files) == {"uid": 0, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


@pytest.mark.parametrize("drift", ["none", "payload", "lease", "identity", "process", "worker", "stdout", "ack"])
def test_check_reads_the_bound_native_stream_only(tmp_path, monkeypatch, drift):
    files = {"worker.py": b"test"}
    ack = cases.packet_identity(files)
    output = b'{"base":["pass",[1]],"plus":["fail",[0,1,1]]}'
    worker = {
        "argv": ["container", "/tmp/benchmark-inputs/worker.py"],
        "process": {
            "exit_code": 0,
            "termination_reason": None,
            "job_active_processes_after_cleanup": int(drift == "process"),
        },
    }
    inputs = {key: cases.sha256(value) for key, value in files.items()}
    packet = dict(packet=ack["sha256"], native=cases.sha256(output), inputs=inputs)
    lease = dict(
        container_id="container",
        stage="closed",
        image_id=cases.pilot.IMAGE_ID,
        resources=asdict(cases.pilot.TRANSFER_LIMITS),
    )
    if drift == "payload":
        files["worker.py"] = b"changed"
    if drift == "lease":
        lease["stage"] = "unknown"
    if drift == "identity":
        lease["container_id"] = "different"
    if drift == "worker":
        inputs.clear()
    if drift == "stdout":
        output += b" "
    if drift == "ack":
        ack["uid"] = False
    (tmp_path / "packet").mkdir()
    (tmp_path / "client").mkdir()
    (tmp_path / "client/010-evaluate.stdout.native").write_bytes(output)
    for filename, value in (
        ("capture.json", packet),
        ("lease.json", lease),
        ("client/processes.json", [worker]),
        ("packet/stdout.native", ack),
        ("packet/process.json", worker),
    ):
        (tmp_path / filename).write_text(json.dumps(value), encoding="utf-8")
    monkeypatch.setattr(cases.pilot, "run_worker", lambda *a, **k: pytest.fail("unexpected native execution"))
    if drift != "none":
        with pytest.raises(ValueError):
            cases.observe(tmp_path, files, grade(), None)
    else:
        flags, _ = cases.observe(tmp_path, files, grade(), None)
        assert flags == {"base": [1], "plus": [0, 1, 1]}


def test_untrusted_option_value_is_private(capsys):
    with pytest.raises(SystemExit):
        cases.main(["--private-name"])
    assert "private-name" not in capsys.readouterr().err


def test_all_controls_precede_both_arms(tmp_path, monkeypatch):
    from argparse import Namespace

    records = pair()
    for pos in records:
        source = b"private code " + str(pos).encode()
        folder = tmp_path / f"{pos:03d}/extraction"
        folder.mkdir(parents=True)
        (folder / "01.py").write_bytes(source)
        records[pos]["extracted"]["solution_sha256"] = cases.sha256(source)
    monkeypatch.setattr(cases, "archived", lambda _: ({"sample": {"task_id": "sample"}}, records))
    monkeypatch.setattr(cases.pilot, "WHEELS", {})
    labels = []

    def observation(path, files, expected, runtime):
        assert runtime is None
        labels.append(path.name)
        if path.name == "reference":
            assert "solution.py" not in files
            return {"base": [1], "plus": [1, 1, 1]}, "ref"
        if path.name == "negative":
            assert files["solution.py"] == b"pass\n"
            return {"base": [], "plus": []}, "neg"
        if path.name == "collection":
            assert files["solution.py"] == b"private code 1"
            return {"base": [1], "plus": [0, 1, 1]}, "guided"
        assert files["solution.py"] == b"private code 2"
        return {"base": [1], "plus": [1, 1, 1]}, "baseline"

    monkeypatch.setattr(cases, "observe", observation)
    args = Namespace(cases=tmp_path / "out", results=tmp_path, runtime=None)
    summary = cases.diagnose(args)
    assert labels == ["reference", "negative", "collection", "default"]
    assert summary["diagnosed_pairs"] == 1
    assert summary["pairs"][0]["plus"]["default_only_passed"] == 1
    assert "private code" not in json.dumps(summary)
    assert not args.cases.exists()


def test_refuse_new_capture_in_existing_directory(tmp_path, monkeypatch):
    from argparse import Namespace

    monkeypatch.setattr(cases, "archived", lambda _: ({}, {}))
    monkeypatch.setattr(cases.pilot, "ROOT", tmp_path)
    root = tmp_path / ".venv/cases"
    root.mkdir(parents=True)
    with pytest.raises(FileExistsError):
        cases.diagnose(Namespace(cases=root, runtime=tmp_path / "runtime"))
    with pytest.raises(ValueError, match="Private case storage"):
        cases.diagnose(Namespace(cases=tmp_path / "outside", runtime=tmp_path / "runtime"))


def test_replay_needs_explicit_mode_and_keeps_paths_private(capsys, monkeypatch):
    flags = [
        value for name in ("assets", "responses", "directory", "results", "cases") for value in ("--" + name, "private")
    ]
    for mode in ([], ["--check", "--runtime", "private"]):
        with pytest.raises(SystemExit):
            cases.main([*flags, *mode])

    def fail(_):
        raise ValueError("private path")

    monkeypatch.setattr(cases, "diagnose", fail)
    assert cases.main([*flags, "--check"]) == 1
    captured = capsys.readouterr()
    assert "private" not in captured.err + captured.out
    assert not json.loads(captured.out)["ok"]
