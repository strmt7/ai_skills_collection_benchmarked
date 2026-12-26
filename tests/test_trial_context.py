from __future__ import annotations

import json
import os
import sys
import tomllib
from dataclasses import replace
from pathlib import Path

import _trial_context as context
import pytest
import qualify_trial_profile_cleanup as profile_cleanup
from _agent_tool_runtime import profile_environment
from _windows_trial_process import run_owned


@pytest.fixture
def paths(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    cli, python = runtime / "codex.exe", runtime / "python.exe"
    cli.write_bytes(b"owned CLI fixture")
    python.write_bytes(b"owned Python fixture")
    parent = {
        "SystemRoot": str(tmp_path / "system"),
        "WINDIR": str(tmp_path / "system"),
        "COMSPEC": str(tmp_path / "system/cmd.exe"),
        "PATHEXT": ".EXE;.CMD",
        "SystemDrive": tmp_path.anchor,
        "PATH": "unrelated-personal-bin",
        "PSModuleAnalysisCachePath": str(tmp_path / "host-cache"),
        "PARENT_CANARY": "must stay in the controller's parent",
    }
    return tmp_path / "controller", workspace, cli, python, (runtime,), parent


def create(paths):
    home, workspace, cli, python, roots, parent = paths
    return context.create_context(home, workspace, cli, python, roots, parent=parent)


def test_controller_reservation_uses_the_os_temporary_location_outside_a_deep_checkout(tmp_path, monkeypatch):
    checkout = tmp_path / "deep/checkout"
    checkout.mkdir(parents=True)
    system_temporary = tmp_path / "os-temporary"
    system_temporary.mkdir()
    monkeypatch.chdir(checkout)
    monkeypatch.setattr(context.tempfile, "tempdir", str(system_temporary))
    with context.temporary_trial_paths() as first, context.temporary_trial_paths() as second:
        assert first[0].parent != second[0].parent
        for workspace, controller in (first, second):
            assert workspace.parent == controller.parent
            assert workspace.parent.is_dir()
            assert not workspace.exists() and not controller.exists()
            assert workspace.is_relative_to(system_temporary) and not workspace.is_relative_to(checkout)
            controller.mkdir()
            workspace.mkdir()
    assert not list(system_temporary.iterdir())


@pytest.mark.skipif(sys.platform != "win32", reason="Windows path casing")
def test_trial_temp_preserves_native_directory_spelling(tmp_path, monkeypatch):
    parent = tmp_path / "TrialRoot"
    parent.mkdir()
    alias = tmp_path / "trialroot"
    if not alias.exists():
        pytest.skip("Case-sensitive filesystem")
    monkeypatch.setattr(context.tempfile, "gettempdir", lambda: str(alias))
    with context.temporary_trial_paths() as (workspace, controller):
        assert workspace.parent == controller.parent
        assert workspace.parent.parent.samefile(parent)
        assert str(workspace.parent) == str(workspace.parent.resolve(strict=True))
    assert not list(parent.iterdir())


@pytest.mark.skipif(sys.platform != "win32", reason="Windows native shell profile length limit")
def test_native_trial_uses_local_app_data_when_redirected_temporary_path_is_too_long(tmp_path, monkeypatch):
    reserve_units = len(str(tmp_path / "workspace/.trial-profile" / context.MODULE_CACHE_FILE))
    # Each astral character occupies two UTF-16 code units.
    long = tmp_path / ("\U0001f600" * ((context.WINDOWS_NATIVE_PROFILE_LIMIT - reserve_units) // 2 + 5))
    long.mkdir()
    local = tmp_path / "local"
    local.mkdir()
    monkeypatch.setattr(context.tempfile, "tempdir", str(long))
    monkeypatch.setattr(context, "_windows_local_app_data", lambda: local)
    with context.temporary_trial_paths() as (workspace, controller):
        assert workspace.parent.parent == controller.parent.parent == local
        assert not list(long.iterdir())
    assert not list(local.iterdir())


@pytest.mark.skipif(sys.platform != "win32", reason="Windows known folder resolution")
def test_native_trial_resolves_default_local_app_data_in_a_fresh_redirected_process(tmp_path):
    profile = tmp_path / ("p" * max(1, 180 - len(str(tmp_path)) - 1))
    environment = profile_environment(profile, {})
    environment["SYSTEMDRIVE"] = os.environ["SYSTEMDRIVE"]
    expected = context._windows_local_app_data()
    probe = (
        "import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1])\n"
        "from _trial_context import temporary_trial_paths\n"
        "with temporary_trial_paths() as (workspace, controller):\n"
        "    assert workspace.parent.parent == controller.parent.parent == Path(sys.argv[2])\n"
        "    reserved = workspace.parent\n"
        "assert not reserved.exists()\n"
    )
    with (
        open(os.devnull, "rb") as stdin,
        (tmp_path / "stdout.native").open("xb") as stdout,
        (tmp_path / "stderr.native").open("xb") as stderr,
    ):
        process = run_owned(
            [sys.executable, "-I", "-B", "-c", probe, str(Path(context.__file__).parent), str(expected)],
            cwd=tmp_path,
            environment=environment,
            stdin=stdin,
            stdout=stdout,
            stderr=stderr,
            timeout=20,
            output_limit=1024**2,
            memory_limit=1024**3,
            process_limit=8,
        )
    assert process["exit_code"] == 0, (tmp_path / "stderr.native").read_text(encoding="utf-8")
    assert process["termination_reason"] is None and process["job_active_processes_after_cleanup"] == 0


@pytest.mark.skipif(sys.platform != "win32", reason="Windows native shell profile length limit")
def test_native_trial_rejects_explicit_oversized_profile_before_creation(paths):
    home, workspace, cli, python, roots, parent = paths
    home /= "controller" * 20
    with pytest.raises(ValueError, match="UTF-16 code units"):
        context.create_context(home, workspace, cli, python, roots, parent=parent)
    assert not home.parent.exists()
    assert not (workspace / ".trial-profile").exists()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows native shell profile length limit")
def test_trial_temp_resolution_reports_missing_valid_location(tmp_path, monkeypatch):
    def missing():
        raise ValueError("owned directory search failure")

    monkeypatch.setattr(context.tempfile, "gettempdir", missing)
    monkeypatch.setattr(context, "_windows_local_app_data", missing)
    with (
        pytest.raises(ValueError, match="system temporary directory.*Windows Local AppData"),
        context.temporary_trial_paths(),
    ):
        pytest.fail("A trial reservation must require an available directory")


def test_trial_temp_rejects_resolution_to_a_different_directory(tmp_path, monkeypatch):
    other = tmp_path / "unrelated"
    other.mkdir()
    original = Path.resolve

    def redirect(path, strict=False):
        if path.name.startswith("skills-trial-"):
            return other
        return original(path, strict=strict)

    monkeypatch.setattr(context.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(context, "_windows_local_app_data", lambda: tmp_path)
    monkeypatch.setattr(Path, "resolve", redirect)
    with (
        pytest.raises(context.TrialPathAdmissionError, match="changed during resolution"),
        context.temporary_trial_paths(),
    ):
        pytest.fail("A different directory must not become the trial root")
    assert list(tmp_path.iterdir()) == [other]
    assert not list(other.iterdir())


def test_profile_control_matches_only_the_resolved_locked_path(tmp_path, monkeypatch):
    profile = tmp_path / "profile"
    profile.mkdir()
    fixture = profile / "fixture.bin"
    fixture.write_bytes(b"fixture")
    other = tmp_path / "fixture.bin"
    other.write_bytes(b"fixture")

    def matches(path, code=32):
        error = PermissionError(13, "fixture", str(path))
        monkeypatch.setattr(error, "winerror", code, raising=False)
        return profile_cleanup.is_fixture_lock(error, fixture)

    assert matches(fixture)
    assert matches(profile / ".." / "profile" / fixture.name)
    assert not matches(other)
    assert not matches(tmp_path / "missing")
    assert not matches(fixture, 5)
    assert not profile_cleanup.is_fixture_lock(PermissionError(), fixture)


def test_trial_cleanup_retries_a_transient_sharing_violation(tmp_path, monkeypatch):
    directory = context.tempfile.TemporaryDirectory(dir=tmp_path)
    remove = directory.cleanup
    delays: list[float] = []
    error = PermissionError("fixture sharing violation")
    monkeypatch.setattr(error, "winerror", 32, raising=False)

    def cleanup():
        if not delays:
            raise error
        remove()

    monkeypatch.setattr(directory, "cleanup", cleanup)
    monkeypatch.setattr(context.tempfile, "TemporaryDirectory", lambda **options: directory)
    monkeypatch.setattr(context, "sleep", delays.append)
    with context.temporary_trial_paths() as (workspace, controller):
        workspace.mkdir()
        controller.mkdir()
    assert delays == [context.CLEANUP_RETRY_DELAYS[0]]
    assert not Path(directory.name).exists()


@pytest.mark.parametrize("winerror", [32, 5, None])
def test_trial_cleanup_propagates_persistent_or_unrelated_errors(tmp_path, monkeypatch, winerror):
    directory = context.tempfile.TemporaryDirectory(dir=tmp_path)
    remove = directory.cleanup
    delays: list[float] = []
    calls: list[bool] = []
    error = PermissionError("fixture cleanup failure")
    if winerror is not None:
        monkeypatch.setattr(error, "winerror", winerror, raising=False)

    def cleanup():
        calls.append(True)
        raise error

    monkeypatch.setattr(directory, "cleanup", cleanup)
    monkeypatch.setattr(context.tempfile, "TemporaryDirectory", lambda **options: directory)
    monkeypatch.setattr(context, "sleep", delays.append)
    try:
        with pytest.raises(PermissionError) as caught, context.temporary_trial_paths():
            pass
        assert caught.value is error
        expected = context.CLEANUP_RETRY_DELAYS if winerror == 32 else ()
        assert tuple(delays) == expected and len(calls) == len(expected) + 1
        assert sum(delays) < 2
    finally:
        remove()


def test_private_context_has_separate_empty_profiles_and_no_parent_state(paths):
    value = create(paths)
    assert "PARENT_CANARY" not in value.controller_environment
    assert "unrelated-personal-bin" not in value.controller_environment["PATH"]
    assert "CODEX_HOME" not in value.tool_environment
    assert value.controller_environment["CODEX_HOME"] == str(value.home / "profile")
    assert not (value.home / "profile/AGENTS.md").exists()
    assert not (value.home / "profile/config.toml").exists()
    assert value.tool_environment["HOME"] == str(value.workspace / ".trial-profile/profile")
    assert value.tool_environment["PYTHONNOUSERSITE"] == "1"
    assert os.pathsep.join([str(value.python.parent), str(value.cli.parent)]) in value.tool_environment["PATH"]


def test_powershell_module_cache_is_private_and_writable_from_each_profile(paths):
    value = create(paths)
    for environment, profile in (
        (value.controller_environment, value.home),
        (value.tool_environment, value.workspace / ".trial-profile"),
    ):
        cache = Path(environment["PSModuleAnalysisCachePath"])
        assert cache == profile / "profile/AppData/Local/ModuleAnalysisCache"
        assert cache.parent.is_dir()
        assert not cache.exists()


def test_permission_and_context_settings_are_valid_toml_and_explicit(paths):
    value = create(paths)
    args = context.options(value, "gpt-6.1-sol", "high")
    settings = {}
    for option, text in zip(args[::2], args[1::2], strict=True):
        assert option == "-c"
        key, raw = text.split("=", 1)
        settings[key] = tomllib.loads("value=" + raw)["value"]
    assert settings["default_permissions"] == "trial"
    assert settings["windows.sandbox"] == "mxc"
    assert settings["permissions.trial.network.enabled"] is False
    assert settings["permissions.trial.filesystem"][":minimal"] == "read"
    assert settings["permissions.trial.filesystem"][str(value.readable_roots[0])] == "read"
    assert settings["shell_environment_policy.set"] == value.tool_environment
    assert settings["shell_environment_policy.inherit"] == "none"
    assert settings["project_doc_max_bytes"] == 0
    assert settings["skills.include_instructions"] is False
    assert settings["skills.bundled.enabled"] is False
    assert settings["tools.experimental_request_user_input.enabled"] is False
    assert all(settings[f"features.{name}"] is False for name in context.DISABLED_FEATURES)
    assert settings["features.multi_agent_v2.enabled"] is False
    assert settings["features.multi_agent_v2.disable_native_tools"] is True
    command = context.command(value, "gpt-6.1-sol", "high")
    assert "--ignore-user-config" in command and "--ephemeral" in command
    assert "--sandbox" not in command
    assert not any("bypass" in argument or "ignore-rules" in argument for argument in command)


@pytest.mark.parametrize("effort", ["low", "max"])
def test_exec_and_app_server_use_their_own_effort_and_search_options(paths, effort):
    value = create(paths)
    args = context.command(value, "fixture-model", effort)
    position = args.index("exec")
    assert args[position + 1 : position + 5] == ["--web-search", "disabled", "--effort", effort]
    assert not any(item.startswith(("model_reasoning_effort=", "web_search=")) for item in args)
    server = context.options(value, "fixture-model", effort)
    assert f'model_reasoning_effort="{effort}"' in server
    assert 'web_search="disabled"' in server
    assert "--effort" not in server and "--web-search" not in server


@pytest.mark.parametrize("problem", ["existing", "reserved", "overlap", "broad", "uncovered", "environment"])
def test_invalid_context_is_rejected_before_creating_controller_state(paths, problem):
    home, workspace, cli, python, roots, parent = paths
    if problem == "existing":
        home.mkdir()
        (home / "sentinel").write_text("existing state", encoding="utf-8")
    elif problem == "reserved":
        (workspace / ".trial-profile").mkdir()
    elif problem == "overlap":
        home = workspace / "controller"
    elif problem == "broad":
        roots = (workspace.parent,)
    elif problem == "uncovered":
        roots = (cli.parent / "other",)
        roots[0].mkdir()
    elif problem == "environment":
        parent.pop("SystemDrive")
    with pytest.raises(ValueError):
        context.create_context(home, workspace, cli, python, roots, parent=parent)
    if problem == "existing":
        assert (home / "sentinel").read_text(encoding="utf-8") == "existing state"
    else:
        assert not home.exists()


def test_invalid_model_settings_are_rejected(paths):
    value = create(paths)
    for model, effort in [("", "high"), ("model\0suffix", "high"), ("gpt-6.1-sol", "invented")]:
        with pytest.raises(ValueError):
            context.options(value, model, effort)


def test_launch_command_survives_sorted_json_environment_round_trip(paths):
    value = create(paths)
    restored = replace(value, tool_environment=json.loads(json.dumps(value.tool_environment, sort_keys=True)))
    original_command = context.command(value, "fixture-model", "high")
    assert context.command(restored, "fixture-model", "high") == original_command
    changed = replace(restored, tool_environment={**restored.tool_environment, "PATH": "different-runtime"})
    assert context.command(changed, "fixture-model", "high") != original_command


@pytest.mark.parametrize("residue", ["directory", "file", "unreadable"])
def test_cleanup_requires_observed_absence(tmp_path, monkeypatch, residue):
    directory = context.tempfile.TemporaryDirectory(dir=tmp_path)
    root = Path(directory.name)
    remove = directory.cleanup
    original = Path.lstat

    def incomplete():
        if residue == "file":
            remove()
            root.write_bytes(b"replacement")
        elif residue == "unreadable":

            def deny(path):
                if path == root:
                    raise PermissionError("inspection denied")
                return original(path)

            monkeypatch.setattr(Path, "lstat", deny)

    try:
        monkeypatch.setattr(directory, "cleanup", incomplete)
        monkeypatch.setattr(context.tempfile, "TemporaryDirectory", lambda **options: directory)
        with pytest.raises(OSError), context.temporary_trial_paths() as (workspace, controller):
            workspace.mkdir()
            controller.mkdir()
        if residue == "file":
            assert root.read_bytes() == b"replacement"
    finally:
        if root.is_file():
            root.unlink()
        else:
            remove()
