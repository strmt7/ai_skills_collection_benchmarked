"""Cross-tool CLI contract tests.

Every user-facing tool under ``tools/`` must:

1. Accept ``--help`` and produce non-empty output that exits 0.
2. Be a self-contained script invocable by Python directly (no missing imports).
3. Keep host paths out of both help streams.
4. Return success for the selected validation commands on the committed state.

These tests run the real tool via ``subprocess`` so shebang/entry-point breakage
surfaces here rather than in a human reviewer's terminal.
"""

from __future__ import annotations

import argparse
import importlib
import inspect
import subprocess
import sys
from pathlib import Path

import pytest

from tests.helpers import ROOT

PYTHON = sys.executable
TOOL_DIR = ROOT / "tools"


ALL_TOOLS = sorted(p.name for p in TOOL_DIR.glob("*.py") if p.is_file() and not p.name.startswith("_"))


@pytest.mark.parametrize("filename", ALL_TOOLS)
def test_public_command_interface(filename: str) -> None:
    """Callers can inspect options independently and supply their own argument list."""
    command = importlib.import_module(filename.removesuffix(".py"))
    parser = command.build_parser()
    assert isinstance(parser, argparse.ArgumentParser)
    assert parser is not command.build_parser()
    signature = inspect.signature(command.main)
    signature.bind()
    signature.bind(argv=[])
    signature.bind([])


# Tools that literally accept --check and must exit 0 on committed data.
# Note: validate_catalog.py and validate_source_lock.py are always-check
# tools (they never mutate anything), so they do not need a --check flag
# and are exercised via TOOLS_NO_ARGS_RUN below.
TOOLS_WITH_CHECK = (
    "validate_intact_test_runs.py",
    "audit_skill_quality.py",
    "run_static_benchmarks.py",
    "evaluate_external_benchmark_methods.py",
    "report_local_markdown_link_failures.py",
    "report_workflow_evaluator_controls.py",
    "update_readme_badges.py",
)

# Tools whose common invocation needs no arguments.
TOOLS_NO_ARGS_RUN = (
    "validate_catalog.py",
    "validate_source_lock.py",
    "check_no_secret_patterns.py",
)


@pytest.mark.parametrize("tool", ALL_TOOLS)
def test_every_tool_prints_help(tool):
    result = subprocess.run(
        [PYTHON, str(TOOL_DIR / tool), "--help"],
        capture_output=True,
        check=False,
        text=True,
        cwd=ROOT,
        timeout=30,
    )
    assert result.returncode == 0, f"--help returned {result.returncode}; stderr={result.stderr[:400]}"
    assert "usage:" in result.stdout.lower(), f"{tool}: help text missing 'usage:'"
    _check_portable_help(tool, result.stdout, result.stderr)


def _check_portable_help(tool: str, *streams: str) -> None:
    for stream in streams:
        text = stream.replace("\\", "/").casefold()
        for prefix in ("/home/", "/users/", ROOT.as_posix().casefold() + "/"):
            assert prefix not in text, f"{tool} help text contains a host-specific path"


@pytest.mark.parametrize("stream", [0, 1], ids=["stdout", "stderr"])
@pytest.mark.parametrize(
    "path", ["/home/example/tool", "/Users/example/tool", r"C:\Users\example\tool", str(ROOT / "tools")]
)
def test_host_path_in_either_help_stream_is_rejected(stream: int, path: str) -> None:
    streams = ["usage: tool", ""]
    streams[stream] += f" default={path}"
    with pytest.raises(AssertionError, match="host-specific path"):
        _check_portable_help("example", *streams)


@pytest.mark.parametrize("tool", TOOLS_WITH_CHECK)
def test_tool_check_mode_exits_zero(tool):
    result = subprocess.run(
        [PYTHON, str(TOOL_DIR / tool), "--check"],
        capture_output=True,
        check=False,
        text=True,
        cwd=ROOT,
        timeout=180,
    )
    assert result.returncode == 0, (
        f"--check returned {result.returncode}\nstdout={result.stdout[:800]}\nstderr={result.stderr[:800]}"
    )


@pytest.mark.parametrize("tool", TOOLS_NO_ARGS_RUN)
def test_tool_runs_without_arguments(tool):
    # The complete worktree includes binary artifacts and may share a runner
    # with coverage workers. Bound that integration run separately.
    timeout = 600 if tool == "check_no_secret_patterns.py" else 180
    result = subprocess.run(
        [PYTHON, str(TOOL_DIR / tool)],
        capture_output=True,
        check=False,
        text=True,
        cwd=ROOT,
        timeout=timeout,
    )
    assert result.returncode == 0, (
        f"{tool} returned {result.returncode}\nstdout={result.stdout[:800]}\nstderr={result.stderr[:800]}"
    )


# ---------------------------------------------------------------------------
# In-process main(argv) tests so coverage tracks branches exercised by CI.
# Subprocess tests above cover the shebang/entry-point contract; the tests
# below cover the internal logic the way production code is actually invoked.
# ---------------------------------------------------------------------------


def _in_process(module_name: str, argv: list[str]) -> int:
    import importlib

    mod = importlib.import_module(module_name)
    return mod.main(argv)


def test_validate_catalog_main_in_process_passes():
    assert _in_process("validate_catalog", []) == 0


def test_validate_catalog_main_json_mode_in_process():
    import io
    import json as _json
    from contextlib import redirect_stdout

    out = io.StringIO()
    with redirect_stdout(out):
        rc = _in_process("validate_catalog", ["--json"])
    assert rc == 0
    payload = _json.loads(out.getvalue())
    assert payload["ok"] is True
    assert payload["catalog_entries"] > 0


def test_run_static_benchmarks_check_in_process():
    import importlib

    mod = importlib.import_module("run_static_benchmarks")
    # Some tools' main() uses raise SystemExit; tolerate either return-int or raise.
    try:
        rc = mod.main(["--check"]) if callable(getattr(mod, "main", None)) else 0
    except SystemExit as exc:
        rc = int(exc.code or 0)
    assert rc == 0


def test_audit_skill_quality_check_in_process():
    assert _in_process("audit_skill_quality", ["--check"]) == 0


def test_evaluate_external_benchmark_methods_check_in_process():
    assert _in_process("evaluate_external_benchmark_methods", ["--check"]) == 0


def test_report_local_markdown_link_failures_check_in_process():
    assert _in_process("report_local_markdown_link_failures", ["--check"]) == 0


def test_check_benchmark_artifact_validate_all_in_process():
    assert (
        _in_process(
            "check_benchmark_artifact",
            ["--validate-all", str(ROOT / "artifacts" / "benchmark-runs")],
        )
        == 0
    )


@pytest.mark.usefixtures("isolated_package_git")
def test_check_no_secret_patterns_default_in_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The CLI test scans the checkout. Exercise both exit paths here without a second full scan."""
    import check_no_secret_patterns as scanner

    monkeypatch.setattr(scanner, "ROOT", tmp_path)
    subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True, timeout=30)
    tracked = tmp_path / "tracked.txt"
    tracked.write_text("clean", encoding="utf-8")
    subprocess.run(["git", "add", tracked.name], cwd=tmp_path, check=True, timeout=30)
    assert scanner.main([]) == 0
    assert not capsys.readouterr().err

    # Change an indexed file without staging it and add an untracked file.
    marker = "-----BEGIN " + "PRIVATE KEY-----"
    untracked = tmp_path / "untracked.txt"
    for path in (tracked, untracked):
        path.write_text(marker, encoding="utf-8")
    assert scanner.main([]) == 1
    output = capsys.readouterr()
    assert marker not in output.out + output.err
    for path in (tracked, untracked):
        assert f"{path.name}:1: private_key" in output.err.splitlines()
    untracked.unlink()
    tracked.write_text("clean", encoding="utf-8")
    assert scanner.main([]) == 0
    assert not capsys.readouterr().err
