"""Native sign-in admission must not import personal context or expose status text."""

from __future__ import annotations

import json
import struct
import sys
import tomllib
from contextlib import nullcontext
from dataclasses import replace
from pathlib import Path
from typing import Any

import _trial_rpc as rpc
import _trial_signin as signin
import pytest
from _trial_context import TrialContext, command
from _trial_execution_evidence import context_record
from _trial_provider import bind_credentials, credential_lease, validate_provider
from _windows_trial_profile import check_notifications
from run_agent_trial import exception_metadata


@pytest.mark.parametrize(
    "home", ["//server/share/profile", r"\\server\share\profile", "//?/C:/profile", r"\\?\C:\profile"]
)
def test_native_storage_rejects_network_and_device_namespaces_before_any_io(home):
    with pytest.raises(ValueError, match="local"):
        validate_provider({"authentication": "codex_signin", "codex_home": home, "credential_store": "file"})


@pytest.fixture
def native(tmp_path, monkeypatch):
    (tmp_path / "user").mkdir()
    monkeypatch.setattr(signin, "shared_user_skills", lambda: tmp_path / "user" / ".agents" / "skills")
    home, workspace, runtime, auth = (tmp_path / name for name in ("controller", "subject", "runtime", "signin"))
    for path in (home, workspace, runtime, auth):
        path.mkdir()
    context = TrialContext(
        home,
        workspace,
        runtime / "codex.exe",
        runtime / "python.exe",
        (runtime,),
        {"CODEX_HOME": str(home / "profile"), "HOME": str(home / "private-user")},
        {"HOME": str(workspace / ".trial-profile/profile")},
    )
    declaration = {"authentication": "codex_signin", "codex_home": str(auth), "credential_store": "file"}
    state: dict[str, Any] = {
        "calls": [],
        "text": b"Logged in using ChatGPT\n",
        "process": {
            "windows_job": True,
            "assigned_before_resume": True,
            "kill_on_close": True,
            "explicit_environment": True,
            "service_created_processes_tracked": False,
            "job_peak_memory_used_bytes": 64 * 1024**2,
            "exit_code": 0,
            "termination_reason": None,
            "job_active_processes_after_cleanup": 0,
            "output_limit_bytes": 65536,
            "wall_time_limit_seconds": 20.0,
            "job_memory_limit_bytes": 1024**3,
            "active_process_limit": 8,
            "write_io_limit_bytes": 1024**2,
            "job_write_io_bytes": 24,
            "write_io_overshoot_bytes": 0,
            "write_io_observation_error": None,
            "write_io_enforcement": "polled_job_transfer_accounting",
            "hard_storage_quota": False,
        },
    }

    def status(arguments, **options):
        state["calls"].append((arguments, options))
        options["stderr"].write(state["text"])
        return {**state["process"], "output_bytes": len(state["text"])}

    monkeypatch.setattr("_windows_trial_process.run_owned", status)
    return context, declaration, state


@pytest.mark.parametrize("store", ["file", "keyring", "auto"])
def test_existing_native_storage_is_explicit_and_does_not_require_a_key(native, store, native_catalog_pin):
    context, declaration, state = native
    declaration["credential_store"] = store
    original = context.controller_environment.copy()
    selected = bind_credentials(context, declaration, {})
    args, options = state["calls"][0]
    assert args == [str(context.cli), "-c", 'cli_auth_credentials_store="' + store + '"', "login", "status"]
    assert options["environment"]["CODEX_HOME"] == declaration["codex_home"]
    assert options["environment"]["HOME"] == original["HOME"]
    assert options["timeout"] == 20 and options["output_limit"] == 65536
    assert options["write_io_limit"] == 1024**2
    assert options["stdout"].closed and options["stderr"].closed
    assert context.controller_environment == original
    assert selected.tool_environment == context.tool_environment
    assert selected.signin is not None
    assert selected.signin.home == Path(declaration["codex_home"])
    assert "Logged in" not in json.dumps(context_record(selected))
    settings = {}
    invocation = command(
        replace(selected, native_catalog=native_catalog_pin(selected.cli)),
        "gpt-6.1-sol",
        "high",
        provider=declaration,
    )
    for index, option in enumerate(invocation[:-1]):
        if option == "-c":
            key, value = invocation[index + 1].split("=", 1)
            settings[key] = tomllib.loads("value=" + value)["value"]
    assert settings["model_provider"] == "openai"
    assert settings["cli_auth_credentials_store"] == store
    assert not any(key.startswith("model_providers.") for key in settings)
    assert settings["permissions.trial.filesystem"][declaration["codex_home"]] == "deny"
    assert not any(key.endswith(("env_key", "base_url")) for key in settings)
    assert "--ignore-user-config" in invocation and "--ephemeral" in invocation


@pytest.mark.skipif(sys.platform != "win32", reason="Windows directory notifications")
@pytest.mark.parametrize("existing", ["user", "agents", "skills"])
@pytest.mark.parametrize("noise", [False, True])
def test_temporary_shared_skill_rejects_clean_endpoints(native, existing, noise):
    context, declaration, _ = native
    shared = signin.shared_user_skills()
    assert shared is not None
    root = shared.parent.parent
    if existing != "user":
        shared.parent.mkdir()
    if existing == "skills":
        shared.mkdir()
    with pytest.raises(signin.TrialProfileChanged), credential_lease(context, declaration, {}):
        if noise:
            (root / "unrelated").mkdir()
        entry = shared / "temporary"
        entry.mkdir(parents=True)
        (entry / "SKILL.md").touch()
        (entry / "SKILL.md").unlink()
        entry.rmdir()
        if existing != "skills":
            shared.rmdir()
        if existing == "user":
            shared.parent.rmdir()
    assert not list(signin.trial_context_issues(Path(declaration["codex_home"])))


@pytest.mark.skipif(sys.platform != "win32", reason="Windows directory notifications")
@pytest.mark.parametrize("target", ["agents", "skills", "file"])
def test_shared_name_change_restored_before_exit_is_still_observed(native, target):
    context, declaration, _ = native
    shared = signin.shared_user_skills()
    assert shared is not None
    # Windows can refuse an ancestor rename while a descendant directory is open.
    original = shared.parent if target == "agents" else shared
    original.mkdir(parents=True)
    with pytest.raises(signin.TrialProfileChanged), credential_lease(context, declaration, {}):
        if target == "file":
            (shared / "guide.md").touch()
            (shared / "guide.md").unlink()
        else:
            moved = original.with_name("temporary")
            original.rename(moved)
            moved.rename(original)
    assert original.is_dir() and not list(original.iterdir())


@pytest.mark.skipif(sys.platform != "win32", reason="Windows directory notifications")
def test_shared_monitor_ignores_unrelated_activity_and_preserves_interruption(native):
    context, declaration, _ = native
    shared = signin.shared_user_skills()
    assert shared is not None
    shared.mkdir(parents=True)
    with credential_lease(context, declaration, {}):
        (shared.parent / "other").mkdir()
        (shared.parent.parent / "other" / "skills").mkdir(parents=True)
    with pytest.raises(InterruptedError), credential_lease(context, declaration, {}):
        (shared / "temporary").touch()
        raise InterruptedError
    (shared / "temporary").unlink()
    shared.rmdir()


@pytest.mark.parametrize("stage", ["before", "status", "execution"])
def test_shared_skills_disqualify_an_empty_profile(native, monkeypatch, stage):
    context, declaration, state = native
    home = Path(declaration["codex_home"])
    shared = signin.shared_user_skills()
    assert shared is not None
    shared.mkdir(parents=True)
    entry = shared / "personal-guide"
    original = signin.read_signin_status

    def observe(*args):
        result = original(*args)
        if stage == "status":
            entry.mkdir()
        return result

    monkeypatch.setattr(signin, "read_signin_status", observe)
    if stage == "execution":
        with pytest.raises(signin.TrialProfileChanged), credential_lease(context, declaration, {}):
            entry.mkdir()
    else:
        if stage == "before":
            entry.mkdir()
        with pytest.raises(signin.SigninAdmissionError) as error:
            bind_credentials(context, declaration, {})
        signin.verify_failed_signin_admission(error.value.admission)
        assert error.value.admission["reason"] == "shared_user_skills_not_empty"
        assert entry.name not in json.dumps(exception_metadata(error.value))
    assert not list(signin.profile_context_issues(home))
    assert entry.is_dir() and len(state["calls"]) == int(stage != "before")


@pytest.mark.parametrize("name", ["AGENTS.md", "AGENTS.override.md"])
@pytest.mark.parametrize("kind", ["file", "directory"])
def test_global_instructions_are_rejected_before_status_without_reading_content(native, name, kind):
    context, declaration, state = native
    entry = Path(declaration["codex_home"]) / name
    if kind == "directory":
        entry.mkdir()
    else:
        entry.write_bytes(b"private-instructions-canary")
    with pytest.raises(ValueError, match="global instructions"):
        bind_credentials(context, declaration, {})
    assert not state["calls"]
    assert entry.exists()


def test_global_instructions_created_during_status_are_also_rejected(native, monkeypatch):
    context, declaration, state = native
    original = signin.require_independent_home

    def check(home):
        if state["calls"]:
            (home / "AGENTS.md").write_bytes(b"late-private-canary")
        original(home)

    monkeypatch.setattr(signin, "require_independent_home", check)
    with pytest.raises(ValueError, match="global instructions"):
        bind_credentials(context, declaration, {})
    assert len(state["calls"]) == 1


@pytest.mark.parametrize("late", [False, True])
def test_signin_rejects_undeclared_rules_before_subject_launch(native, monkeypatch, late):
    context, declaration, state = native
    directory = Path(declaration["codex_home"]) / "rules"
    directory.mkdir()
    rule = directory / "owned.rules"

    def write_rule():
        rule.write_bytes(b"private-rule-canary")

    if late:
        original = signin.read_signin_status

        def insert_rule(*args, **kwargs):
            result = original(*args, **kwargs)
            write_rule()
            return result

        monkeypatch.setattr(signin, "read_signin_status", insert_rule)
    else:
        write_rule()

    with pytest.raises(signin.SigninAdmissionError, match="execution rules") as error:
        bind_credentials(context, declaration, {})
    assert len(state["calls"]) == int(late)
    assert error.value.admission["reason"] == "global_rules_present"
    assert "private-rule-canary" not in str(error.value) + json.dumps(error.value.admission)
    assert rule.read_bytes() == b"private-rule-canary"


def test_signin_ignores_entries_the_native_rule_loader_does_not_read(native):
    context, declaration, state = native
    directory = Path(declaration["codex_home"]) / "rules"
    directory.mkdir()
    (directory / "notes.txt").write_text("owned", encoding="utf-8")
    subdirectory = directory / "directory.rules"
    subdirectory.mkdir()
    (subdirectory / "nested.rules").touch()
    assert bind_credentials(context, declaration, {}).signin is not None
    assert len(state["calls"]) == 1


@pytest.mark.parametrize(
    "text",
    [
        b"Logged in using an API key - private-status-canary",
        b"API key configured - private-status-canary\nAuthentication is checked when you send a request.\n",
        b"Not logged in",
        b"",
        b"Logged in using ChatGPT\nprivate-status-canary",
    ],
)
def test_non_chatgpt_or_ambiguous_status_is_retained_without_raw_output(native, text):
    context, declaration, state = native
    state["text"] = text
    with pytest.raises(signin.SigninAdmissionError) as error:
        bind_credentials(context, declaration, {})
    metadata = exception_metadata(error.value)
    assert metadata["native_signin_admission"]["admitted"] is False
    expected = (
        "apikey" if text.startswith((b"Logged in using an API key - ", b"API key configured - ")) else "unclassified"
    )
    assert metadata["native_signin_admission"]["mode"] == expected
    signin.verify_failed_signin_admission(metadata["native_signin_admission"])
    assert "private-status-canary" not in str(error.value) + json.dumps(metadata)
    assert context.signin is None
    assert state["calls"][0][1]["stderr"].closed


@pytest.mark.parametrize(
    "field,value",
    [
        ("exit_code", 1),
        ("exit_code", False),
        ("job_active_processes_after_cleanup", 1),
        ("job_active_processes_after_cleanup", False),
        ("kill_on_close", False),
        ("explicit_environment", False),
        ("termination_reason", "timeout"),
        ("wall_time_limit_seconds", True),
        ("active_process_limit", 9),
        ("job_write_io_bytes", False),
        ("job_write_io_bytes", 1024**2 + 1),
        ("write_io_observation_error", "owned-error"),
    ],
)
def test_status_must_prove_completed_owned_execution(native, field, value):
    context, declaration, state = native
    state["process"][field] = value
    with pytest.raises(signin.SigninAdmissionError) as error:
        bind_credentials(context, declaration, {})
    assert error.value.admission["mode"] == "chatgpt"
    assert error.value.admission["admitted"] is False


@pytest.mark.parametrize("interrupt", [False, True])
def test_lease_uses_no_key_source_and_cannot_be_reused_after_exit(native, interrupt):
    context, declaration, _ = native

    class Unselected(dict):
        def get(self, *arguments):
            pytest.fail("Native sign-in consulted an API credential mapping")

    with (
        pytest.raises(InterruptedError) if interrupt else nullcontext(),
        credential_lease(context, declaration, Unselected()) as selected,
    ):
        assert selected.signin is not None
        if interrupt:
            raise InterruptedError
    assert selected is not None
    assert selected.controller_environment["CODEX_HOME"] == context.controller_environment["CODEX_HOME"]
    with pytest.raises(ValueError, match="active admitted"):
        command(selected, "gpt-6.1-sol", "high", provider=declaration)


@pytest.mark.parametrize("change", ["AGENTS.md", "AGENTS.override.md", "rules/new.rules", "skills/private/notes"])
def test_trial_rejects_context_added_during_execution_and_restores_home(native, change):
    context, declaration, _ = native
    entry = Path(declaration["codex_home"]) / change
    with (
        pytest.raises(signin.TrialProfileChanged) as error,
        credential_lease(context, declaration, {}) as selected,
    ):
        entry.parent.mkdir(parents=True, exist_ok=True)
        entry.write_bytes(b"private-instructions-canary")
    assert selected.controller_environment["CODEX_HOME"] == context.controller_environment["CODEX_HOME"]
    assert entry.read_bytes() == b"private-instructions-canary"
    assert str(entry.parent) not in str(error.value)
    assert "private" not in json.dumps(exception_metadata(error.value))


@pytest.mark.parametrize("replace_home", [False, True])
@pytest.mark.parametrize("during_status", [False, True])
def test_trial_rejects_disappearing_or_replaced_empty_profile(native, monkeypatch, replace_home, during_status):
    context, declaration, _ = native
    home = Path(declaration["codex_home"])
    status = signin.read_signin_status

    def move_home():
        home.rename(home.with_name("original"))
        if replace_home:
            home.mkdir()

    def observe(*args):
        result = status(*args)
        if during_status:
            move_home()
        return result

    monkeypatch.setattr(signin, "read_signin_status", observe)
    with pytest.raises(signin.TrialProfileChanged), credential_lease(context, declaration, {}):
        assert not during_status
        move_home()


def test_notification_batch_scans_all_names_and_handles_rename():
    def event(name, action, *, more=False):
        raw = name.encode("utf-16-le")
        step = (len(raw) + 15) & ~3 if more else 0
        return (struct.pack("<III", step, action, len(raw)) + raw).ljust(step, b"\0")

    unrelated = event("log", 1, more=True)
    check_notifications(unrelated + event("sessions\\AGENTS.md", 2))
    for action in (4, 5):
        with pytest.raises(signin.TrialProfileChanged):
            check_notifications(unrelated + event("AGENTS.override.MD", action))


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"short",
        struct.pack("<III", 0, 0, 2) + b"x\0",
        struct.pack("<III", 0, 1, 3) + b"abc",
        struct.pack("<III", 0, 1, 8) + b"x\0",
        struct.pack("<III", 4, 1, 2) + b"x\0",
        struct.pack("<III", 16, 1, 2) + b"x\0\0\0",
    ],
)
def test_missing_or_malformed_notification_fails_closed(raw):
    with pytest.raises(signin.TrialProfileChanged):
        check_notifications(raw)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows directory notifications")
@pytest.mark.parametrize("name", ["AGENTS.md", "Agents.override.md", "skills/example/SKILL.md", "rules/user.rules"])
@pytest.mark.parametrize("preceding_noise", [False, True])
def test_transient_profile_input_rejects_an_otherwise_clean_trial(native, name, preceding_noise):
    context, declaration, _ = native
    home = Path(declaration["codex_home"])
    entry = home / name
    (home / "skills").mkdir()
    (home / "rules").mkdir()
    with pytest.raises(signin.TrialProfileChanged), credential_lease(context, declaration, {}):
        if preceding_noise:
            (home / "runtime-state.json").touch()
        entry.parent.mkdir(exist_ok=True)
        entry.write_bytes(b"temporary")
        entry.unlink()
        if entry.parent.name == "example":
            entry.parent.rmdir()
    assert not list(signin.profile_context_issues(home))


def test_profile_check_allows_unrelated_runtime_metadata_and_preserves_execution_error(native):
    context, declaration, _ = native
    home = Path(declaration["codex_home"])
    with credential_lease(context, declaration, {}):
        (home / "runtime-state.json").write_text("{}")
    with pytest.raises(InterruptedError), credential_lease(context, declaration, {}) as selected:
        (home / "AGENTS.md").touch()
        raise InterruptedError
    assert selected.controller_environment["CODEX_HOME"] == context.controller_environment["CODEX_HOME"]


@pytest.mark.parametrize("kind", ["controller", "subject", "runtime", "parent", "missing"])
def test_authentication_store_is_not_a_subject_or_runtime_grant(native, kind):
    context, declaration, state = native
    paths = {
        "controller": context.home,
        "subject": context.workspace,
        "runtime": context.readable_roots[0],
        "parent": context.home.parent,
        "missing": context.home.parent / "missing",
    }
    declaration["codex_home"] = str(paths[kind])
    with pytest.raises(ValueError, match="disjoint"):
        bind_credentials(context, declaration, {})
    assert state["calls"] == []


@pytest.mark.parametrize(
    "field,value",
    [
        ("codex_home", "relative"),
        ("codex_home", "/"),
        ("codex_home", "C:\\"),
        ("codex_home", "\\\\server\\share\\signin"),
        ("codex_home", "C:/parent/../signin"),
        ("codex_home", "C:/signin\n"),
        ("credential_store", "ephemeral"),
        ("credential_store", None),
    ],
)
def test_native_declarations_reject_ambiguous_or_unavailable_authentication_modes(native, field, value):
    _, declaration, state = native
    declaration[field] = value
    with pytest.raises(ValueError):
        validate_provider(declaration)
    assert state["calls"] == []


@pytest.mark.parametrize(
    "extra", [{"credential_env": "OTHER"}, {"base_url": "https://example.test"}, {"api_key": "private-mode-canary"}]
)
def test_native_authentication_cannot_be_mixed_with_another_provider_route(native, extra):
    _, declaration, _ = native
    with pytest.raises(ValueError):
        validate_provider({**declaration, **extra})


def test_native_binding_cannot_be_reused_for_a_different_store_or_rpc_control(native):
    context, declaration, state = native
    selected = bind_credentials(context, declaration, {})
    with pytest.raises(ValueError):
        command(selected, "gpt-6.1-sol", "high")
    with pytest.raises(ValueError):
        command(selected, "gpt-6.1-sol", "high", provider={**declaration, "credential_store": "auto"})
    with pytest.raises(ValueError, match="credential-free"):
        rpc.command_control(selected, ["fixture"], context.home.parent / "forbidden-observations")
    with pytest.raises(ValueError, match="disjoint"):
        bind_credentials(selected, declaration, {})
    assert len(state["calls"]) == 1


@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize("entry", ["private-guide/SKILL.md", "notes.txt", "empty-directory"])
def test_profile_skills_cannot_enter_the_baseline(native, monkeypatch, late, entry):
    context, declaration, state = native
    root = Path(declaration["codex_home"]) / "skills"
    root.mkdir()
    target = root / entry

    def populate():
        if entry == "empty-directory":
            target.mkdir()
        else:
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(b"private-skill-body")

    if late:
        original = signin.read_signin_status

        def insert(*args, **kwargs):
            result = original(*args, **kwargs)
            populate()
            return result

        monkeypatch.setattr(signin, "read_signin_status", insert)
    else:
        populate()
    with pytest.raises(signin.SigninAdmissionError, match="populated skills directory") as error:
        bind_credentials(context, declaration, {})
    assert len(state["calls"]) == int(late)
    assert error.value.admission == {"admitted": False, "mode": "not_checked", "reason": "skills_directory_not_empty"}
    signin.verify_failed_signin_admission(error.value.admission)
    assert entry not in str(error.value)
    assert target.is_dir() if entry == "empty-directory" else target.read_bytes() == b"private-skill-body"


def test_empty_skills_directory_does_not_change_the_baseline(native):
    context, declaration, state = native
    (Path(declaration["codex_home"]) / "skills").mkdir()
    assert bind_credentials(context, declaration, {}).signin is not None
    assert len(state["calls"]) == 1
