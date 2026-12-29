from __future__ import annotations

import copy
import hashlib
import json
import runpy
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

METHOD = Path(__file__).resolve().parents[1] / "benchmarks/component-controls/frontend"


@pytest.fixture
def evidence(tmp_path):
    namespace = runpy.run_path(str(METHOD / "prepare.py"))
    _, bindings = namespace["modules"]()
    result = json.loads((METHOD / "result.json").read_text(encoding="utf-8"))
    shutil.copytree(METHOD / "native", tmp_path / "native")
    for name in ("contract.json", "package.json", "package-lock.json"):
        shutil.copyfile(METHOD / name, tmp_path / name)
    return namespace["validate_result"], copy.deepcopy(result), bindings, tmp_path


def test_recorded_frontend_evidence_is_bound_to_current_sources(evidence):
    validate, result, bindings, root = evidence
    assert validate(result, bindings, root) == []


@pytest.mark.parametrize("change", ["oracle", "summary", "agent_claim", "compiler_exit", "compiler_log"])
def test_stale_or_inflated_frontend_evidence_is_rejected(evidence, change):
    validate, result, bindings, root = evidence
    if change == "oracle":
        bindings["benchmarks/component-controls/frontend/contract.json"] = "0" * 64
    elif change == "summary":
        result["arms"]["locked"]["passed"] = 8
    elif change == "agent_claim":
        result["agent_performance_claim"] = True
    elif change == "compiler_exit":
        result["arms"]["locked"]["typecheck_exit_code"] = 0
    else:
        (root / "native/maintained-compile.log").write_text("unrecorded compiler failure", encoding="utf-8")
    assert validate(result, bindings, root)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("exit_code", 1),
        ("exit_code", False),
        ("active_processes_after_cleanup", 1),
        ("active_processes_after_cleanup", False),
        ("termination_reason", "timeout"),
        ("windows_job", False),
        ("kill_on_close", False),
        ("real_interpreter_gated_before_site", False),
        (None, None),
    ],
)
def test_strict_options_require_a_real_clean_process_even_after_rehash(evidence, field, value):
    validate, result, bindings, root = evidence
    path = root / "native/maintained-process.json"
    receipts = json.loads(path.read_bytes())
    if field is None:
        del receipts["strict-options"]
    else:
        receipts["strict-options"][field] = value
    path.write_text(json.dumps(receipts), encoding="utf-8")
    result["arms"]["maintained"]["process_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    assert "maintained: invalid process or cleanup evidence" in validate(result, bindings, root)


@pytest.mark.parametrize("change", ["duplicate", "numeric", "bad_row", "unknown", "wrong_kind", "not_list"])
def test_live_and_recorded_observations_require_one_boolean_for_each_contract(evidence, change):
    validate, result, bindings, root = evidence
    path = root / "native/maintained-controls.json"
    data = json.loads(path.read_bytes())
    rows = data["results"]
    if change == "duplicate":
        rows.append(rows[0])
    elif change == "numeric":
        rows[0]["passed"] = 1
    elif change == "bad_row":
        rows[0] = None
    elif change == "unknown":
        rows[0]["id"] = "other"
    elif change == "wrong_kind":
        data["measurement_kind"] = "model"
    else:
        data["results"] = {}
    check = runpy.run_path(str(METHOD / "prepare.py"))["outcomes"]
    assert check(data, set(result["arms"]["maintained"]["results"])) is None
    path.write_text(json.dumps(data), encoding="utf-8")
    result["arms"]["maintained"]["controls_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    assert any("every declared contract" in error for error in validate(result, bindings, root))


def test_numeric_summary_must_not_stand_in_for_a_boolean(evidence):
    validate, result, bindings, root = evidence
    result["arms"]["maintained"]["results"]["sort-purity"] = 1
    assert "maintained: summary differs from native observations" in validate(result, bindings, root)


def test_repeated_contract_cannot_replace_an_omitted_failure(evidence):
    validate, result, bindings, root = evidence
    path = root / "native/locked-controls.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["results"][0] = data["results"][2]
    path.write_text(json.dumps(data), encoding="utf-8")
    result["arms"]["locked"]["controls_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    assert any("every declared contract" in error for error in validate(result, bindings, root))


def test_unrecognized_arm_is_rejected_without_reading_outside_evidence(evidence):
    validate, result, bindings, root = evidence
    result["arms"]["../../outside"] = {}
    assert "Exactly three source-bound arms required" in validate(result, bindings, root)


def test_git_transport_preserves_native_npm_capture_bytes(tmp_path):
    repository = METHOD.parents[2]
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    shutil.copyfile(repository / ".gitattributes", tmp_path / ".gitattributes")
    for name in ("package.json", "package-lock.json"):
        relative = "benchmarks/component-controls/frontend/" + name
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        # Reproduce npm's Windows capture even when this test runs on Linux.
        captured = (METHOD / name).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        target.write_bytes(captured)
        subprocess.run(
            ["git", "-c", "core.longpaths=true", "-c", "core.autocrlf=true", "add", "--", relative],
            cwd=tmp_path,
            check=True,
            capture_output=True,
        )
        committed = subprocess.run(
            ["git", "-c", "core.longpaths=true", "show", ":" + relative],
            cwd=tmp_path,
            check=True,
            capture_output=True,
        ).stdout
        assert committed == captured, f"Git altered the frozen npm capture: {name}"


@pytest.mark.parametrize(
    "field",
    ["node_version", "npm_version", "direct_versions", "locked_packages", "lockfile_sha256", "known_advisories"],
)
def test_environment_must_match_captured_toolchain(evidence, field):
    validate, result, bindings, root = evidence
    del result["environment"][field]
    assert validate(result, bindings, root)


def test_locked_resolution_must_match_declared_version_even_after_rebinding(evidence):
    validate, result, bindings, root = evidence
    path = root / "package-lock.json"
    lock = json.loads(path.read_bytes())
    lock["packages"]["node_modules/react"]["version"] = "0.0.0"
    path.write_bytes(json.dumps(lock).encode())
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    result["environment"]["lockfile_sha256"] = digest
    key = "benchmarks/component-controls/frontend/package-lock.json"
    bindings[key] = result["input_sha256"][key] = digest
    assert validate(result, bindings, root)


def test_audit_cannot_silently_change(evidence):
    validate, result, bindings, root = evidence
    path = root / "native/npm-audit.json"
    audit = json.loads(path.read_bytes())
    audit["metadata"]["vulnerabilities"]["total"] = 1
    path.write_bytes(json.dumps(audit).encode())
    assert validate(result, bindings, root)


@pytest.mark.parametrize("fault", ["absent", "missing", "extra", "duplicated", "renamed", "untyped", "cleanup"])
def test_lifecycle_needs_every_check_and_a_completed_process(evidence, fault):
    validate, result, bindings, root = evidence
    if fault == "cleanup":
        path = root / "native/maintained-process.json"
        receipts = json.loads(path.read_bytes())
        receipts["lifecycle"]["active_processes_after_cleanup"] = 1
        path.write_bytes(json.dumps(receipts).encode())
        result["arms"]["maintained"]["process_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    else:
        path = root / "native/lifecycle.json"
        observed = json.loads(path.read_bytes())
        labels = observed["assertions"]
        if fault == "absent":
            del observed["assertions"]
        elif fault == "missing":
            labels.pop()
        elif fault == "extra":
            labels.append("unknown")
        elif fault == "duplicated":
            labels[-1] = labels[0]
        elif fault == "renamed":
            labels[0] = "unknown"
        else:
            observed["passed"] = 1
        path.write_bytes(json.dumps(observed).encode())
        result["lifecycle_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    assert validate(result, bindings, root)


def test_workspace_requires_both_dependency_inputs(tmp_path):
    main = runpy.run_path(str(METHOD / "prepare.py"))["main"]
    shutil.copyfile(METHOD / "package-lock.json", tmp_path / "package-lock.json")
    (tmp_path / "package.json").write_bytes(b"{}")
    workspace = tmp_path / "controls"
    with pytest.raises(SystemExit, match="package.json"):
        main(["--workspace", str(workspace)])
    assert not workspace.exists()


def test_frontend_ci_provisions_the_recorded_node_and_npm():
    workflow = METHOD.parents[2] / ".github/workflows/offline-validation.yml"
    steps = yaml.safe_load(workflow.read_bytes())["jobs"]["frontend-controls"]["steps"]
    manifest = json.loads((METHOD / "package.json").read_bytes())
    (setup,) = [step for step in steps if step.get("uses", "").startswith("actions/setup-node@")]
    assert setup["with"]["node-version"] == manifest["engines"]["node"]
    (install,) = [
        line.split()
        for step in steps
        for line in step.get("run", "").splitlines()
        if line.strip().startswith("npm install ")
    ]
    assert manifest["packageManager"] in install
    assert "--ignore-scripts" in install


@pytest.mark.parametrize("name", ["native/npm-audit.json", "package.json", "package-lock.json"])
def test_missing_dependency_capture_reports_a_validation_error(evidence, name):
    validate, result, bindings, root = evidence
    (root / name).unlink()
    assert "Incomplete or invalid frontend dependency evidence" in validate(result, bindings, root)
