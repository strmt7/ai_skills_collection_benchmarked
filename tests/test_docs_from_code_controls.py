"""Check that extractor controls reject incomplete or duplicated evidence."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import isolated_python
import pytest


@pytest.fixture(scope="module")
def controls():
    path = Path(__file__).resolve().parents[1] / "benchmarks/dependency-regressions/docs_from_code_controls.py"
    spec = importlib.util.spec_from_file_location("docs_from_code_controls", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_signature_requires_parameter_kinds_defaults_and_return_type(controls):
    assert controls.signature_matches(
        'def sample(name: str = "x", /, count: int = 1, *args: str, flag: bool = False, **kwargs: int) -> str'
    )
    assert not controls.signature_matches("def sample(name: str, count: int, flag: bool) -> str")
    assert not controls.signature_matches("def sample(")


def test_duplicate_routes_do_not_satisfy_the_control(controls):
    result = {
        "cases": {
            "flask": {"routes": [{"method": "GET", "path": "/users"}] * 2 + [{"method": "POST", "path": "/users"}]},
            "false_decorator": {"routes": []},
            "fastapi_mount": {"routes": [{"method": "GET", "path": "/api/v1/users"}]},
            "invalid_source": {"exit_code": 1, "output_exists": False},
            "signature": {
                "signature": 'def sample(name: str = "x", /, count: int = 1, *args: str, flag: bool = False, **kwargs: int) -> str'
            },
        }
    }
    assessments = controls.assess(result)
    assert assessments["flask_routes"] is False
    assert all(value for name, value in assessments.items() if name != "flask_routes")


@pytest.fixture
def invocation():
    cases = {
        name: {"exit_code": 0, "output_exists": True, "routes": [], "signature": ""}
        for name in ("flask", "fastapi_mount", "false_decorator", "invalid_source", "signature")
    }
    cases["false_decorator"]["routes"] = [{"method": "GET", "path": "/not-http"}]
    cases["signature"]["signature"] = "def sample(name: str)"
    return {
        "status": "completed",
        "cleanup_verified": True,
        "isolation_checks": {"passed": True},
        "candidate_response": {
            "result": {
                "uid": 65534,
                "platform": "linux",
                "provider_calls": 0,
                "temporary_directory_removed": True,
                "cases": cases,
            }
        },
    }


@pytest.mark.parametrize(
    ("issue", "reason"),
    [
        ("setup", "invocation"),
        ("status", "invocation"),
        ("signal", "cases"),
        ("cleanup", "cleanup"),
        ("checks", "isolation"),
        ("result", "fixture"),
        ("provider", "fixture"),
        ("crash", "cases"),
        ("missing", "cases"),
        ("route", "cases"),
    ],
)
def test_incomplete_control_keeps_safe_diagnostics(controls, invocation, tmp_path, monkeypatch, capsys, issue, reason):
    result = invocation["candidate_response"]["result"]
    if issue == "setup":
        invocation.clear()
        invocation.update(status="infrastructure_error", cleanup_verified=True)
    elif issue == "signal":
        result["cases"]["invalid_source"]["exit_code"] = -9
    elif issue == "status":
        invocation["status"] = "private diagnostic"
    elif issue == "cleanup":
        invocation["cleanup_verified"] = "yes"
    elif issue == "checks":
        invocation["isolation_checks"]["passed"] = False
    elif issue == "result":
        invocation["candidate_response"]["result"] = []
    elif issue == "provider":
        result["provider_calls"] = False
    elif issue == "crash":
        result["cases"]["flask"]["exit_code"] = 1
    elif issue == "missing":
        del result["cases"]["signature"]
    else:
        result["cases"]["flask"]["routes"] = [{"path": "/users"}]
    invocation.update(stderr="private diagnostic", detail="private diagnostic", cleanup_error="private diagnostic")
    monkeypatch.setattr(isolated_python, "run_isolated", lambda *a, **k: invocation)
    output = tmp_path / "receipt.json"
    assert controls.main(["--output", str(output)]) == 1
    raw = output.read_text(encoding="utf-8")
    receipt = json.loads(raw)
    assert receipt["failure"]["reason"] == reason
    if issue == "setup":
        assert receipt["failure"]["status"] == "infrastructure_error"
        assert receipt["failure"]["container_created"] is False
        assert receipt["failure"]["inspection_complete"] is False
        assert receipt["failure"]["cleanup_verified"] is True
    assert receipt["failure"]["setup_complete"] is False
    assert receipt["reproduced_all_five_defects"] is False
    assert "desired_behavior_passed" not in receipt and "invocation" not in receipt
    assert "private diagnostic" not in raw + capsys.readouterr().out
    with pytest.raises(ValueError, match="already exists"):
        controls.main(["--output", str(output)])
    assert raw == output.read_text(encoding="utf-8")


@pytest.mark.parametrize("corrected", [True, False])
def test_control_preserves_verdict_and_rejects_changed_behavior(controls, invocation, tmp_path, monkeypatch, corrected):
    if corrected:
        invocation["candidate_response"]["result"]["cases"]["false_decorator"]["routes"] = []
    monkeypatch.setattr(isolated_python, "run_isolated", lambda *a, **k: invocation)
    output = tmp_path / "receipt.json"
    assert controls.main(["--output", str(output)]) == int(corrected)
    receipt = json.loads(output.read_text(encoding="utf-8"))
    assert receipt["desired_behavior_passed"]["false_decorator"] is corrected
    assert receipt["reproduced_all_five_defects"] is not corrected
    assert "failure" not in receipt
