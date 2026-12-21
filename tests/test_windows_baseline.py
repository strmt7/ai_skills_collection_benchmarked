"""Keep the Windows discovery job independent of account and model access."""

import os
import shutil
import subprocess
from pathlib import Path, PurePosixPath

import pytest
import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/windows-baseline.yml"


def test_baseline_runs_only_on_main_with_read_only_checkout():
    workflow = yaml.load(WORKFLOW.read_bytes(), Loader=yaml.BaseLoader)
    assert set(workflow["on"]) == {"workflow_dispatch", "push"}
    assert workflow["on"]["push"]["branches"] == ["main"]
    assert workflow["permissions"] == {"contents": "read"}
    (job,) = workflow["jobs"].values()
    assert job["if"] == "github.ref == 'refs/heads/main'"
    assert job["runs-on"].startswith("windows-")
    assert 0 < int(job["timeout-minutes"]) <= 30
    checkout, probe = job["steps"]
    assert checkout["uses"].startswith("actions/checkout@")
    assert checkout["with"]["persist-credentials"] == "false"
    assert probe["shell"] == "pwsh"
    assert probe["run"].strip() == "./tools/qualify_windows_baseline.ps1 -Hosted"
    assert "secrets." not in WORKFLOW.read_text(encoding="utf-8").lower()


def test_push_filters_cover_every_qualified_context_source():
    from qualify_trial_context import SOURCES

    filters = yaml.load(WORKFLOW.read_bytes(), Loader=yaml.BaseLoader)["on"]["push"]["paths"]
    inputs = {
        *SOURCES,
        "tools/check_native_trial_readiness.py",
        "tests/test_native_readiness_command.py",
        "tests/fixtures/baseline_console.ps1",
        "tools/qualify_windows_baseline.ps1",
        "tools/qualify_skill_inventory.py",
        "toolchains/bootstrap/codex.json",
        "dev.ps1",
    }
    assert not any(pattern.startswith("!") for pattern in filters)
    assert not {name for name in inputs if not any(PurePosixPath(name).match(pattern) for pattern in filters)}


@pytest.fixture
def baseline_worker(tmp_path):
    """Run the real entry point with a scripted launcher and a private working directory."""
    shell = shutil.which("pwsh")
    if not shell:
        pytest.skip("The native workflow step requires PowerShell 7")
    root = WORKFLOW.parents[2]
    for name in (
        "toolchains/bootstrap/codex.json",
        "tools/qualify_skill_inventory.py",
        "tools/qualify_windows_baseline.ps1",
    ):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, target)
    shutil.copyfile(root / "tests/fixtures/baseline_console.ps1", tmp_path / "dev.ps1")
    environment = {name: os.environ[name] for name in ("SystemRoot", "TEMP", "TMP", "PATH") if name in os.environ}
    environment.update(HOME=str(tmp_path), USERPROFILE=str(tmp_path))
    return shell, environment


@pytest.mark.skipif(os.name != "nt", reason="Local discovery requires Windows x64")
@pytest.mark.parametrize(
    "case,status",
    [
        ("empty", 0),
        ("shared", 3),
        ("shared-error", 1),
        ("shared-invalid", 1),
        ("shared-stale", 1),
        ("capture-rpc-executor", 1),
        ("early-outside", 1),
    ],
)
def test_local_baseline_stops_before_ineligible_steps(tmp_path, baseline_worker, case, status):
    shell, environment = baseline_worker
    entry = tmp_path / "tools/qualify_windows_baseline.ps1"
    summary = tmp_path / "unused.md"
    process = subprocess.run(
        [shell, "-NoProfile", "-NonInteractive", "-File", str(entry)],
        cwd=entry.parent,
        capture_output=True,
        env={**environment, "CASE": case, "GITHUB_STEP_SUMMARY": str(summary)},
        timeout=30,
        check=False,
    )
    assert process.returncode == status
    assert b"private-host" not in process.stdout + process.stderr
    assert not summary.exists()
    assert (tmp_path / f"screened-{case}").exists()
    assert (tmp_path / "client").exists() == (not case.startswith("shared"))
    assert (tmp_path / f"captured-{case}").exists() == (case in {"empty", "capture-rpc-executor"})
    assert (tmp_path / f"discovered-{case}").exists() == (case == "empty")
    if case == "empty":
        assert b"19 scripted sessions" in process.stdout
        assert b"Signed-in trial eligibility remains unverified" in process.stdout
    if case == "capture-rpc-executor":
        assert b"MXC unavailable on executor" in process.stdout


def test_discovery_step_rejects_bad_evidence_without_printing_private_data(tmp_path, baseline_worker):
    shell, environment = baseline_worker
    step = tmp_path / "step.ps1"
    step.write_text(yaml.safe_load(WORKFLOW.read_bytes())["jobs"]["discover"]["steps"][-1]["run"], encoding="utf-8")
    environment.update(
        HOME=str(tmp_path),
        USERPROFILE=str(tmp_path),
        RUNNER_TEMP=str(tmp_path),
        RUNNER_OS="Windows",
        RUNNER_ARCH="X64",
        GITHUB_SHA="synthetic",
    )
    malformed = (
        "duplicate-count",
        "escaped-count",
        "case-count",
        "duplicate-scope",
        "duplicate-in-array",
        "wire-comment",
        "trailing-comma",
    )
    failures = {
        "capture-rpc": b"internal error",
        "capture-rpc-denied": b"access denied",
        "capture-rpc-unknown": b"unclassified",
        "capture-rpc-environment": b"local environment unavailable",
        "capture-rpc-proxy": b"managed proxy startup",
        "capture-rpc-create": b"process launch",
        "capture-rpc-prepare": b"command preparation or execution",
        "capture-rpc-mxc": b"MXC unavailable",
        "capture-rpc-executor": b"MXC unavailable on executor",
        "capture-rpc-managed": b"executor proxy unavailable",
        "capture-rpc-unsupported": b"unsupported operation",
        "capture-rpc-multiple": b"missing file or path",
        "capture-rpc-fake-prefix": b"internal error",
    }
    for case in (
        "empty",
        *malformed,
        "early-outside",
        "early-prompt",
        "early-drift",
        "early-mixed",
        "early-status",
        "early-missing",
        "early-error",
        "capture-native",
        "capture-combined",
        *failures,
        "capture-rpc-wrong-id",
        "capture-rpc-text-id",
        "capture-rpc-both",
        "capture-rpc-malformed",
        "capture-text",
        "capture-overflow",
        "capture-boolean",
        "capture-malformed",
        "capture-drift",
        "capture-invalid",
        "capture-other",
        "hidden-failure",
        "text-check",
        "hidden-user",
        "hidden-enabled",
        "missing-scope",
        "unexpected-scope",
        "wrong-shape",
        "text-enabled",
        "negative-enabled",
        "offset",
        "false-repo",
        "overcount",
        "disabled",
        "text-ready",
        "text-ok",
        "text-count",
        "null-boundary",
        "false-prompts",
        "sent",
        "hidden-session",
        "discovery-only",
        "diagnostic",
        "text-sessions",
        "short-sessions",
        "missing-restoration",
        "outside-active",
        "duplicate",
        "scalar",
        "missing-rejection",
        "nested",
        "text-guides",
        "fraction",
        "array",
        "negative",
        "false-hash",
        "swapped-exit",
        "outside",
        "mismatch",
        "drift",
        "stale",
        "zero",
        "inference",
        "invalid",
        "contradiction",
        "exit",
    ):
        summary = tmp_path / f"{case}.md"
        process = subprocess.run(
            [shell, "-NoProfile", "-NonInteractive", "-File", str(step)],
            cwd=tmp_path,
            capture_output=True,
            env={**environment, "GITHUB_STEP_SUMMARY": str(summary), "CASE": case},
            timeout=30,
            check=False,
        )
        assert (tmp_path / f"screened-{case}").is_file()
        output = summary.read_bytes() if summary.is_file() else b""
        assert b"private-host" not in process.stdout + process.stderr + output
        assert process.returncode == int(case != "empty"), case
        if case.startswith("early-"):
            assert (tmp_path / f"early-{case}").is_file()
            assert not (tmp_path / f"captured-{case}").exists()
            assert not (tmp_path / f"discovered-{case}").exists()
            if case == "early-outside":
                assert b"Outside skills detected before context capture" in process.stderr
        if case in malformed:
            assert b"Malformed anonymous evidence" in process.stderr, case
            assert (tmp_path / f"discovered-{case}").is_file()
        if case.startswith("capture-") or case in {
            "hidden-failure",
            "text-check",
            "text-ok",
            "text-count",
            "null-boundary",
        }:
            assert not (tmp_path / f"discovered-{case}").exists()
        if case == "capture-native":
            assert b"Native command exit 0xC0000142" in output and b"Request qualification was not run" in output
        elif case in failures:
            category = failures[case]
            diagnostic = b"Native command RPC failure (" + category + b")"
            assert (
                diagnostic in output and diagnostic in process.stdout and b"Request qualification was not run" in output
            )
            assert b"4294967295" not in process.stdout + process.stderr + output
        elif case == "capture-combined":
            labels = (
                b"matched_prefix, profile_skill_addition, matched_disabled_profile_context, "
                b"host_shell_countercontrol, native_command"
            )
            assert labels in output and labels in process.stdout
            assert b"Native command exit 0xC0000142" in output
            assert b"Failed context checks 5" in output and b"baseline_transport" not in output
        elif case == "capture-other":
            assert b"Failed controls include unclassified" in output
            assert b"Failed context checks 1" in output and b"Native command exit" not in output
        elif case in {"empty", "outside", "disabled"}:
            per_scope = int(case != "empty")
            assert (tmp_path / f"discovered-{case}").is_file()
            enabled = int(case == "outside")
            counts = f"Outside entries {2 * per_scope} (user {per_scope}, repo {per_scope}, enabled {enabled})"
            assert counts.encode() in output, case
            assert b"Temporary guides verified 3" in output and b"Commit synthetic" in output
            assert (b"19 scripted sessions" in output) == (case == "empty")
            assert (b"Request controls skipped" in output) == (case != "empty")
        else:
            assert not output


@pytest.mark.parametrize("hosted", [False, True])
@pytest.mark.parametrize("case", ["platform", "both", "mixed", "unknown", "missing", "hidden"])
def test_worker_screen_stops_before_client_setup(tmp_path, baseline_worker, case, hosted):
    shell, environment = baseline_worker
    summary = tmp_path / "summary.md"
    script = tmp_path / "tools/qualify_windows_baseline.ps1"
    if not hosted and os.name != "nt":
        pytest.skip("Local discovery requires Windows x64")
    result = subprocess.run(
        [shell, "-NoProfile", "-NonInteractive", "-File", str(script), *(["-Hosted"] if hosted else [])],
        cwd=tmp_path,
        capture_output=True,
        env={
            **environment,
            "CASE": case,
            "RUNNER_OS": "Windows",
            "RUNNER_ARCH": "X64",
            "RUNNER_TEMP": str(tmp_path),
            "GITHUB_STEP_SUMMARY": str(summary),
        },
        timeout=30,
    )
    assert (tmp_path / f"screened-{case}").is_file()
    assert not (tmp_path / "client").exists()
    assert not (tmp_path / f"early-{case}").exists()
    output = summary.read_bytes() if summary.is_file() else b""
    assert b"private-host" not in result.stdout + result.stderr + output
    assert result.returncode == (3 if case in {"platform", "both"} else 1)
    if case in {"platform", "both", "mixed"}:
        assert b"Process container API" in result.stdout
        assert (b"Shared skills detected" in result.stdout) == (case != "platform")
        assert (b"probe failed" in result.stdout) == (case == "mixed")
        assert (b"Process container API" in output) == hosted
    else:
        assert not output
