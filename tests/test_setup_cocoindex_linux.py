"""Exercise managed-profile recovery and native Linux setup ownership."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import _linux_provider_process as process
import cocoindex_linux_search as search
import pytest
import setup_cocoindex_linux as provider
import setup_crawl4ai_linux as crawler

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux provider setup and process ownership")


@pytest.mark.parametrize("inputs", [provider.IDENTITY_FILES, crawler.INPUTS], ids=["cocoindex", "crawl4ai"])
def test_profile_identity_binds_path_guard_independently_of_catalog_journal(tmp_path, inputs):
    for name in inputs:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("pinned input\n", encoding="utf-8")
    publication = tmp_path / "tools/_catalog_publication.py"
    paths = tmp_path / "tools/_bootstrap_paths.py"
    publication.write_text("prior journal implementation\n", encoding="utf-8")
    initial = provider.owned.input_identity(tmp_path, inputs)

    publication.write_text("updated journal implementation\n", encoding="utf-8")
    assert provider.owned.input_identity(tmp_path, inputs) == initial

    assert paths.is_file()
    paths.write_text("updated shared path guard\n", encoding="utf-8")
    assert provider.owned.input_identity(tmp_path, inputs) != initial


def test_native_daemon_keeps_primary_startup_error(tmp_path, monkeypatch):
    monkeypatch.setattr(search, "DAEMON", "raise SystemExit(23)")
    with (
        pytest.raises(ValueError, match="did not open its listener") as failure,
        search.foreground_daemon(tmp_path, tmp_path, {}),
    ):
        pytest.fail("The daemon exited before opening a listener")
    assert failure.value.__notes__ == ["The private CocoIndex daemon failed to shut down cleanly (exit 23)"]


def test_search_summary_keeps_verified_locations_and_default_report(tmp_path, monkeypatch, capsys):
    report = {
        "ok": True,
        "source_root": str(tmp_path),
        "diagnostics": str(tmp_path / "operation"),
        "manifest_sha256": "a" * 64,
        "response": {
            "results": [{"file_path": "guide.md", "start_line": 2, "end_line": 4, "content": "Verified source excerpt"}]
        },
    }
    monkeypatch.setattr(search, "execute", lambda _: report)
    arguments = ["search", "--corpus", str(tmp_path / "corpus"), "--query", "guide"]

    assert search.main([*arguments, "--summary"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result == {
        "ok": True,
        "source_root": str(tmp_path),
        "manifest_sha256": "a" * 64,
        "native_receipt": str(tmp_path / "operation/search.native.json"),
        "hits": [{"path": "guide.md", "start_line": 2, "end_line": 4}],
    }

    assert search.main(arguments) == 0
    assert json.loads(capsys.readouterr().out) == report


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


def test_native_phase_reaps_worker_after_short_log_write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    marker = tmp_path / "worker.pid"
    body = """
import os, sys, time
from pathlib import Path
Path(sys.argv[1]).write_text(str(os.getpid()), encoding='ascii')
print('native output', flush=True)
time.sleep(30)
"""
    output = tmp_path / "phase.log"
    with output.open("xb") as stream:
        write = stream.write
        monkeypatch.setattr(stream, "write", lambda block: write(block[:-1]))
        with pytest.raises(OSError, match="complete native phase log block"):
            process.run([sys.executable, "-I", "-c", body, str(marker)], tmp_path, {}, stream, timeout=5)
    pid = marker.read_text(encoding="ascii")
    assert pid.isdecimal() and not (Path("/proc") / pid).exists()
    assert output.read_bytes() == b"native output"


@pytest.mark.parametrize("leader_exit", ["command_exit", "leader_killed"])
def test_native_phase_reaps_workers_with_open_output(tmp_path: Path, leader_exit: str) -> None:
    marker = tmp_path / "started.json"
    body = """
import json, os, signal, subprocess, sys, time
from pathlib import Path
child = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(30)'])
Path(sys.argv[1]).write_text(json.dumps([os.getpid(), child.pid]))
print('worker holds the output pipe', flush=True)
if sys.argv[2] == 'leader_killed':
    os.kill(os.getppid(), signal.SIGKILL)
    time.sleep(30)
raise SystemExit(7)
"""
    output = tmp_path / "phase.log"
    with output.open("xb") as stream:
        result = process.run(
            [sys.executable, "-I", "-c", body, str(marker), leader_exit], tmp_path, {}, stream, timeout=5
        )
    pids = json.loads(marker.read_bytes())
    assert len(pids) == 2 and not any((Path("/proc") / str(pid)).exists() for pid in pids)
    assert output.read_bytes() == b"worker holds the output pipe\n"
    if leader_exit == "command_exit":
        assert result["exit_code"] == 7 and result["termination_reason"] is None
    else:
        assert result["exit_code"] is None and result["termination_reason"] == "missing_status"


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


@pytest.mark.parametrize("unix_socket", [False, True])
def test_native_phase_stops_after_controller_death(tmp_path: Path, unix_socket: bool) -> None:
    child = """
import json, os, socket, subprocess, sys, time
from pathlib import Path
grandchild = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(30)'])
runtime = os.environ.get('AI_SKILLS_LINUX_SOCKET_RUNTIME')
if runtime:
    listener = socket.socket(socket.AF_UNIX)
    listener.bind(str(Path(runtime) / 'daemon.sock'))
print('phase started', flush=True)
Path('started.tmp').write_text(json.dumps({'pids': [os.getpgrp(), os.getpid(), grandchild.pid], 'runtime': runtime}))
Path('started.tmp').replace('started.json')
time.sleep(30)
"""
    controller = """
import sys
from fcntl import flock, LOCK_EX
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import _linux_provider_process
with Path('phase.lock').open('xb') as lock, Path('phase.log').open('xb') as log:
    flock(lock, LOCK_EX)
    _linux_provider_process.run([sys.executable, '-I', '-c', sys.argv[2]], Path.cwd(), {}, log,
                                timeout=20, guard_fd=lock.fileno(), unix_socket=sys.argv[3] == '1')
"""
    observer = """
import ctypes, json, os, subprocess, sys, time
from fcntl import flock, LOCK_EX, LOCK_NB
from pathlib import Path

# Adopt the supervisor when its controller is killed, so the test leaves no orphan.
assert ctypes.CDLL(None).prctl(36, 1, 0, 0, 0) == 0
parent = subprocess.Popen([sys.executable, '-I', '-c', *sys.argv[1:]], stdin=subprocess.DEVNULL)
marker, log = Path('started.json'), Path('phase.log')
try:
    deadline = time.monotonic() + 8
    while (not marker.is_file() or log.read_bytes() != b'phase started\\n') and time.monotonic() < deadline:
        assert parent.poll() is None
        time.sleep(0.02)
    report = json.loads(marker.read_bytes())
    pids = report['pids']
    runtime = Path(report['runtime']) if report['runtime'] else None
    assert (runtime is not None) == (sys.argv[4] == '1')
    if runtime is not None:
        assert (runtime / 'daemon.sock').is_socket()
    assert len(pids) == 3 and all((Path('/proc') / str(pid)).exists() for pid in pids)
    with Path('phase.lock').open('rb') as lock:
        try:
            flock(lock, LOCK_EX | LOCK_NB)
        except BlockingIOError:
            pass
        else:
            raise AssertionError('the running phase released its guard')
finally:
    if parent.poll() is None:
        parent.kill()
    parent.wait(timeout=5)
    adopted = []
    deadline = time.monotonic() + 6
    while time.monotonic() < deadline:
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            break
        if pid:
            adopted.append(pid)
        else:
            time.sleep(0.02)
    else:
        raise TimeoutError('the observer still owns test processes')
assert len(adopted) == 1 and set(adopted).isdisjoint(pids), (adopted, pids)
assert runtime is None or not runtime.exists()
assert log.read_bytes() == b'phase started\\n'
with Path('phase.lock').open('rb') as lock:
    flock(lock, LOCK_EX | LOCK_NB)
"""
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            observer,
            controller,
            str(Path(process.__file__).parent),
            child,
            "1" if unix_socket else "0",
        ],
        cwd=tmp_path,
        check=True,
        timeout=25,
    )


def test_socket_cleanup_checks_the_actual_temporary_directory(tmp_path):
    with process._unix_socket_runtime() as runtime:
        report = {"daemon_exit_code": 0, "socket_runtime": str(runtime)}
        with pytest.raises(ValueError, match="survived"):
            search.verify_socket_cleanup(report)
    search.verify_socket_cleanup(report)
    # A dangling link at the retired path is still a remaining object.
    leftover = tmp_path / "ai-skills-coco-leftover"
    leftover.symlink_to(tmp_path / "absent")
    with pytest.raises(ValueError, match="survived"):
        search.verify_socket_cleanup({**report, "socket_runtime": str(leftover)})


@pytest.mark.parametrize("exit_code", [1, False, None])
def test_socket_cleanup_requires_exact_daemon_exit(tmp_path, exit_code):
    report = {"daemon_exit_code": exit_code, "socket_runtime": str(tmp_path / "ai-skills-coco-gone")}
    with pytest.raises(ValueError, match="daemon exit"):
        search.verify_socket_cleanup(report)


@pytest.mark.parametrize("value", [None, "runtime", "/tmp/runtime", "ai-skills-coco-relative"])
def test_socket_cleanup_refuses_missing_or_unrelated_paths(value):
    with pytest.raises(ValueError, match="socket directory"):
        search.verify_socket_cleanup({"daemon_exit_code": 0, "socket_runtime": value})
