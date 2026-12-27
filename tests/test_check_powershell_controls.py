from __future__ import annotations

import json
from pathlib import Path
from typing import Any, BinaryIO

import check_powershell_controls as checks
import pytest


def test_fixtures_match_both_recorded_hosts(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    cases, expected = checks.fixtures()
    record = checks.SOURCE.parents[2] / "artifacts/research/2026-11-03/verification-powershell-status-v1/result.json"
    previous = json.loads(record.read_bytes())
    assert checks.HOSTS.keys() == previous["engines"].keys()
    assert previous["reproducer_sha256"] == checks.DIGEST
    assert cases.keys() == expected.keys() and len(cases) == 6
    for host in previous["engines"].values():
        assert {k: (v["returncode"], v["stdout"]) for k, v in host["cases"].items()} == expected
    changed = tmp_path / "changed.py"
    changed.write_bytes(checks.SOURCE.read_bytes() + b"\n")
    monkeypatch.setattr(checks, "SOURCE", changed)
    with pytest.raises(ValueError, match="Unexpected"):
        checks.fixtures()


@pytest.mark.parametrize("failure", ["none", "startup", "timeout", "wrong", "stderr", "leak", "output_limit", "absent"])
def test_deadlines_and_failed_controls_are_enforced(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], failure: str
) -> None:
    cases, expected = checks.fixtures()
    seen: list[tuple[str, str]] = []

    def owned(
        command: list[str], *, stdout: BinaryIO, stderr: BinaryIO, cwd: Path, timeout: int, **kwargs: Any
    ) -> dict[str, Any]:
        host = command[0]
        if command[-2] == "-Command":
            assert timeout == 90
            stage = "startup"
            code, text = 0, "5.1.1.2" if host == "powershell.exe" else "7.6.1"
        else:
            assert timeout == 20
            path = Path(command[-1])
            stage = path.stem
            assert path.parent == cwd and path.read_bytes() == cases[stage].encode()
            code, text = expected[stage]
        seen.append((host, stage))
        reason = None
        active = 0
        if host == "powershell.exe":
            if stage == "startup" and failure == "startup":
                reason = "timeout"
            if stage == "native_pipeline":
                if failure in ("timeout", "output_limit"):
                    reason = failure
                if failure == "leak":
                    active = 1
                if failure == "wrong":
                    code = 7
                    text = "private data"
                if failure == "stderr":
                    stderr.write(b"private data")
        stdout.write(text.encode())
        return {
            "exit_code": code,
            "termination_reason": reason,
            "job_active_processes_after_cleanup": active,
            "kill_on_close": True,
            "assigned_before_resume": True,
        }

    monkeypatch.setattr(checks, "run_owned", owned)
    monkeypatch.setattr(checks.shutil, "which", lambda n: None if failure == "absent" and n == "powershell.exe" else n)
    assert checks.main(["--json"]) == int(failure != "none")
    result = capsys.readouterr().out
    assert "private data" not in result
    report = json.loads(result)
    assert report["ok"] == (failure == "none")
    assert [case for host, case in seen if host == "pwsh.exe"] == ["startup", *cases]
    if failure == "startup":
        assert report["errors"] == ["windows_powershell/startup: timeout after 90s"]
        assert seen[1][0] == "pwsh.exe"
    if failure == "timeout":
        assert report["errors"] == ["windows_powershell/native_pipeline: timeout after 20s"]
    if failure == "none":
        assert len(seen) == 14
