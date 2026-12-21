"""Independent readiness and execution controls for the automatic environment."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import _bootstrap_doctor as doctor
import _bootstrap_launch as launch
import _native_shells as shells
import pytest


def _run_frontend(tmp_path, arguments):
    from _windows_trial_process import run_owned

    root = Path(__file__).resolve().parents[1]
    shell = Path(os.environ["SYSTEMROOT"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    stdout, stderr = tmp_path / "stdout.native", tmp_path / "stderr.native"
    with stdout.open("wb") as out, stderr.open("wb") as err, open(os.devnull, "rb") as stdin:
        result = run_owned(
            [
                str(shell),
                "-NoLogo",
                "-NoProfile",
                "-NonInteractive",
                "-File",
                *arguments,
            ],
            cwd=root,
            stdin=stdin,
            stdout=out,
            stderr=err,
            environment=dict(os.environ),
            timeout=15,
            memory_limit=512 * 1024**2,
            output_limit=256 * 1024,
            process_limit=8,
            write_io_limit=8 * 1024**2,
        )
    assert result["termination_reason"] is None
    assert result["job_active_processes_after_cleanup"] == 0
    return result["exit_code"], stderr.read_text(encoding="utf-8")


@pytest.mark.skipif(os.name != "nt", reason="Windows bootstrap job limits")
def test_launcher_process_budget(tmp_path):
    # Load only the policy function. Running the installer would require a network and a writable cache.
    script = tmp_path / "limits.ps1"
    script.write_text(
        r"""param([string]$Root)
$ErrorActionPreference='Stop'
$tokens=$null
$errors=$null
$path = Join-Path $Root 'toolchains/bootstrap/bootstrap.ps1'
$tree = [Management.Automation.Language.Parser]::ParseFile($path, [ref]$tokens, [ref]$errors)
if ($errors.Count) { throw $errors[0] }
$definition = $tree.Find({
    param($node)
    $node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Get-CommandProcessLimit'
}, $false)
. ([scriptblock]::Create($definition.Extent.Text))
$entry='tools/qualify_package_activation.py'
$inventory='tools/qualify_skill_inventory.py'
foreach($case in @(
    @{argv=@($entry);limit=124},
    @{argv=@('.\tools\qualify_package_activation.py','--name','x');limit=124},
    @{argv=@((Join-Path $Root $inventory));limit=124},
    @{argv=@($inventory,'--check-discovery');limit=64},
    @{argv=@('tests/qualify_package_activation.py');limit=64},
    @{argv=@('-c',$entry);limit=64},
    @{argv=@('-m',$inventory);limit=64},
    @{argv=@('tools/run_agent_trial.py',$entry);limit=64}
)) {
    if ((Get-CommandProcessLimit $Root $case.argv) -ne $case.limit) {throw "Unexpected limit for $($case.argv)"}
}
""",
        encoding="utf-8",
    )
    code, error = _run_frontend(tmp_path, [str(script), str(Path(__file__).resolve().parents[1])])
    assert code == 0, error


@pytest.mark.skipif(os.name != "nt", reason="Native Windows frontend argument contract")
@pytest.mark.parametrize(
    "arguments,message",
    [
        (["--command-memory-gib", "0", "python", "--version"], "integer from 1 to 32"),
        (["--command-memory-gib", "33", "python", "--version"], "integer from 1 to 32"),
        (["--command-memory-gib", "1.5", "python", "--version"], "integer from 1 to 32"),
        (["--command-memory-gib", "1", "--command-memory-gib", "2", "python", "--version"], "once"),
        (["library-find", "--task", "query"], "extracted library"),
        (["--credential-env", "EXAMPLE", "library-find"], "requires a development command"),
        (["--command-memory-gib", "18", "doctor"], "requires the python operation"),
        (["--command-memory-gib", "18", "codex"], "requires the python operation"),
        (["--command-memory-gib", "18", "crawl4ai", "check"], "requires the python operation"),
        (["python", "-B"], "Supply a Python module"),
        (["python", "-B", "-b", "-m", "pytest"], "Unsupported Python option"),
    ],
)
def test_frontend_rejects_invalid_command_budgets_before_installation(tmp_path, arguments, message):
    cache = tmp_path / "must-not-be-created"
    launcher = Path(__file__).resolve().parents[1] / "dev.ps1"
    code, error = _run_frontend(tmp_path, [str(launcher), "--cache-root", str(cache), *arguments])
    assert code != 0
    assert not cache.exists()
    assert message in error


def distribution(name: str, version: str, requires: list[str] | None = None) -> SimpleNamespace:
    return SimpleNamespace(metadata={"Name": name}, version=version, requires=requires or [])


@pytest.fixture
def isolated_imports(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.setattr(sys, "argv", sys.argv.copy())


def test_doctor_checks_the_complete_dependency_graph(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, isolated_imports):
    lock = tmp_path / "requirements.txt"
    lock.write_text("alpha==1.0\nbeta==2.0\n", encoding="utf-8")
    installed = [distribution("Alpha", "1.0", ["beta>=2"]), distribution("beta", "2.0")]
    monkeypatch.setattr(doctor.importlib.metadata, "distributions", lambda **kwargs: installed)
    result = doctor.observation(tmp_path, [lock], ["json"])
    assert result["packages"] == [("alpha", "1.0"), ("beta", "2.0")]
    installed[0].requires = ["beta>=3"]
    with pytest.raises(ValueError, match="Unsatisfied installed dependency"):
        doctor.observation(tmp_path, [lock], [])


@pytest.mark.parametrize("create_file", [False, True])
def test_doctor_requires_the_owned_package_directory(tmp_path: Path, create_file: bool) -> None:
    packages = tmp_path / "packages"
    if create_file:
        packages.write_text("this is not a package directory", encoding="utf-8")
    with pytest.raises(ValueError, match="Owned package directory"):
        doctor.observation(packages, [], [])


def test_doctor_restores_import_path_after_real_graph_checks(tmp_path: Path, isolated_imports: None) -> None:
    packages = tmp_path / "packages"
    packages.mkdir()
    metadata = packages / "bootstrap_doctor_probe-1.0.dist-info"
    metadata.mkdir()
    (metadata / "METADATA").write_text(
        "Metadata-Version: 2.4\nName: bootstrap-doctor-probe\nVersion: 1.0\n", encoding="utf-8"
    )
    lock = tmp_path / "requirements.txt"
    lock.write_text("bootstrap-doctor-probe==1.0\n", encoding="utf-8")
    original = sys.path
    entries = original.copy()
    result = doctor.observation(packages, [lock], ["json"])
    assert result["packages"] == [("bootstrap-doctor-probe", "1.0")]
    assert sys.path is original and sys.path == entries
    lock.write_text("bootstrap-doctor-probe==2.0\n", encoding="utf-8")
    with pytest.raises(ValueError, match="inventory differs"):
        doctor.observation(packages, [lock], [])
    assert sys.path is original and sys.path == entries


def test_strict_package_imports_reject_ambient_modules(tmp_path, monkeypatch, isolated_imports):
    monkeypatch.setattr(doctor.importlib.metadata, "distributions", lambda **kwargs: [])
    with pytest.raises(ValueError, match="owned packages"):
        doctor.observation(tmp_path, [], ["json"], require_package_imports=True)


@pytest.mark.parametrize(
    ("locked", "installed", "message"),
    [
        ("alpha==1\n", [], "inventory differs"),
        ("alpha==1\n", [distribution("alpha", "1"), distribution("extra", "1")], "inventory differs"),
        ("alpha==1\n", [distribution("alpha", "1"), distribution("Alpha", "1")], "Duplicate installed"),
        ("alpha>=1\n", [distribution("alpha", "1")], "exact registry version pins"),
        ("alpha==1\nalpha==2\n", [distribution("alpha", "1")], "Conflicting locked"),
    ],
)
def test_doctor_refuses_incomplete_or_ambiguous_environments(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, isolated_imports, locked, installed, message
):
    lock = tmp_path / "requirements.txt"
    lock.write_text(locked, encoding="utf-8")
    monkeypatch.setattr(doctor.importlib.metadata, "distributions", lambda **kwargs: installed)
    with pytest.raises(ValueError, match=message):
        doctor.observation(tmp_path, [lock], [])


def test_module_mode_imports_the_selected_checkout(tmp_path: Path, isolated_imports, capsys):
    name = "bootstrap_selected_checkout_probe"
    (tmp_path / (name + ".py")).write_text("import json,sys\nprint(json.dumps(sys.argv[1:]))\n", encoding="utf-8")
    assert launch.main(["--packages", str(tmp_path), "--root", str(tmp_path), "--", "-m", name, "", 'a"b', "λ"]) == 0
    assert json.loads(capsys.readouterr().out) == ["", 'a"b', "λ"]


def test_code_mode_matches_native_main_namespace(tmp_path: Path) -> None:
    script = Path(launch.__file__).resolve()
    code = (
        "import __main__, json, sys\n"
        "value: int = 1\n"
        'print(json.dumps({"main_globals": __main__.__dict__ is globals(), "name": __name__, '
        '"loader": __loader__.__name__, "spec": __spec__, "package": __package__, '
        '"file": "__file__" in globals(), "native_annotation": __main__.__annotations__["value"] is int, '
        '"argv": sys.argv}, sort_keys=True))'
    )
    runtime = [sys.executable, "-I", "-B"]
    args = ["-c", code, "one argument", "λ"]
    expected = subprocess.run([*runtime, *args], capture_output=True, check=True, timeout=15)
    observed = subprocess.run(
        [*runtime, str(script), "--packages", str(tmp_path), "--root", str(tmp_path), "--", *args],
        capture_output=True,
        check=False,
        timeout=15,
    )
    assert observed.returncode == 0
    assert observed.stdout == expected.stdout and observed.stderr == expected.stderr


def test_managed_code_mode_prioritizes_each_import_directory_once(
    tmp_path: Path, isolated_imports: None, capsys: pytest.CaptureFixture[str]
) -> None:
    packages, checkout = tmp_path / "packages", tmp_path / "checkout"
    packages.mkdir()
    checkout.mkdir()
    sys.path.extend((str(packages), str(checkout), str(packages)))
    code = "import json,sys; print(json.dumps(sys.path))"
    assert launch.main(["--packages", str(packages), "--root", str(checkout), "--", "-c", code]) == 0
    observed = json.loads(capsys.readouterr().out)
    assert observed[:2] == [str(checkout), str(packages)]
    assert observed.count(str(checkout)) == observed.count(str(packages)) == 1


def test_code_mode_matches_native_indentation(tmp_path: Path) -> None:
    script = Path(launch.__file__).resolve()
    runtime = [sys.executable, "-I", "-B"]
    arguments = ["-c", "    print('indented code')\n    print('tail')"]
    native = subprocess.run([*runtime, *arguments], capture_output=True, check=False, timeout=15)
    managed = subprocess.run(
        [*runtime, str(script), "--packages", str(tmp_path), "--root", str(tmp_path), "--", *arguments],
        capture_output=True,
        check=False,
        timeout=15,
    )
    assert managed.returncode == native.returncode and managed.stdout == native.stdout
    if native.returncode:
        assert b"IndentationError: unexpected indent" in native.stderr
        assert b"IndentationError: unexpected indent" in managed.stderr
    else:
        assert managed.stderr == native.stderr == b""


def test_script_mode_does_not_execute_outside_the_selected_checkout(tmp_path: Path, isolated_imports):
    root = tmp_path / "checkout"
    root.mkdir()
    foreign = tmp_path / "foreign.py"
    foreign.write_text("raise AssertionError('must not run')\n", encoding="utf-8")
    with pytest.raises(ValueError, match="selected checkout"):
        launch.main(["--packages", str(root), "--root", str(root), "--", str(foreign)])


def test_declared_missing_shell_does_not_fall_back_to_host_tools(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("AI_SKILLS_BASH", str(tmp_path / "missing"))
    monkeypatch.setattr(shells.shutil, "which", lambda _: pytest.fail("Must not discover another host executable"))
    with pytest.raises(RuntimeError, match="declared GNU Bash"):
        shells.discover()


def test_declared_shell_preserves_its_logical_installation_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    suffix = ".exe" if shells.os.name == "nt" else ""
    for name in ("bash", "head", "wc", "dash"):
        (tmp_path / (name + suffix)).write_bytes(b"owned test fixture")
    bash = tmp_path / ("bash" + suffix)
    monkeypatch.setenv("AI_SKILLS_BASH", str(bash))
    monkeypatch.setenv("AI_SKILLS_UNIX_BIN", str(tmp_path))
    monkeypatch.setenv("AI_SKILLS_DASH", str(tmp_path / ("dash" + suffix)))
    monkeypatch.setattr(
        shells.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args, 0, b"GNU bash, version fixture\n"),
    )
    monkeypatch.setattr(Path, "resolve", lambda *args, **kwargs: pytest.fail("Must preserve the admitted logical path"))
    runtime = shells.discover()
    assert runtime is not None
    assert runtime.bash == bash.absolute()
    assert runtime.utilities == tmp_path.absolute()
