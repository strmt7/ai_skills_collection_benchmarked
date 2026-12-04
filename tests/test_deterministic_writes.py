"""Verify concurrent and failed writes leave a complete generated artifact."""

from __future__ import annotations

import json
import os
import stat
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Lock
from types import ModuleType
from typing import Any

import pytest
import render_multi_task_chart
import render_token_chart
from _lib_b import io_utils


def test_simultaneous_writers_stage_their_own_bytes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "receipt.json"
    payloads = ("first\n", "second\n")
    entered = Barrier(len(payloads))
    captured = Barrier(len(payloads))
    lock = Lock()
    observed: dict[Path, str] = {}
    original_replace = io_utils.os.replace

    def replace(source: Path, destination: Path) -> None:
        with lock:
            first_replace = destination == target and source not in observed
        if first_replace:
            entered.wait(timeout=10)
            with lock:
                observed[source] = source.read_text(encoding="utf-8")
            captured.wait(timeout=10)
        original_replace(source, destination)

    monkeypatch.setattr(io_utils.os, "replace", replace)
    with ThreadPoolExecutor(max_workers=len(payloads)) as executor:
        futures = [executor.submit(io_utils.write_text, target, body) for body in payloads]
        for future in futures:
            future.result(timeout=20)
    assert sorted(observed.values()) == sorted(payloads)
    assert target.read_text(encoding="utf-8") in payloads
    assert list(tmp_path.iterdir()) == [target]


def test_failed_replace_preserves_existing_artifact(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "receipt.json"
    target.write_bytes(b"existing")

    def refused_replace(source: Path, destination: Path) -> None:
        assert source.read_bytes() == b"new\n" and destination == target
        raise OSError("declined replacement")

    monkeypatch.setattr(io_utils.os, "replace", refused_replace)
    with pytest.raises(OSError, match="declined replacement"):
        io_utils.write_text(target, "new\n")
    assert target.read_bytes() == b"existing"
    assert list(tmp_path.iterdir()) == [target]


def test_incomplete_staged_write_preserves_existing_artifact(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "receipt.json"
    target.write_bytes(b"existing")
    open_file = Path.open

    class PartialWrite:
        def __init__(self, handle: Any) -> None:
            self.handle = handle

        def __enter__(self) -> PartialWrite:
            self.handle.__enter__()
            return self

        def __exit__(self, *error: object) -> None:
            self.handle.__exit__(*error)

        def __getattr__(self, name: str) -> Any:
            return getattr(self.handle, name)

        def write(self, data: bytes) -> int:
            return self.handle.write(data[:2])

    def open_short(path: Path, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        handle = open_file(path, mode, *args, **kwargs)
        if path.parent == tmp_path and path.name.startswith(".write-") and mode == "xb":
            return PartialWrite(handle)
        return handle

    monkeypatch.setattr(Path, "open", open_short)
    with pytest.raises(OSError, match="Incomplete staged write"):
        io_utils.write_json(target, {"complete": True})
    assert target.read_bytes() == b"existing" and list(tmp_path.iterdir()) == [target]


@pytest.mark.skipif(os.name == "nt", reason="POSIX permissions")
@pytest.mark.parametrize("mode", [0o600, 0o640])
@pytest.mark.parametrize("kind", ["text", "json"])
def test_generated_output_preserves_regular_file_permissions(tmp_path: Path, mode: int, kind: str) -> None:
    target = tmp_path / "receipt"
    target.write_bytes(b"existing")
    target.chmod(mode)
    if kind == "text":
        io_utils.write_text(target, "updated\r\n")
        assert target.read_bytes() == b"updated\n"
    else:
        io_utils.write_json(target, {"updated": True})
        assert json.loads(target.read_bytes()) == {"updated": True}
    assert stat.S_IMODE(target.stat().st_mode) == mode


@pytest.mark.skipif(os.name == "nt", reason="POSIX link control")
def test_json_replaces_the_destination_link_without_touching_its_target(tmp_path: Path) -> None:
    target = tmp_path / "target.json"
    target.write_bytes(b"existing target")
    link = tmp_path / "report.json"
    link.symlink_to(target.name)
    io_utils.write_json(link, {"complete": True})
    assert not link.is_symlink() and json.loads(link.read_bytes()) == {"complete": True}
    assert target.read_bytes() == b"existing target"


def test_transient_windows_sharing_failure_retains_the_staged_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "receipt.json"
    original_replace = io_utils.os.replace
    attempts: list[Path] = []

    class SharingFailure(PermissionError):
        winerror = 32

    def temporarily_busy(source: Path, destination: Path) -> None:
        attempts.append(source)
        assert source.read_bytes() == b"complete"
        if len(attempts) == 1:
            raise SharingFailure("target temporarily in use")
        original_replace(source, destination)

    monkeypatch.setattr(io_utils.os, "replace", temporarily_busy)
    io_utils.write_text(target, "complete")
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    assert target.read_bytes() == b"complete" and list(tmp_path.iterdir()) == [target]


@pytest.mark.parametrize("chart", [render_multi_task_chart, render_token_chart])
def test_short_chart_write_preserves_existing_svg(
    chart: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "chart.svg"
    original = b"<svg>existing</svg>\n"
    output.write_bytes(original)
    monkeypatch.setattr(chart, "run_plan", lambda path: {"task_count": 1})
    monkeypatch.setattr(chart, "render_svg", lambda report: b"<svg>replacement</svg>\n")
    open_file = Path.open

    class InterruptedWrite:
        def __init__(self, handle: Any) -> None:
            self.handle = handle

        def __enter__(self) -> InterruptedWrite:
            self.handle.__enter__()
            return self

        def __exit__(self, *error: object) -> None:
            self.handle.__exit__(*error)

        def write(self, data: bytes) -> int:
            self.handle.write(data[:7])
            raise OSError("short chart write")

    def open_with_failure(path: Path, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        handle = open_file(path, mode, *args, **kwargs)
        if path.parent == tmp_path and mode in {"wb", "xb"}:
            return InterruptedWrite(handle)
        return handle

    monkeypatch.setattr(Path, "open", open_with_failure)
    assert chart.main(["--plan", "unused.json", "--output", str(output)]) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False, "error": "short chart write"}
    assert output.read_bytes() == original and list(tmp_path.iterdir()) == [output]


@pytest.mark.skipif(os.name == "nt", reason="POSIX link and file mode control")
def test_staged_chart_bytes_keep_an_existing_output_link_and_mode(tmp_path: Path) -> None:
    target = tmp_path / "destination.svg"
    target.write_bytes(b"old")
    target.chmod(0o640)
    output = tmp_path / "chart.svg"
    output.symlink_to(target.name)

    io_utils.write_bytes(output, b"<svg>binary\r\nbytes</svg>")

    assert output.is_symlink() and output.read_bytes() == b"<svg>binary\r\nbytes</svg>"
    assert stat.S_IMODE(target.stat().st_mode) == 0o640
