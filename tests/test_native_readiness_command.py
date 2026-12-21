from __future__ import annotations

import json
import sys
from typing import Any

import check_native_trial_readiness as command
import pytest


@pytest.mark.parametrize(("state", "code"), [("absent", 0), ("empty", 0), ("populated", 1), ("file", 2)])
def test_shared_skills_check_is_read_only_and_never_admits_a_trial(tmp_path, monkeypatch, capsys, state, code):
    directory = tmp_path / "private-path-canary"
    if state == "file":
        directory.write_text("invalid", encoding="utf-8")
    elif state != "absent":
        directory.mkdir()
        if state == "populated":
            (directory / "private-entry-canary").mkdir()
    before = list(tmp_path.rglob("*"))
    monkeypatch.setattr("_trial_signin.shared_user_skills", lambda: directory)
    monkeypatch.setattr(command, "run", lambda *a, **kw: pytest.fail("unexpected plan or account access"))
    assert command.main(["--check-shared-skills"]) == code
    raw = capsys.readouterr().out
    assert "canary" not in raw
    report = json.loads(raw)
    assert report["scope"] == "windows_shared_skills_only"
    assert report["status"] == ["clear", "ineligible", "harness_error"][code]
    assert report["eligible"] is False
    assert report["model_inferences"] == 0
    if code == 1:
        assert report["reasons"] == ["shared_user_skills_not_empty"]
    assert list(tmp_path.rglob("*")) == before


def test_shared_skills_check_does_not_clear_unsupported_platform(monkeypatch, capsys):
    monkeypatch.setattr("_trial_signin.shared_user_skills", lambda: None)
    assert command.main(["--check-shared-skills", "--summary"]) == 2
    assert json.loads(capsys.readouterr().out)["error_code"] == "windows_profile_unavailable"


@pytest.mark.parametrize(
    "args",
    [
        ["--plan", "input"],
        ["--check-shared-skills", "--plan", "input"],
        ["--check-shared-skills", "--output", "new"],
        ["--check-shared-skills", "--require-clean-profile"],
    ],
)
def test_shared_skills_check_cannot_replace_the_full_check(args):
    with pytest.raises(SystemExit) as exc:
        command.main(args)
    assert exc.value.code == 2


@pytest.fixture
def admitted(tmp_path, monkeypatch):
    root, auth, runtime = (tmp_path / name for name in ("repo", "auth", "runtime"))
    for path in (root, auth, runtime):
        path.mkdir()
    source = {"tools/controller.py": "a" * 64}
    plan_path = tmp_path / "plan.json"
    plan_path.write_text("{}", encoding="utf-8")
    provider = {"authentication": "codex_signin", "codex_home": str(auth), "credential_store": "file"}
    plan = {
        "provider": provider,
        "model": "gpt-6.1-sol",
        "reasoning_effort": "high",
        "execution_source_sha256": source.copy(),
    }
    state: dict[str, Any] = {"archives": [], "probes": [], "source": source, "status": "eligible"}
    monkeypatch.setattr(command, "ROOT", root)
    monkeypatch.setattr(command, "execution_sources", lambda: state["source"])
    monkeypatch.setattr(
        command,
        "load_plan",
        lambda _: {
            "plan": plan,
            "runtime": {"roots": (runtime,), "cli": runtime / "codex.exe", "python": runtime / "python.exe"},
            "plan_sha256": "b" * 64,
        },
    )
    monkeypatch.setattr(command, "archive_sources", lambda *values: state["archives"].append(values))
    monkeypatch.setattr(command, "create_context", lambda *values: values)

    def probe(*values, require_clean_profile):
        state["require_clean_profile"] = require_clean_profile
        state["probes"].append(values)
        if state.get("drift"):
            state["source"] = {"tools/controller.py": "c" * 64}
        return {
            "status": state["status"],
            "eligible": state["status"] == "eligible",
            "model_inferences": 0,
            "raw_account_metadata_retained": False,
            "whole_model_trial_boundary_qualified": False,
        }

    monkeypatch.setattr(command, "probe", probe)
    return root, auth, runtime, plan_path, plan, state


@pytest.mark.parametrize("status", ["eligible", "ineligible", "harness_error"])
def test_readiness_publishes_its_metadata_outcome_without_running_a_trial(admitted, status):
    root, _, _, plan_path, _, state = admitted
    state["status"] = status
    output = root / ".venv/readiness"
    report = command.run(plan_path, output)
    assert report["status"] == status
    assert json.loads((output / "readiness.json").read_bytes()) == report
    assert report["model_inferences"] == 0 and report["whole_model_trial_boundary_qualified"] is False
    assert state["probes"][0][2:] == ("gpt-6.1-sol", "high")
    assert len(state["archives"]) == 1


@pytest.mark.parametrize("target", ["auth", "runtime", "tracked", "existing", "ancestor"])
def test_readiness_cannot_modify_authentication_runtime_or_tracked_source(admitted, target):
    root, auth, runtime, plan_path, _, state = admitted
    output = {
        "auth": auth / "new-evidence",
        "runtime": runtime / "new-evidence",
        "tracked": root / "artifacts/new-evidence",
        "existing": root,
        "ancestor": root.parent,
    }[target]
    marker = auth / "owner-data"
    marker.write_text("keep", encoding="utf-8")
    existed = output.exists()
    with pytest.raises(ValueError):
        command.run(plan_path, output)
    assert output.exists() is existed and marker.read_text(encoding="utf-8") == "keep"
    assert not state["archives"] and not state["probes"]


def test_readiness_refuses_a_legacy_provider_before_creating_evidence(admitted):
    root, _, _, plan_path, plan, state = admitted
    plan["provider"] = {"base_url": "http://127.0.0.1:1234", "authentication": "none"}
    output = root / ".venv/readiness"
    with pytest.raises(ValueError, match="official CLI"):
        command.run(plan_path, output)
    assert not output.exists() and not state["probes"]


def test_source_drift_invalidates_an_otherwise_eligible_metadata_check(admitted):
    root, _, _, plan_path, _, state = admitted
    state["drift"] = True
    report = command.run(plan_path, root / ".venv/readiness")
    assert report["status"] == "harness_error" and report["eligible"] is False
    assert report["error_type"] == "SourceChanged"


@pytest.mark.parametrize("strict", [False, True])
def test_cli_forwards_profile_policy_to_probe(admitted, strict):
    root, _, _, plan, _, state = admitted
    flags = ["--require-clean-profile"] if strict else []
    assert command.main(["--plan", str(plan), "--output", str(root / ".venv/check"), *flags]) == 0
    assert state["require_clean_profile"] is strict


def test_cli_reports_setup_failure_without_native_error_text(monkeypatch, capsys):
    def fail(*_, **kwargs):
        raise ValueError("private-error-payload-canary")

    monkeypatch.setattr(command, "run", fail)
    assert command.main(["--plan", "input.json", "--output", "new-output"]) == 2
    value = capsys.readouterr().out
    assert "private-error-payload-canary" not in value
    assert json.loads(value)["error_type"] == "ValueError"


@pytest.mark.parametrize(("status", "exit_code"), [("eligible", 0), ("ineligible", 1), ("harness_error", 2)])
def test_cli_exit_distinguishes_metadata_rejection_from_harness_failure(monkeypatch, capsys, status, exit_code):
    monkeypatch.setattr(
        command, "run", lambda *_, **kwargs: {"status": status, "eligible": status == "eligible", "model_inferences": 0}
    )
    assert command.main(["--plan", "input.json", "--output", "new-output"]) == exit_code
    assert json.loads(capsys.readouterr().out)["status"] == status


@pytest.mark.parametrize(("status", "exit_code"), [("eligible", 0), ("ineligible", 1), ("harness_error", 2)])
def test_summary_preserves_the_full_readiness_record(admitted, capsys, status, exit_code):
    root, _, _, plan_path, _, state = admitted
    state["status"] = status
    records = []
    for mode in ([], ["--summary"]):
        output = root / ".venv" / ("summarized" if mode else "default")
        assert command.main(["--plan", str(plan_path), "--output", str(output), *mode]) == exit_code
        console = json.loads(capsys.readouterr().out)
        stored = (output / "readiness.json").read_bytes()
        records.append(stored)
        if mode:
            assert console == {
                "status": status,
                "eligible": status == "eligible",
                "model_inferences": 0,
                "whole_model_trial_boundary_qualified": False,
            }
        else:
            assert console == json.loads(stored)
    assert records[0] == records[1]
    assert len(state["probes"]) == len(state["archives"]) == 2


@pytest.mark.skipif(sys.platform != "win32", reason="Windows API binding")
def test_worker_probe_matches_pinned_sdk(monkeypatch):
    import ctypes
    from types import SimpleNamespace
    from unittest.mock import Mock

    query = Mock(return_value=False)
    loader = Mock(return_value=SimpleNamespace(IsApiSetImplemented=query))
    monkeypatch.setattr(ctypes, "WinDLL", loader)
    assert command._process_container_present() is False
    loader.assert_called_once_with("kernelbase.dll", winmode=0x800)
    query.assert_called_once_with(b"api-win-appmodel-processmodel~securityenvironment")
    assert query.argtypes == [ctypes.c_char_p]
    assert query.restype is ctypes.c_bool


@pytest.mark.parametrize("populated", [False, True, None])
@pytest.mark.parametrize("available", [True, False, None])
def test_worker_screen_reports_both_prerequisites(monkeypatch, capsys, populated, available):
    def probe():
        if available is None:
            raise OSError("private-path-canary")
        return available

    monkeypatch.setattr(command, "shared_skills_populated", lambda: populated)
    monkeypatch.setattr(command, "_process_container_present", probe)
    monkeypatch.setattr(command, "run", lambda *a, **kw: pytest.fail("unexpected plan or account access"))
    code = command.main(["--check-worker"])
    expected = 2 if None in (populated, available) else int(populated or not available)
    assert code == expected
    assert json.loads(capsys.readouterr().out) == {
        "schema_version": 1,
        "scope": "windows_worker_prerequisites",
        "status": ["clear", "ineligible", "harness_error"][expected],
        "checks": {
            "shared_skills": {False: "clear", True: "ineligible", None: "harness_error"}[populated],
            "process_container_api": {True: "clear", False: "ineligible", None: "harness_error"}[available],
        },
        "eligible": False,
        "model_inferences": 0,
    }


@pytest.mark.parametrize(
    "args", [["--plan", "input"], ["--check-shared-skills"], ["--output", "result"], ["--require-clean-profile"]]
)
def test_worker_screen_rejects_mixed_modes(args):
    with pytest.raises(SystemExit) as exc:
        command.main(["--check-worker", *args])
    assert exc.value.code == 2
