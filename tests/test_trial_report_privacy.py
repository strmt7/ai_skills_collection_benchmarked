"""Verify console privacy for benchmark report commands."""

from __future__ import annotations

import json
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path

import analyze_paired_task_outcomes as paired
import pytest
import summarize_agent_trials as single
import summarize_multi_task_trials as multi

COMMANDS = [
    (single, ["--protocol", "private", "--trials", "private", "--output-dir", "private"]),
    (multi, ["--plan", "private"]),
    (paired, ["--plan", "private", "--analysis-plan", "private"]),
]


@pytest.mark.parametrize(("command", "args"), COMMANDS)
def test_missing_paths_are_private(command, args, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert command.main(args) == 1
    output = capsys.readouterr()
    assert not output.err
    assert "private" not in output.out
    report = json.loads(output.out)
    assert report.get("ok", report.get("valid")) is False


@pytest.mark.parametrize(("command", "args"), COMMANDS)
def test_parser_never_echoes_arguments(command, args, capsys):
    with pytest.raises(SystemExit) as exc:
        command.main([*args, "--private-label"])
    assert exc.value.code == 2
    output = capsys.readouterr()
    assert not output.out
    assert "private" not in output.err


@pytest.mark.parametrize(("command", "args"), COMMANDS)
@pytest.mark.parametrize(
    "error",
    [
        ValueError("private"),
        KeyError("private"),
        RecursionError("private"),
        zipfile.BadZipFile("private"),
        zlib.error("private"),
    ],
)
def test_record_diagnostics_are_private(command, args, error, monkeypatch, capsys):
    def fail(*_args, **_kwargs):
        raise error

    if command is single:
        monkeypatch.setattr(single, "summarize", fail)
    elif command is multi:
        monkeypatch.setattr(multi, "run_plan", fail)
    else:
        monkeypatch.setattr(Path, "read_bytes", fail)
    assert command.main(args) == 1
    output = capsys.readouterr()
    assert not output.err
    assert "private" not in output.out
    assert json.loads(output.out)


def test_verification_still_checks_historical_results(capsys):
    plan = (
        Path(__file__).resolve().parents[1]
        / "benchmarks/agent-effectiveness/development/multi-task-historical-example.json"
    )
    assert multi.main(["--plan", str(plan), "--verify-only"]) == 0
    assert json.loads(capsys.readouterr().out) == {"ok": True, "plan_sha256": single.sha256(plan)}
    assert multi.main(["--plan", str(plan), "--verify-only", "--expect-plan-sha256", "0" * 64]) == 1
    assert json.loads(capsys.readouterr().out)["ok"] is False


@pytest.mark.parametrize(("command", "args"), COMMANDS)
def test_malformed_record_in_separate_process(command, args, tmp_path):
    (tmp_path / "private").write_bytes(b'{"private-field":1,"private-field":2}')
    result = subprocess.run(
        [sys.executable, "-B", command.__file__, *args],
        cwd=tmp_path,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 1
    assert not result.stderr
    assert b"private" not in result.stdout
    report = json.loads(result.stdout)
    assert report.get("ok", report.get("valid")) is False
