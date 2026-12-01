"""Exercise managed-profile recovery and native Linux setup ownership."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path

import _linux_provider_process as process
import pytest
import setup_cocoindex_linux as provider

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux provider setup and process ownership")


def test_failed_recovery_preserves_active_profile(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "checkout"
    pins = root / provider.INPUTS
    pins.mkdir(parents=True)
    (pins / "source.json").write_text("{}", encoding="utf-8")
    (pins / "linux.json").write_text('{"python_version":"3.13.18"}', encoding="utf-8")
    uv_pin = root / provider.UV_PIN
    uv_pin.parent.mkdir(parents=True)
    uv_pin.write_text('{"uv":{"version":"0.13.9"}}', encoding="utf-8")
    version = tmp_path / "version.log"
    version.write_text("uv 0.13.9 fixture\n", encoding="utf-8")
    monkeypatch.setattr(provider, "ROOT", root)
    monkeypatch.setattr(provider, "IDENTITY_FILES", [provider.UV_PIN])
    setup = provider.Setup(Path(sys.executable), offline=True)
    monkeypatch.setattr(setup, "phase", lambda *_args, **_kwargs: version)
    fail = False

    def install(home: Path) -> None:
        home.mkdir()
        if fail:
            raise ValueError("installation failed")
        (home / "model").write_bytes(b"valid")

    def verify(home: Path, _transaction: Path) -> dict[str, bool]:
        if (home / "model").read_bytes() != b"valid":
            raise ValueError("model changed")
        return {"ok": True}

    monkeypatch.setattr(setup, "install", install)
    monkeypatch.setattr(setup, "verify", verify)
    with pytest.raises(ValueError, match="No active Linux provider profile"):
        setup.prepare(install=False)
    first = setup.prepare(install=True)
    assert first["newly_installed"] is True
    assert setup.prepare(install=True)["newly_installed"] is False
    original_model = Path(first["home"]) / "model"
    original_model.write_bytes(b"changed")
    pointer = setup.base / "active.json"
    original_pointer = pointer.read_bytes()

    with pytest.raises(ValueError, match="model changed"):
        setup.prepare(install=False)
    fail = True
    with pytest.raises(ValueError, match="installation failed"):
        setup.prepare(install=True)
    assert pointer.read_bytes() == original_pointer
    assert original_model.read_bytes() == b"changed"

    fail = False
    recovered = setup.prepare(install=True)
    assert recovered["newly_installed"] is True
    assert recovered["recovered_previous_profile"] is True
    assert Path(recovered["home"]) != original_model.parent
    assert (Path(recovered["diagnostics"]) / "rejected-pointer.json.txt").read_bytes() == original_pointer
    assert original_model.read_bytes() == b"changed"


def test_active_profile_rejects_checkout_escape(tmp_path: Path) -> None:
    for name in ("../profile-0123456789ab", "/profile-0123456789ab", "profile-0123456789AB"):
        with pytest.raises(ValueError, match="differs from this setup"):
            provider.active_profile(
                tmp_path, "identifier", {"schema_version": 1, "identity": "identifier", "profile": name}
            )


@pytest.mark.parametrize(
    ("body", "timeout", "status", "reason"),
    [
        ("print('native exit'); raise SystemExit(7)", 5, 7, None),
        ("import time; print('started', flush=True); time.sleep(20)", 1, None, "timeout"),
        ("import os; os.write(1, b'x' * (5 * 1024**2))", 5, None, "output_limit"),
    ],
)
def test_native_phase_bounds(tmp_path: Path, body: str, timeout: int, status: int | None, reason: str | None) -> None:
    output = tmp_path / "phase.log"
    with output.open("xb") as stream:
        result = process.run([sys.executable, "-I", "-c", body], tmp_path, {}, stream, timeout=timeout)
    assert result["exit_code"] == status
    assert result["termination_reason"] == reason
    if reason == "output_limit":
        assert output.stat().st_size == process.OUTPUT_LIMIT
    else:
        assert output.read_bytes() in {b"started\n", b"native exit\n"}


def test_native_phase_applies_operation_memory_budget(tmp_path: Path) -> None:
    log = tmp_path / "phase.log"
    limit = 192 * 1024**2
    with log.open("xb") as stream:
        result = process.run(
            [sys.executable, "-I", "-c", "import resource; print(*resource.getrlimit(resource.RLIMIT_AS))"],
            tmp_path,
            {},
            stream,
            timeout=5,
            memory_limit=limit,
        )
    assert result["exit_code"] == 0
    assert result["per_process_memory_limit_bytes"] == limit
    assert log.read_text(encoding="utf-8").split() == [str(limit), str(limit)]


def test_native_phase_stops_after_controller_death(tmp_path: Path) -> None:
    started = tmp_path / "started.json"
    child = """
import json, os, subprocess, sys, time
from pathlib import Path
grandchild = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(30)'])
print('phase started', flush=True)
Path(sys.argv[1]).write_text(json.dumps([os.getpgrp(), os.getpid(), grandchild.pid]))
time.sleep(30)
"""
    controller = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import _linux_provider_process
with Path('phase.log').open('xb') as log:
    _linux_provider_process.run([sys.executable, '-I', '-c', sys.argv[2], sys.argv[3]], Path.cwd(), {}, log, timeout=20)
"""
    parent = subprocess.Popen(
        [sys.executable, "-I", "-c", controller, str(Path(process.__file__).parent), child, str(started)],
        cwd=tmp_path,
        stdin=subprocess.DEVNULL,
    )
    pids: list[int] = []

    def running(pid: int) -> bool:
        try:
            return (Path("/proc") / str(pid) / "stat").read_text(encoding="utf-8").rsplit(")", 1)[1].split()[0] != "Z"
        except FileNotFoundError:
            return False

    try:
        deadline = time.monotonic() + 8
        log = tmp_path / "phase.log"
        while time.monotonic() < deadline and parent.poll() is None:
            with suppress(FileNotFoundError, json.JSONDecodeError):
                pids = json.loads(started.read_bytes())
                if log.read_bytes() == b"phase started\n":
                    break
            time.sleep(0.02)
        assert len(pids) == 3 and all(map(running, pids)) and log.read_bytes() == b"phase started\n"
        parent.kill()
        parent.wait(timeout=5)
        deadline = time.monotonic() + 5
        while any(map(running, pids)) and time.monotonic() < deadline:
            time.sleep(0.02)
        assert not any(map(running, pids))
        assert log.read_bytes() == b"phase started\n"
    finally:
        if parent.poll() is None:
            parent.kill()
            parent.wait(timeout=5)
        if pids and running(pids[0]) and sys.platform == "linux":
            from os import getpgid

            # Only the group created by this fixture can satisfy this check.
            with suppress(ProcessLookupError):
                if getpgid(pids[1]) == pids[0] and getpgid(pids[2]) == pids[0]:
                    process.kill_group(pids[0])
