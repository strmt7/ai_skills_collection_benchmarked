from __future__ import annotations

import json
import shlex
import subprocess
from importlib.metadata import requires
from itertools import takewhile
from pathlib import Path
from typing import Any

import pytest
import verify_dependency_lock as lockcheck
import yaml
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


def test_metadata_does_not_mask_changed_versions_or_hashes():
    assert lockcheck.requirement_lines("# command\nfoo==1\n  --hash=sha256:a\n # via project\n") == [
        "foo==1",
        "--hash=sha256:a",
    ]
    assert lockcheck.requirement_lines("foo==1\n") != lockcheck.requirement_lines("foo==2\n")
    assert lockcheck.requirement_lines("--hash=sha256:a\n") != lockcheck.requirement_lines("--hash=sha256:b\n")


def test_resolver_is_seeded_and_original_is_never_rewritten(tmp_path, monkeypatch):
    project = tmp_path / "pyproject.toml"
    project.write_text("[project]\n", encoding="utf-8")
    lock = tmp_path / "requirements-lock.txt"
    lock.write_text("foo==1\n", encoding="utf-8")

    def run(command, **kwargs):
        target = Path(next(arg.split("=", 1)[1] for arg in command if arg.startswith("--output-file=")))
        assert target != lock
        assert target.read_text(encoding="utf-8") == "foo==1\n"
        assert "--upgrade" not in command
        target.write_text("foo==2\n", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(lockcheck.subprocess, "run", run)
    assert not lockcheck.verify(project, lock)["valid"]
    assert lock.read_text(encoding="utf-8") == "foo==1\n"


def test_resolver_failure_fails_closed(tmp_path, monkeypatch):
    project = tmp_path / "pyproject.toml"
    project.write_text("[project]\n", encoding="utf-8")
    lock = tmp_path / "requirements-lock.txt"
    lock.write_text("foo==1\n", encoding="utf-8")
    monkeypatch.setattr(
        lockcheck.subprocess, "run", lambda command, **kwargs: subprocess.CompletedProcess(command, 1, "", "failed")
    )
    result = lockcheck.verify(project, lock)
    assert not result["valid"]
    assert result["diagnostic"] == "failed"


def test_report_lock_checks_report_extra_without_development_dependencies(tmp_path, monkeypatch):
    project = tmp_path / "pyproject.toml"
    project.write_text("[project]\n", encoding="utf-8")
    lock = tmp_path / "reports.txt"
    original = b"pillow==13.0.0\r\n"
    lock.write_bytes(original)

    def run(command, **kwargs):
        assert [arg for arg in command if arg.startswith("--extra=")] == ["--extra=reports"]
        target = Path(next(arg.split("=", 1)[1] for arg in command if arg.startswith("--output-file=")))
        assert target.read_bytes() == b"pillow==13.0.0\n"
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(lockcheck.subprocess, "run", run)
    assert lockcheck.verify(project, lock, ("reports",))["valid"]
    assert lock.read_bytes() == original


def test_report_lock_rejects_project_changes_during_resolution(tmp_path, monkeypatch):
    project = tmp_path / "pyproject.toml"
    project.write_text("[project]\n", encoding="utf-8")
    lock = tmp_path / "reports.txt"
    lock.write_bytes(b"pillow==13.0.0\n")

    def run(command, **kwargs):
        assert Path(command[-1]) == project.resolve()
        project.write_text('[project]\nname = "changed"\n', encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(lockcheck.subprocess, "run", run)
    assert lockcheck.verify(project, lock, ("reports",)) == {
        "valid": False,
        "errors": ["project changed during verification"],
    }


def test_report_extra_cli_reaches_seeded_verifier(tmp_path, monkeypatch, capsys):
    project, lock = tmp_path / "pyproject.toml", tmp_path / "reports.txt"

    def verify(actual_project, actual_lock, extras):
        assert (actual_project, actual_lock, extras) == (project, lock, ("reports",))
        return {"valid": True, "errors": []}

    monkeypatch.setattr(lockcheck, "verify", verify)
    assert lockcheck.main(["--project", str(project), "--lock", str(lock), "--extra", "reports", "--json"]) == 0
    assert '"valid": true' in capsys.readouterr().out


def test_report_projection_preserves_active_pins_and_their_hashes():
    source = (
        "sample==1 ; python_version < '3.12' \\\n    --hash=sha256:abc\n"
        "sample==2 ; python_version >= '3.12' \\\n    --hash=sha256:def\n"
        "typing-extensions==4.16.0 ; python_version < '3.13'\n"
    )
    assert lockcheck.active_report_lines(source, {"python_version": "3.11"}) == [
        "sample==1 \\",
        "--hash=sha256:abc",
        "typing-extensions==4.16.0",
    ]
    assert lockcheck.active_report_lines(source, {"python_version": "3.14"}) == [
        "sample==2 \\",
        "--hash=sha256:def",
    ]


def _workflow_jobs(name: str) -> dict[str, Any]:
    path = lockcheck.ROOT / ".github" / "workflows" / f"{name}.yml"
    jobs: dict[str, Any] = yaml.safe_load(path.read_bytes())["jobs"]
    return jobs


def test_dependency_audit_runs_even_if_resolution_fails():
    job = _workflow_jobs("pip-audit")["audit"]
    assert not job.get("continue-on-error")
    setup, resolution, audit = job["steps"][-3:]
    assert setup["id"] == "audit_setup"
    assert "--require-hashes -r requirements-lock.txt" in setup["run"]
    assert "--dry-run --ignore-installed --require-hashes" in resolution["run"]
    assert audit["if"] == "${{ !cancelled() && steps.audit_setup.outcome == 'success' }}"
    assert audit["run"] == 'python tools/audit_dependency_locks.py --summary "$GITHUB_STEP_SUMMARY"'
    assert not any(step.get("continue-on-error") for step in (setup, resolution, audit))


def test_python_matrix_matches_validation_bootstrap_and_coverage():
    jobs = _workflow_jobs("offline-validation")
    matrix = jobs["validate"]["strategy"]["matrix"]
    versions = matrix["python-version"]
    series = ["3.11", "3.12", "3.13", "3.14"]
    assert [version.rsplit(".", 1)[0] for version in versions] == series
    for job in ("latest-test-dependencies", "report-compatibility"):
        assert jobs[job]["strategy"]["matrix"]["python-version"] == versions
    types = _workflow_jobs("mypy")["type-check"]["strategy"]["matrix"]
    assert types["python-version"] == series
    assert [(row["python-version"], row["runtime"]) for row in types["include"]] == list(
        zip(series, versions, strict=True)
    )
    bootstrap = json.loads((lockcheck.ROOT / "toolchains/bootstrap/manifest.json").read_bytes())
    runtime = bootstrap["profiles"]["validation"]["python"]
    assert runtime == versions[-1] == bootstrap["pythons"][runtime]["version"]
    for job in _workflow_jobs("pip-audit").values():
        (audit_python,) = (
            step["with"]["python-version"] for step in job["steps"] if "python-version" in step.get("with", {})
        )
        assert audit_python == runtime
    assert matrix["os"] == ["ubuntu-latest"]
    for job in ("validate", "latest-test-dependencies"):
        includes = jobs[job]["strategy"]["matrix"]["include"]
        assert [row["python-version"] for row in includes if row["os"] == "windows-latest"] == [runtime]
    lanes = {f"coverage-ubuntu-latest-{version}" for version in versions} | {f"coverage-windows-latest-{runtime}"}
    (command,) = (step["run"] for step in jobs["coverage"]["steps"] if "--expected-lanes" in step.get("run", ""))
    args = shlex.split(command)
    assert int(args[args.index("--expected-reports") + 1]) == len(lanes)
    expected = takewhile(lambda arg: not arg.startswith("--"), args[args.index("--expected-lanes") + 1 :])
    assert sorted(expected) == sorted(lanes)


@pytest.mark.parametrize(
    "python_version",
    _workflow_jobs("offline-validation")["report-compatibility"]["strategy"]["matrix"]["python-version"],
)
def test_report_lock_includes_active_referencing_dependencies(python_version):
    env = {"python_version": python_version.rsplit(".", 1)[0], "python_full_version": python_version}
    text = (lockcheck.ROOT / "requirements-reports-lock.txt").read_text(encoding="utf-8")
    active = {
        canonicalize_name(Requirement(line.removesuffix("\\").rstrip()).name)
        for line in lockcheck.active_report_lines(text, env)
        if not line.startswith("--")
    }
    for dependency in requires("referencing") or []:
        requirement = Requirement(dependency)
        if requirement.marker is None or requirement.marker.evaluate(env):
            assert canonicalize_name(requirement.name) in active


def test_audit_lock_has_stable_checkout_bytes() -> None:
    attributes = subprocess.check_output(
        ["git", "check-attr", "text", "eol", "--", "requirements-lock.txt"],
        cwd=lockcheck.ROOT,
        text=True,
        timeout=15,
    )
    assert attributes.splitlines() == ["requirements-lock.txt: text: set", "requirements-lock.txt: eol: lf"]


@pytest.mark.parametrize(
    "lock_files",
    [
        ("requirements-lock.txt", "requirements-reports-lock.txt", "requirements-coverage-lock.txt"),
        ("requirements-dev-lock.txt", "requirements-lock.txt"),
        (
            "requirements-dev-lock.txt",
            "requirements-reports-lock.txt",
            "requirements-runtime-lock.txt",
            "toolchains/bootstrap/requirements.txt",
        ),
    ],
)
def test_coinstalled_locks_agree_on_active_versions(lock_files: tuple[str, ...]) -> None:
    versions_by_package: dict[str, dict[str, list[str]]] = {}
    for filename in lock_files:
        text = (lockcheck.ROOT / filename).read_text(encoding="utf-8")
        for line in lockcheck.requirement_lines(text):
            if line.startswith("--hash="):
                continue
            requirement = Requirement(line.removesuffix("\\").rstrip())
            if requirement.marker is not None and not requirement.marker.evaluate():
                continue
            versions = versions_by_package.setdefault(canonicalize_name(requirement.name), {})
            versions.setdefault(str(requirement.specifier), []).append(filename)

    conflicts = {package: versions for package, versions in versions_by_package.items() if len(versions) > 1}
    assert not conflicts, f"Coinstalled dependency locks disagree on active versions: {conflicts}"
