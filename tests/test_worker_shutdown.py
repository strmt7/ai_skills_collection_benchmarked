"""Verify failure classification and reject incomplete worker shutdown records offline."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import qualify_worker_shutdown as shutdown

RESEARCH = Path(__file__).resolve().parents[1] / "artifacts/research"


def capture(mode: str = "exit"):
    return json.loads((RESEARCH / "2026-12-26/codex-0180/shutdown.json").read_bytes())["cases"][mode]


@pytest.mark.parametrize("source", ["2026-12-15/package-discovery", "2026-12-18/worker-refresh"])
def test_previous_package_discovery_inputs_are_not_current(source):
    archive = RESEARCH / source / "shutdown.json"
    previous = json.loads(archive.read_bytes())["cases"]["exit"]
    with pytest.raises(ValueError, match="worker inputs"):
        shutdown.check_active(dict(previous["observed_after"], inputs=previous["inputs"]))


def test_previous_worker_inputs_are_not_current():
    archive = RESEARCH / "2026-12-15/worker-shutdown/controls.json"
    earlier = json.loads(archive.read_bytes())["runs"][0]["cases"]["exit"]
    with pytest.raises(ValueError, match="worker inputs"):
        shutdown.check_active(dict(earlier["observed_after"], inputs=earlier["inputs"]))


@pytest.mark.parametrize("mode,output", [("exit", b""), ("output_limit", b"!" * 4097)])
def test_job_exit_is_not_a_successful_trial(mode, output):
    case = capture(mode)
    assert case["submission_admitted"] is False and case["grade"] is None
    job = case["job"]
    shutdown.check_job(job, mode, output, b"")
    for field, replacement in (
        ("exit_code", 0),
        ("job_active_processes_after_cleanup", 1),
        ("assigned_before_resume", False),
        ("windows_job", False),
        ("kill_on_close", False),
        ("output_limit_bytes", 4097),
        ("termination_reason", "timeout"),
        ("output_bytes", len(output) + 1),
    ):
        with pytest.raises(ValueError):
            shutdown.check_job({**job, field: replacement}, mode, output, b"")
    with pytest.raises(ValueError):
        shutdown.check_job(job, mode, output, b"diagnostic")
    with pytest.raises(ValueError):
        shutdown.check_job(job, mode, output + b"x", b"")


@pytest.mark.parametrize("change", ["input", "client", "pid", "state", "start", "parent", "args", "alias"])
def test_worker_identity_and_live_child(change):
    case = capture()
    observation = dict(case["observed_after"], inputs=case["inputs"])
    shutdown.check_active(observation)
    shell, child = observation["processes"]
    if change == "input":
        observation["inputs"].pop("worker.py")
    elif change == "client":
        observation["executable"] = "other"
    elif change == "pid":
        child["pid"] = True
    elif change == "state":
        child["state"] = "Z"
    elif change == "start":
        child["start_ticks"] = shell["start_ticks"] - 1
    elif change == "parent":
        child["parent"] = shell["parent"]
    elif change == "args":
        child["args"] = ["sleep", "1"]
    else:
        child["pid"] = shell["pid"]
    with pytest.raises(ValueError):
        shutdown.check_active(observation)


@pytest.mark.parametrize("change", ["reason", "clock", "age", "grace", "expired", "uid", "missing", "extra"])
def test_require_native_heartbeat_expiry_before_fixture_can_finish(change):
    start = dict(pid=9, uid=0, lease_seconds=360, heartbeat_grace_seconds=16)
    end = dict(reason="heartbeat_expired", elapsed_seconds=18.2, heartbeat_age_seconds=16.02)
    entries = [start, end]

    def report():
        return b"\n".join(json.dumps(row).encode() for row in entries)

    assert shutdown.watchdog(report()) == end
    if change == "reason":
        end["reason"] = "maximum_expired"
    elif change == "clock":
        end["elapsed_seconds"] = 15.9
    elif change == "age":
        end["heartbeat_age_seconds"] = 15.99
    elif change == "grace":
        start["heartbeat_grace_seconds"] = 15
    elif change == "expired":
        end["elapsed_seconds"] = 60
    elif change == "uid":
        start["uid"] = False
    elif change == "missing":
        entries.pop()
    else:
        entries.append(end)
    with pytest.raises(ValueError):
        shutdown.watchdog(report())


@pytest.mark.parametrize("name", ["result.json", "handoff.json", "grade.json", "grader"])
def test_interrupted_lease_cannot_supply_a_result(tmp_path, name):
    (tmp_path / name).touch()
    with pytest.raises(ValueError, match="Interrupted run"):
        shutdown.case(tmp_path, "exit")


def test_no_credit_for_reused_container_or_missing_case(tmp_path, monkeypatch):
    def repeated(path, mode):
        return {"container_sha256": "a" * 64}

    monkeypatch.setattr(shutdown, "case", repeated)
    with pytest.raises(ValueError, match="Reused"):
        shutdown.reconcile(tmp_path)


def test_no_implicit_execution_on_replay(tmp_path):
    with pytest.raises(SystemExit):
        shutdown.main(["--check", str(tmp_path), "--runtime", "unused"])
    with pytest.raises(SystemExit):
        shutdown.main(["--output", str(tmp_path)])
    assert shutdown.main(["--check", str(tmp_path), "--json"]) == 1
    assert shutdown.main(["--output", str(tmp_path), "--runtime", "unused"]) == 1
    assert list(tmp_path.iterdir()) == []


def build_capture(path: Path, mode: str) -> None:
    """Reconstruct two public observations with synthetic leases and monitor output."""
    case = capture(mode)
    identity = ("a" if mode == "exit" else "b") * 64
    token = identity[:32]
    stage = dict(container_id=identity, token=token, image_id="image", source_root_sha256="root")
    monitor = path / "monitor"
    monitor.mkdir(parents=True)
    (path / "client").mkdir()
    runtime = dict(
        schema_version=1,
        image_reference=shutdown.worker.IMAGE,
        docker_cli="docker",
        endpoint="local",
        engine_id="engine",
    )
    before = dict(case["observed_before"], inputs=case["inputs"])
    after = dict(case["observed_after"], inputs=case["inputs"])
    for name, value in {
        "stage.json": dict(stage, stage="started"),
        "recovery.json": dict(stage, stage="closed"),
        "runtime.json": runtime,
        "job.json": case["job"],
        "ready.json": before,
        "client/001-observe.stdout.native": before,
    }.items():
        (path / name).write_bytes(json.dumps(value).encode())
    (path / "client/001-observe.stderr.native").touch()
    (path / "stdout").write_bytes(b"!" * case["job"]["output_bytes"])
    (path / "stderr").touch()
    records: list[dict[str, object]] = []

    def record(label, command, output=b"", error=b""):
        stem = f"{len(records) + 1:03d}-{label}"
        (monitor / f"{stem}.stdout.native").write_bytes(output)
        (monitor / f"{stem}.stderr.native").write_bytes(error)
        process = dict(
            case["job"], output_bytes=len(output) + len(error), exit_code=int(bool(error)), termination_reason=None
        )
        records.append(dict(argv=["docker", "--host", "local", "--config", "config", *command], process=process))

    docker = shutdown.DockerClient
    labels = {docker.owner_label: token, docker.root_label: "root"}
    container = dict(
        Id=identity,
        Image="image",
        Config=dict(Labels=labels),
        State=dict(Running=True),
        HostConfig=dict(AutoRemove=True),
    )
    inspect = ["container", "inspect", identity]
    record("engine", ["info", "--format", "{{json .}} "], b'{"ID":"engine"}')
    record("image", ["image", "inspect", shutdown.worker.IMAGE], b'[{"Id":"image"}]')
    record("inspect-container", inspect, json.dumps([container]).encode())
    record(
        "observe",
        ["container", "exec", "--user=65534:65534", identity, "python", "-I", "-B", "-c", shutdown.OBSERVE],
        json.dumps(after).encode(),
    )
    start = dict(pid=42, uid=0, lease_seconds=360, heartbeat_grace_seconds=shutdown.HEARTBEAT_GRACE_SECONDS)
    record(
        "watchdog",
        ["container", "logs", "--follow", identity],
        (json.dumps(start) + "\n" + json.dumps(case["expiry"])).encode(),
    )

    def listing(label, selector):
        record(label, ["container", "ls", "--all", "--no-trunc", "--filter", selector, "--format", "{{.ID}}"])

    owned = f"label={docker.owner_label}={token}"
    listing("owned-identities", owned)
    record("inspect-container", inspect, error=b"No such container: " + identity.encode())
    listing("confirm-absence", "id=" + identity)
    listing("owned-identities", owned)
    listing("owned-identities", owned)
    (monitor / "processes.json").write_bytes(json.dumps(records).encode())


@pytest.fixture
def recording(tmp_path):
    for mode in shutdown.MODES:
        build_capture(tmp_path / mode, mode)
    return tmp_path


def test_offline_shutdown_replay(recording):
    result = shutdown.reconcile(recording)
    assert result["model_inferences"] == 0
    assert result["complete_trial_boundary_qualified"] is False
    (recording / "result.json").write_bytes(json.dumps(result).encode())
    assert shutdown.main(["--check", str(recording), "--json"]) == 0
    result["cases"]["exit"]["submission_admitted"] = True
    (recording / "result.json").write_bytes(json.dumps(result).encode())
    assert shutdown.main(["--check", str(recording), "--json"]) == 1


@pytest.mark.parametrize("version", [True, 1.0, 2, None])
def test_replay_requires_supported_runtime(recording, version):
    for mode in shutdown.MODES:
        runtime = recording / mode / "runtime.json"
        spec = json.loads(runtime.read_bytes())
        runtime.write_bytes(json.dumps(dict(spec, schema_version=version)).encode())
    with pytest.raises(ValueError, match="pinned worker runtime"):
        shutdown.reconcile(recording)


def test_both_modes_must_use_one_runtime(recording):
    runtime = recording / "exit/runtime.json"
    spec = json.loads(runtime.read_bytes())
    runtime.write_bytes(json.dumps(dict(spec, docker_cli_sha256="a" * 64)).encode())
    with pytest.raises(ValueError, match="Different worker runtimes"):
        shutdown.reconcile(recording)


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_monitor_rejects_unreported_output(recording, stream):
    (recording / f"exit/monitor/011-owned-identities.{stream}.native").write_bytes(b"remaining")
    with pytest.raises(ValueError, match="monitor streams"):
        shutdown.reconcile(recording)


@pytest.mark.parametrize("stem", ["003-engine", "001-image", "000-engine", "x01-engine"])
def test_monitor_sequence_is_complete_and_unique(tmp_path, stem):
    for name in ("001-engine", stem):
        for stream in ("stdout", "stderr"):
            (tmp_path / f"{name}.{stream}.native").touch()
    with pytest.raises(ValueError, match="monitor streams"):
        shutdown.monitor_streams(tmp_path, 2)
