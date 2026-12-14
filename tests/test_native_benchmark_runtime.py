from __future__ import annotations

import builtins
import hashlib
import io
import json
import struct
import tarfile
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import _native_benchmark_runtime as runtime
import pytest


def _runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, str]:
    # These cases simulate a Windows client; do not borrow the host OS environment.
    monkeypatch.setenv("SYSTEMROOT", str(tmp_path / "simulated-system-root"))
    cli = tmp_path / "docker.exe"
    cli.write_bytes(b"admitted native executable")
    image_id = "sha256:" + "1" * 64
    image = {
        "schemaVersion": 2,
        "config": {"digest": image_id},
        "layers": [{"size": 123}],
    }
    manifest = tmp_path / "manifest.json"
    raw = json.dumps(image).encode()
    manifest.write_bytes(raw)
    spec = {
        "schema_version": 1,
        "docker_cli": str(cli),
        "docker_cli_sha256": hashlib.sha256(cli.read_bytes()).hexdigest(),
        "endpoint": "npipe:////./pipe/qualified-engine",
        "engine_id": "expected-engine",
        "image_reference": "docker.io/publisher/image@sha256:" + hashlib.sha256(raw).hexdigest(),
        "image_manifest": str(manifest),
    }
    path = tmp_path / "runtime.json"
    path.write_text(json.dumps(spec))
    return path, image_id


@pytest.mark.parametrize("operation", ["fsync", "replace"])
def test_failed_receipt_write_can_retry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, operation: str) -> None:
    receipt = tmp_path / "receipt.json"
    runtime.write_json(receipt, {"state": "previous"})
    previous = receipt.read_bytes()

    def fail(*args: object) -> None:
        raise OSError("controlled receipt write failure")

    with monkeypatch.context() as patch:
        patch.setattr(runtime.os, operation, fail)
        with pytest.raises(OSError, match="controlled receipt write failure"):
            runtime.write_json(receipt, {"state": "unfinished"})
    assert receipt.read_bytes() == previous
    assert not (tmp_path / "receipt.json.writing").exists()
    runtime.write_json(receipt, {"state": "retried"})
    assert receipt.read_bytes() == b'{\n  "state": "retried"\n}\n'


def test_receipt_writer_preserves_an_existing_staging_file(tmp_path: Path) -> None:
    receipt = tmp_path / "receipt.json"
    staged = receipt.with_name(receipt.name + ".writing")
    staged.write_bytes(b"existing exclusive writer")
    with pytest.raises(FileExistsError):
        runtime.write_json(receipt, {"state": "new"})
    assert staged.read_bytes() == b"existing exclusive writer"
    assert not receipt.exists()


def test_native_packet_rejects_oversize_payload_before_serializing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lease = cast(
        runtime.ContainerLease, SimpleNamespace(client=object(), identity="owned-fixture", owned=lambda identity: {})
    )
    monkeypatch.setattr(runtime, "NATIVE_PACKET_MAX_BYTES", 2048)

    def unexpected_archive(*args: object, **kwargs: object) -> None:
        pytest.fail("over-budget input must exit before building an archive")

    monkeypatch.setattr(tarfile, "open", unexpected_archive)
    output = tmp_path / "packet"
    with pytest.raises(ValueError, match="qualified transfer budget"):
        runtime.stage_inputs(lease, output, {"oversize.bin": b"x" * 2049})
    assert not output.exists()


def test_native_packet_still_enforces_the_actual_padded_archive_size(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lease = cast(
        runtime.ContainerLease, SimpleNamespace(client=object(), identity="owned-fixture", owned=lambda identity: {})
    )
    monkeypatch.setattr(runtime, "NATIVE_PACKET_MAX_BYTES", 2048)
    output = tmp_path / "packet"
    with pytest.raises(ValueError, match="qualified transfer budget"):
        runtime.stage_inputs(lease, output, {"tiny.bin": b"x"})
    assert not output.exists()


@pytest.mark.parametrize("retain_packet", [False, True])
def test_native_packet_streams_frozen_files_with_pax_names(tmp_path: Path, retain_packet: bool) -> None:
    data = b"frozen local file"
    source = tmp_path / "source"
    source.write_bytes(data)
    name = "long/" + "p" * 150
    expected = {"inline": b"inline input", name: data}
    sent = []

    def receive(argv: list[str], *, stdin: Any, stdout: Any, **kwargs: Any) -> dict[str, Any]:
        assert argv[-1] == str(256 * 1024**2)
        length = struct.unpack(">I", stdin.read(4))[0]
        header = json.loads(stdin.read(length))
        body = stdin.read()
        assert header == {"bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
        with tarfile.open(fileobj=io.BytesIO(body), mode="r:") as archive:
            assert archive.getnames() == sorted(expected)
            for entry in archive:
                extracted = archive.extractfile(entry)
                assert extracted is not None
                assert entry.mode == 0o444 and extracted.read() == expected[entry.name]
        stdout.write(json.dumps({**header, "uid": 0}).encode())
        sent.append(header["sha256"])
        return {"exit_code": 0, "termination_reason": None, "job_active_processes_after_cleanup": 0}

    client = SimpleNamespace(
        docker="docker.exe",
        endpoint="owned",
        config=tmp_path,
        root=tmp_path,
        environment={},
        run_owned=receive,
    )
    lease = cast(
        runtime.ContainerLease,
        SimpleNamespace(
            client=client,
            identity="owned-fixture",
            owned=lambda identity: {},
            resources=runtime.LeaseResources(memory_bytes=512 * 1024**2, tmpfs_bytes=256 * 1024**2),
        ),
    )
    output = tmp_path / "packet"
    digest = runtime.stage_inputs(
        lease,
        output,
        {
            "inline": expected["inline"],
            name: runtime.NativeInputFile(source, len(data), hashlib.sha256(data).hexdigest()),
        },
        retain_packet=retain_packet,
        maximum_bytes=256 * 1024**2,
    )
    assert sent == [digest]
    assert (output / "packet.native").exists() is retain_packet


def test_native_packet_refuses_changed_frozen_file_before_transfer(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.write_bytes(b"changed")

    def unexpected(*args: object, **kwargs: object) -> None:
        pytest.fail("A changed frozen file must never reach the native process")

    client = SimpleNamespace(
        docker="docker.exe",
        endpoint="owned",
        config=tmp_path,
        root=tmp_path,
        environment={},
        run_owned=unexpected,
    )
    lease = cast(
        runtime.ContainerLease, SimpleNamespace(client=client, identity="owned-fixture", owned=lambda identity: {})
    )
    output = tmp_path / "packet"
    with pytest.raises(ValueError, match="differs from its frozen identity"):
        runtime.stage_inputs(
            lease, output, {"file": runtime.NativeInputFile(source, 7, hashlib.sha256(b"initial").hexdigest())}
        )
    assert (output / "packet.native").stat().st_size == 0
    assert not (output / "process.json").exists()


def test_runtime_rejects_cli_change_before_engine_use(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    spec, _ = _runtime(tmp_path, monkeypatch)
    (tmp_path / "docker.exe").write_bytes(b"changed")
    (tmp_path / ".venv").mkdir()
    calls = []
    monkeypatch.setattr(runtime.DockerClient, "run", lambda *args, **kwargs: calls.append(args))
    with pytest.raises(ValueError, match="Docker executable"):
        runtime.DockerClient(tmp_path, tmp_path / ".venv/output", spec)
    assert calls == []


@pytest.mark.parametrize("changed", ["engine", "image", "manifest"])
def test_runtime_binds_engine_and_image_before_container_creation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, changed: str
) -> None:
    spec, image_id = _runtime(tmp_path, monkeypatch)
    (tmp_path / ".venv").mkdir()
    calls = []

    def inspect(self: Any, label: str, args: list[str], **kwargs: Any) -> bytes:
        calls.append(args)
        if args[0] == "info":
            return json.dumps(
                {
                    "ID": "different" if changed == "engine" else "expected-engine",
                    "OSType": "linux",
                    "Architecture": "x86_64",
                }
            ).encode()
        assert args[:2] == ["image", "inspect"]
        return json.dumps(
            [
                {
                    "Id": "sha256:" + "2" * 64 if changed == "image" else image_id,
                    "Os": "linux",
                    "Architecture": "amd64",
                }
            ]
        ).encode()

    monkeypatch.setattr(runtime.DockerClient, "run", inspect)
    if changed == "manifest":
        (tmp_path / "manifest.json").write_bytes(b"changed")
    with pytest.raises(ValueError):
        runtime.DockerClient(tmp_path, tmp_path / ".venv/output", spec)
    assert all(args[0] != "container" for args in calls)


def test_repository_workspace_stays_within_declared_tmpfs_boundary() -> None:
    resources = runtime.LeaseResources(repository_workspace=True)
    assert resources.mounts()["/workspace"] == "rw,nosuid,nodev,noexec,size=16777216,mode=0755"
    with pytest.raises(ValueError, match="Repository workspace"):
        runtime.LeaseResources(repository_workspace=1)  # type: ignore[arg-type]


def test_full_project_profile_declares_cpu_storage_and_execution_separately() -> None:
    resources = runtime.LeaseResources(
        memory_bytes=8 * 1024**3,
        tmpfs_bytes=1024**3,
        repository_workspace=True,
        repository_bytes=4 * 1024**3,
        repository_executable=True,
        cpu_count=4,
    )
    assert resources.mounts() == {
        "/tmp": "rw,nosuid,nodev,noexec,size=1073741824,mode=1777",
        "/run/benchmark-lease": "rw,nosuid,nodev,noexec,size=65536,mode=0700",
        "/workspace": "rw,nosuid,nodev,exec,size=4294967296,mode=0755",
    }
    assert runtime.LeaseResources(**asdict(resources)) == resources


def test_browser_process_budget_roundtrips_through_a_lease_profile() -> None:
    browser = runtime.LeaseResources(memory_bytes=4 * 1024**3, cpu_count=2, pids_limit=256)
    assert runtime.LeaseResources(**asdict(browser)) == browser
    assert runtime.LeaseResources().pids_limit == 32


@pytest.mark.parametrize(
    "options",
    [
        {"cpu_count": True},
        {"cpu_count": 1.0},
        {"cpu_count": 0},
        {"cpu_count": 5},
        {"pids_limit": 31},
        {"pids_limit": 257},
        {"memory_bytes": 8 * 1024**3 + 1},
        {"repository_bytes": True},
        {"repository_workspace": True, "repository_bytes": 6 * 1024**3 + 1},
        {"repository_workspace": True, "repository_bytes": 16 * 1024**2 - 1},
        {"repository_workspace": True, "repository_executable": 1},
        {"repository_executable": True},
        {"repository_bytes": 32 * 1024**2},
        {"tmpfs_bytes": 192 * 1024**2, "repository_workspace": True},
        {"tmpfs_bytes": 176 * 1024**2, "task_workspace": True},
    ],
)
def test_resource_profiles_reject_invalid_or_unfunded_combined_mounts(options: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        runtime.LeaseResources(**options)


def test_combined_mount_budget_accounts_for_all_four_task_mounts() -> None:
    resources = runtime.LeaseResources(tmpfs_bytes=168 * 1024**2, task_workspace=True)
    assert len(resources.mounts()) == 6


@pytest.mark.parametrize("seconds", [900, 1200, 1800, 2460, 3600])
def test_lease_preserves_long_publisher_deadlines_and_legacy_journal_defaults(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, seconds: int
) -> None:
    (tmp_path / ".venv").mkdir()
    owners = SimpleNamespace(claim=lambda: runtime.ProcessIdentity(123, 456), alive=lambda owner: False)
    monkeypatch.setattr(runtime, "process_owners", lambda: owners)
    client: Any = SimpleNamespace(root=tmp_path, root_id="a" * 64, image_id="sha256:" + "b" * 64, ids=lambda token: [])
    path = tmp_path / ".venv/lease.json"
    lease = runtime.ContainerLease(client, path, seconds=seconds)
    assert lease.record["lease_seconds"] == seconds
    old = json.loads(path.read_bytes())
    for name in ("cpu_count", "repository_bytes", "repository_executable"):
        del old["resources"][name]
    original = json.dumps(old).encode()
    path.write_bytes(original)
    recovered = runtime.ContainerLease.recover(client, path)
    assert recovered.seconds == seconds and recovered.resources == runtime.LeaseResources()
    assert path.read_bytes() == original


@pytest.mark.parametrize("seconds", [True, False, 1.0, 0, 3601])
def test_invalid_lease_deadline_is_rejected_before_owner_or_engine_use(tmp_path: Path, seconds: Any) -> None:
    client: Any = SimpleNamespace(root=tmp_path)
    with pytest.raises(ValueError, match="duration"):
        runtime.ContainerLease(client, tmp_path / ".venv/lease.json", seconds=seconds)


def test_missing_native_image_pulls_the_frozen_digest(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    spec, image_id = _runtime(tmp_path, monkeypatch)
    declared = json.loads(spec.read_bytes())
    (tmp_path / ".venv").mkdir()
    calls = []
    inspected = 0

    def native(self: Any, label: str, args: list[str], **kwargs: Any) -> bytes:
        nonlocal inspected
        config_path = Path(self.environment["DOCKER_CONFIG"]) / "config.json"
        assert config_path == self.config / "config.json"
        config = json.loads(config_path.read_bytes())
        assert config["credsStore"] == "" and config["credHelpers"] == {}
        # A nonempty map suppresses the CLI's platform-store autodetection.
        assert set(config["auths"]) == {"https://index.docker.io/v1/"}
        assert all(value == {} for value in config["auths"].values())
        calls.append(args)
        if args[0] == "info":
            return json.dumps({"ID": "expected-engine", "OSType": "linux", "Architecture": "x86_64"}).encode()
        if args[:2] == ["image", "pull"]:
            return b""
        assert args[:2] == ["image", "inspect"]
        inspected += 1
        if inspected == 1:
            return b""
        return json.dumps([{"Id": image_id, "Os": "linux", "Architecture": "amd64"}]).encode()

    monkeypatch.setattr(runtime.DockerClient, "run", native)
    client = runtime.DockerClient(tmp_path, tmp_path / ".venv/output", spec)
    assert client.image_id == image_id
    assert ["image", "pull", "--platform=linux/amd64", declared["image_reference"]] in calls
    assert inspected == 2


@pytest.mark.parametrize("present", [False, True])
def test_local_replay_loads_only_a_verified_archive_without_registry_access(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, present: bool
) -> None:
    from test_native_image_archive import archive_fixture

    spec, _ = _runtime(tmp_path, monkeypatch)
    owned = tmp_path / ".venv"
    owned.mkdir()
    packet = owned / "image.tar"
    digest, image_id = archive_fixture(packet)
    declared = json.loads(spec.read_bytes())
    declared.pop("image_manifest")
    declared.update(schema_version=2, image_reference=image_id, image_archive=str(packet), image_archive_sha256=digest)
    spec.write_text(json.dumps(declared))
    if present:
        packet.unlink()  # The exact content ID is sufficient when already installed.
    loaded = False
    calls: list[list[str]] = []

    def native(self: Any, label: str, args: list[str], **kwargs: Any) -> bytes:
        nonlocal loaded
        calls.append(args)
        if args[0] == "info":
            return json.dumps({"ID": "expected-engine", "OSType": "linux", "Architecture": "amd64"}).encode()
        if args[:2] == ["image", "load"]:
            assert args == ["image", "load", "--input", str(packet)]
            loaded = True
            return b""
        assert args == ["image", "inspect", image_id]
        return json.dumps(
            [{"Id": image_id, "Os": "linux", "Architecture": "amd64"}] if loaded or present else []
        ).encode()

    monkeypatch.setattr(runtime.DockerClient, "run", native)
    assert runtime.DockerClient(tmp_path, owned / "output", spec).image_id == image_id
    assert loaded is not present
    assert not any(args[:2] == ["image", "pull"] for args in calls)


@pytest.mark.parametrize("pid,birth", [(True, 1), (1, False), (0, 1), (1, 0)])
def test_owner_identity_rejects_invalid_process_incarnations(pid: Any, birth: Any) -> None:
    with pytest.raises(ValueError):
        runtime.ProcessIdentity(pid, birth)


@pytest.mark.parametrize(
    ("lease_seconds", "clock", "reason"),
    [
        (40, [0.0, 10.0, 16.0], "heartbeat_expired"),
        (12, [0.0, 10.0, 12.0], "maximum_expired"),
    ],
)
def test_watchdog_tolerates_renewal_delay_and_preserves_expiry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], lease_seconds: int, clock: list[float], reason: str
) -> None:
    times = iter(clock)
    simulated = {
        "time": SimpleNamespace(monotonic=lambda: next(times), sleep=lambda _: None),
        "os": SimpleNamespace(getpid=lambda: 1, getuid=lambda: 0),
    }

    def controlled_import(name: str, *args: Any, **kwargs: Any) -> Any:
        if name in simulated:
            return simulated[name]
        return builtins.__import__(name, *args, **kwargs)

    program = runtime._lease_watchdog_program(lease_seconds)
    isolated_program = program.replace(repr(runtime.CONTROL_DIRECTORY), repr(str(tmp_path)), 1)
    exec(isolated_program, {"__builtins__": {**vars(builtins), "__import__": controlled_import}})
    ready, expired = map(json.loads, capsys.readouterr().out.splitlines())
    assert ready["lease_seconds"] == lease_seconds
    assert ready["heartbeat_grace_seconds"] == 16
    assert expired == {"reason": reason, "elapsed_seconds": clock[-1], "heartbeat_age_seconds": clock[-1]}
