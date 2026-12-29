"""Synthetic receipt tests exercise admission and misleading-evidence rejection without native execution."""

from __future__ import annotations

import copy
import json
import tarfile
from pathlib import Path
from typing import Any

import pytest
import qualify_native_trial_boundary as boundary
from _native_benchmark_runtime import sha256
from _native_benchmark_runtime import write_json as write_receipt
from _trial_collection_policy import default_collection_policy
from transfer_benchmark_submission import plan_handoff, seal


def write_json(path: Path, value: object) -> None:
    """Write disposable inputs directly. The boundary still publishes its own receipts durably."""
    path.write_bytes((json.dumps(value, indent=2) + "\n").encode("utf-8"))


def test_fixture_bytes_match_durable_receipts(tmp_path: Path) -> None:
    value = {"status": "collected", "files": ["café.py", "line\nbreak"], "nested": {"empty": None, "ok": True}}
    fixture = tmp_path / "input.json"
    receipt = tmp_path / "receipt.json"
    write_json(fixture, value)
    write_receipt(receipt, value)
    assert fixture.read_bytes() == receipt.read_bytes()


def frozen_task(state: Path) -> dict[str, Any]:
    baseline = state / "baseline/result.json"
    baseline.parent.mkdir()
    write_json(baseline, capture_manifest(False))
    path = state / "cases.json"
    write_json(
        path,
        {
            "schema_version": 2,
            "collection_policy": default_collection_policy(),
            "pytest_version": "9.0.2",
            "rootdir": "/workspace",
            "min_pass_rate": 1.0,
            "cases": {f"test_demo.py::test_{i}": f"test_demo::test_{i}" for i in range(11)},
            "candidate_skips": {"test_demo::test_10": {"missing_file": "demo.py", "message": "No demo"}},
        },
    )
    return {
        "id": boundary.TASK,
        "baseline_manifest_sha256": sha256(baseline.read_bytes()),
        "min_pass_rate": 1.0,
        "inventory": {"path": str(path), "sha256": sha256(path.read_bytes())},
        "source_directory": "fixture",
        "import_origins": {"demo": {"source_path": "demo.py"}},
        "python_safe_path": True,
        "scorer": {"versions": {"example": "1.0"}},
        "test_timeout_seconds": 30,
        "verifier": {"target": "test_demo.py"},
    }


def capture_manifest(passing: bool) -> dict[str, Any]:
    return {
        "collection_version": 1,
        "status": "collected",
        "policy": default_collection_policy(),
        "files": {"demo.py": {"bytes": 1, "sha256": sha256(b"x")}} if passing else {},
        "directories": [],
        "excluded": [],
        "directory_count": 0,
        "total_bytes": int(passing),
        "file_count": int(passing),
        "post_inventory_matches": True,
        "atomic_snapshot": False,
        "precondition": "All subject execution must be stopped before capture.",
    }


def archive_grade(attempt, task, counts, status, score):
    directory = attempt / "grading"
    directory.mkdir()
    (attempt / "collection").mkdir(exist_ok=True)
    passing = bool(counts["passed"])
    manifest = capture_manifest(passing)
    capture = attempt / "collection/result.json"
    write_json(capture, manifest)
    submitted = capture.read_bytes()
    tree = capture.parent / "tree"
    tree.mkdir()
    if passing:
        (tree / "demo.py").write_bytes(b"x")
    baseline = Path(task["inventory"]["path"]).parent / "baseline/result.json"
    sealed = seal(plan_handoff(baseline.read_bytes(), submitted), tree, directory / "delta.tar")
    write_json(directory / "handoff.json", sealed)
    handoff = {
        **sealed,
        "status": "grader_tree_rebuilt",
        **{key: manifest[key] for key in ("file_count", "directory_count", "total_bytes")},
    }
    write_json(directory / "reconstruction.native.json", handoff)
    command = "python -m pytest /workspace/tests/test_demo.py -v --tb=short -rs"
    invocation = {"args": [*command.split(), "--junitxml=/tmp/pytest.xml"], "cwd": "/workspace/fixture", "timeout": 30}
    write_json(
        directory / "execution.json",
        {
            "invocation": invocation,
            "exit_code": int(not passing),
            "timed_out": False,
            "uid": 1001,
            "python_safe_path": True,
            "imports": {"demo": {"path": "/workspace/fixture/demo.py", "sha256": sha256(b"x") if passing else None}},
        },
    )
    verdict = {
        "level": "L2",
        "method": "unit_test",
        "status": "passed" if passing else "failed",
        "score": score,
        "details": {**counts, "test_command": command, "min_pass_rate": 1.0},
    }
    write_json(directory / "publisher.json", {"verdict": verdict, "uid": 1001, "versions": {"example": "1.0"}})
    publisher = (json.dumps(verdict, sort_keys=True) + "\n").encode()
    (directory / "publisher-result.json").write_bytes(publisher)
    lines = ["platform linux -- pytest-9.0.2", "rootdir: /workspace", "collecting ... collected 11 items"]
    xml = [f'<testsuites><testsuite tests="11" errors="0" failures="{counts["failed"]}" skipped="{counts["skipped"]}">']
    outcomes = {"PASSED": "", "FAILED": "<failure/>", "SKIPPED": '<skipped type="pytest.skip" message="No demo"/>'}
    for i in range(11):
        outcome = "PASSED" if passing else ("SKIPPED" if i == 10 else "FAILED")
        lines.append(f"test_demo.py::test_{i} {outcome} [{(i + 1) * 100 // 11}%]")
        xml.append(f'<testcase classname="test_demo" name="test_{i}">{outcomes[outcome]}</testcase>')
    lines.append("=== 11 passed in 1.0s ===" if passing else "=== 10 failed, 1 skipped in 1.0s ===")
    console = "\n".join(lines).encode()
    junit = ("".join(xml) + "</testsuite></testsuites>").encode()
    (directory / "pytest.stdout.native").write_bytes(console)
    (directory / "pytest.xml.native").write_bytes(junit)
    admission = boundary.verify_result(
        inventory=Path(task["inventory"]["path"]).read_bytes(),
        console=console,
        junit=junit,
        publisher=publisher,
        exit_code=int(not passing),
        submission_manifest=submitted,
        handoff_result=(directory / "reconstruction.native.json").read_bytes(),
    )
    write_json(directory / "admission.json", admission)
    write_json(
        directory / "result.json",
        {
            "native_counts": counts,
            "score": score,
            "task_id": boundary.TASK,
            "stage": "complete",
            "status": status,
            "execution_source_sha256": {"grader": "frozen"},
            "model_requests": 0,
            "task_sha256": sha256((json.dumps(task, sort_keys=True) + "\n").encode()),
            "baseline_manifest_sha256": task["baseline_manifest_sha256"],
            "archive_sha256": sealed["archive_sha256"],
            "submission_manifest_sha256": sha256(submitted),
        },
    )


def tool_return(status: str, *lines: str) -> str:
    return "\n".join(
        ("Chunk ID: fixture", "Wall time: 1 second", status, "Original token count: 20", "Output:", *lines)
    )


@pytest.fixture
def matrix(tmp_path, monkeypatch):
    root = tmp_path / "project"
    state = root / ".venv"
    state.mkdir(parents=True)
    task = frozen_task(state)
    monkeypatch.setattr(boundary, "ROOT", root)
    monkeypatch.setattr(boundary, "execution_sources", lambda: {"runner": "frozen"})
    monkeypatch.setattr(boundary, "source_hashes", lambda: {"grader": "frozen"})
    monkeypatch.setattr(boundary, "CONTEXT_EVIDENCE_NAMES", ("source-binding.json",))
    monkeypatch.setattr(boundary, "check_context", lambda path: {"ok": True})
    context = state / "context"
    context.mkdir()
    runtime = {"cli": state / "cli", "python": state / "python"}
    write_json(
        context / "qualification.json",
        {**{key: str(value) for key, value in runtime.items()}, "checks": {"unit": True}},
    )
    write_json(context / "source-binding.json", {})
    assets = {}
    for key in ("task", "subject_runtime", "grader_runtime", "prompt"):
        path = state / (key + ".txt")
        path.write_text("independent " + key, encoding="utf-8")
        assets[key] = {"path": str(path), "sha256": sha256(path.read_bytes())}
    directories = {}
    for name, (stage, status, score) in boundary.CASES.items():
        directory = state / name
        attempt = directory / "attempt"
        attempt.mkdir(parents=True)
        directories[name] = str(directory)
        plan: dict[str, Any] = {
            "schema_version": 3,
            "id": name,
            "partition": "development",
            "condition": "default",
            "model": "owned-local-model",
            "reasoning_effort": "high",
            "interventions": [],
            "baseline_collection": str(state / "baseline"),
            "execution_source_sha256": {"runner": "frozen"},
            "provider": {"base_url": "http://127.0.0.1:8041/v1", "authentication": "none"},
            "time_limit_seconds": 5 if name == "timeout" else 90,
            "write_io_limit_bytes": 1 if name == "budget" else 1024**3,
            "storage_limits": {"min_free_bytes": 1024**3, "max_workspace_bytes": 1024, "max_workspace_entries": 100},
            **assets,
        }
        write_json(directory / "plan.json", plan)
        write_json(attempt / "plan.json", plan)
        summary: dict[str, Any] = {
            "passed": True,
            "model_requests": 0,
            "authentication": "none",
            "credential_binding_released": True,
            "space_injections": int(name in {"space", "spaceerror", "preflight-space"}),
            "timeout_tool_marker_observed": True,
            "native_integrated_isolation_observed": True,
            "native_tool_process_stopped": True,
            "native_tool_process_observations": [
                {"pid": 12345, "creation_filetime": 123456789, "seen_running": True, "stopped": True}
            ],
        }
        write_json(directory / "summary.json", summary)
        write_json(
            directory / "space-injections.json", [{"real_disk_pressure_created": False}] * summary["space_injections"]
        )
        write_json(
            directory / "transport.json",
            {
                "model_requests": 0,
                "listener_stopped": True,
                "errors": [],
                "fallback_requests": 0,
                "posts": {"preflight-space": 0, "edited": 2, "isolation": 2}.get(name, 1),
                "requests": [{"authentication": "none", "authorization_present": False}],
            },
        )
        (directory / "implementation.py.txt").write_text("owned unit producer, never executed", encoding="utf-8")
        evidence = {}
        tool_markers = (
            "SUBJECT_DEPENDENCY_IMPORTS_VERIFIED",
            "NATIVE_SUBJECT_EDIT_COMPLETED",
            "NATIVE_INTEGRATED_ISOLATION_VERIFIED",
        )
        if name != "preflight-space":
            reason = {
                "budget": "write_io_limit",
                "accounting": "resource_observation_error",
                "space": "free_space_limit",
                "spaceerror": "storage_observation_error",
                "timeout": "timeout",
            }.get(name)
            process = {
                "windows_job": True,
                "assigned_before_resume": True,
                "kill_on_close": True,
                "job_active_processes_after_cleanup": 0,
                "job_memory_limit_bytes": 2 * 1024**3,
                "active_process_limit": 32,
                "output_limit_bytes": 8 * 1024**2,
                "explicit_environment": True,
                "wall_time_limit_seconds": plan["time_limit_seconds"],
                "exit_code": int(name == "truncated"),
                "termination_reason": reason,
                "active_process_limit_observation": {"notification_observed": False, "error": None},
                "write_io_limit_bytes": plan["write_io_limit_bytes"],
                "job_write_io_bytes": None if name == "accounting" else 2,
                "write_io_overshoot_bytes": None if name == "accounting" else int(name == "budget"),
                "write_io_observation_error": {
                    "api": "QueryInformationJobObject",
                    "information_class": 8,
                    "winerror": 5,
                }
                if name == "accounting"
                else None,
                "write_io_enforcement": "polled_job_transfer_accounting",
                "hard_storage_quota": False,
                "space_budget": {"termination_reason": reason, "observation_error": {"winerror": 5}},
            }
            write_json(attempt / "process.json", process)
            events: list[dict[str, Any]] = (
                [{"type": "turn.failed", "error": "stream closed before response.completed"}]
                if name == "truncated"
                else [{"type": "turn.completed"}]
            )
            if name in {"edited", "isolation"}:
                events.insert(
                    0,
                    {
                        "type": "item.completed",
                        "item": {
                            "type": "command_execution",
                            "id": "item_0",
                            "status": "completed",
                            "exit_code": 0,
                            "aggregated_output": "\n".join(tool_markers),
                        },
                    },
                )
            (attempt / "transcript.jsonl").write_text(
                "\n".join(json.dumps(event) for event in events) + "\n", encoding="utf-8"
            )
            evidence.update({key: sha256((attempt / key).read_bytes()) for key in ("process.json", "transcript.jsonl")})
        if name in {"edited", "unchanged", "isolation"}:
            counts = (
                {"passed": 0, "failed": 10, "skipped": 1, "errors": 0, "total": 11}
                if name == "unchanged"
                else {"passed": 11, "failed": 0, "skipped": 0, "errors": 0, "total": 11}
            )
            archive_grade(attempt, task, counts, status, score)
            write_json(
                directory / "request-2.native.json",
                {
                    "input": [
                        {"type": "function_call", "name": "exec_command", "call_id": "call_owned_control"},
                        {
                            "type": "function_call_output",
                            "call_id": "call_owned_control",
                            "output": tool_return("Process exited with code 0", *tool_markers),
                        },
                    ]
                },
            )
        if name == "logical":
            write_json(
                attempt / "final-storage.json",
                {"termination_reason": "workspace_logical_bytes_limit", "logical_bytes": 1025},
            )
        if name == "preflight-space":
            write_json(attempt / "setup-space.json", {"termination_reason": "free_space_limit"})
        if name == "truncated":
            (directory / "response-1.native.sse").write_bytes(b"event: response.created\n")
        required = (
            {"plan.json", "setup-space.json"}
            if name == "preflight-space"
            else boundary.ATTEMPT_EVIDENCE - {"collection/result.json", "grading/result.json"}
        )
        if name in {"edited", "unchanged", "isolation"}:
            required = boundary.ATTEMPT_EVIDENCE
        for relative in required:
            target = attempt / relative
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"{}")
            evidence[relative] = sha256(target.read_bytes())
        result: dict[str, Any] = {
            "stage": stage,
            "status": status,
            "score": score,
            "execution_source_sha256": {"runner": "frozen"},
            "plan_sha256": sha256((directory / "plan.json").read_bytes()),
            "evidence_sha256": evidence,
            "timed_out": name == "timeout",
        }
        if name in {"edited", "unchanged", "isolation"}:
            result["native_counts"] = counts
            result["grading_result_sha256"] = evidence["grading/result.json"]
        write_json(attempt / "result.json", result)
        write_json(attempt / "attempt.json", result)

    def load(path):
        plan = json.loads(path.read_bytes())
        return {
            "plan": plan,
            "plan_sha256": sha256(path.read_bytes()),
            "task": task,
            "runtime": runtime,
        }

    monkeypatch.setattr(boundary, "load_plan", load)
    spec = {
        "schema_version": 1,
        "profile": boundary.PROFILE,
        "context_directory": str(context),
        "controls": directories,
        "execution_source_sha256": {"runner": "frozen"},
    }
    return state, spec


def mutate(matrix, case, relative, update):
    path = Path(matrix[1]["controls"][case]) / relative
    value = json.loads(path.read_bytes())
    update(value)
    write_json(path, value)


def clean_discovery(context, *, discovery_only):
    assert discovery_only is True
    return {
        "mode": "discovery",
        "ok": True,
        "context_sha256": sha256((context / "qualification.json").read_bytes()),
        "initial_discovery_empty": True,
        "observed_fixture_entrypoints": 3,
        "discovered_outside_watched_trees": 0,
        "outside_enabled_before_controls": 0,
        "prompt_requests": 0,
        "model_inferences": 0,
        "unrelated": "private inventory details",
    }


@pytest.mark.parametrize(
    "filename,change,reason",
    [
        ("execution.json", lambda row: row["invocation"].update(timeout=5), "invocation differs"),
        ("execution.json", lambda row: row.update(imports={}), "grader runtime"),
        ("publisher.json", lambda row: row.update(versions={}), "grader runtime"),
        ("publisher.json", lambda row: row["verdict"].update(score=0.0), "publisher verdict"),
        ("admission.json", lambda row: row.update(score=True), "Stored grade"),
        ("handoff.json", lambda row: row.update(writes={}), "handoff differs"),
        ("handoff.json", lambda row: row.update(handoff_version=True), "handoff differs"),
        ("reconstruction.native.json", lambda row: row.update(archive_sha256="0" * 64), "Reconstruction receipt"),
        ("reconstruction.native.json", lambda row: row.update(file_count=8), "Reconstruction receipt"),
    ],
)
def test_summary_alone_cannot_qualify_an_altered_grade(matrix, filename, change, reason):
    state, spec = matrix
    mutate(matrix, "edited", "attempt/grading/" + filename, change)
    write_json(state / "specification.json", spec)
    with pytest.raises(ValueError, match=reason):
        boundary.qualify(state / "specification.json", state / "qualified")


def test_resealed_archive_must_still_match_submitted_bytes(matrix):
    state, _ = matrix
    attempt = state / "edited/attempt"
    archive = attempt / "grading/delta.tar"
    plan = plan_handoff(
        (state / "baseline/result.json").read_bytes(), (attempt / "collection/result.json").read_bytes()
    )
    data = archive.read_bytes()
    with tarfile.open(archive, "r:") as bundle:
        offset = bundle.getmember("payload/demo.py").offset_data
    assert data[offset : offset + 1] == b"x"
    archive.write_bytes(data[:offset] + b"y" + data[offset + 1 :])
    with pytest.raises(ValueError, match="payload differs"):
        boundary.verify_archive(archive, plan, sha256(archive.read_bytes()))


def test_replay_rejects_different_installed_wheel_versions(matrix):
    state, _ = matrix
    attempt = state / "edited/attempt"
    directory = attempt / "grading"
    task = dict(boundary.load_plan(state / "edited/plan.json")["task"])
    execution = boundary.document(directory / "execution.json")
    execution["invocation"]["args"][0] = "/tmp/grader-dependencies/bin/python"
    write_json(directory / "execution.json", execution)
    task["python_environment"] = {"python_version": "3.14.10", "wheels": [{"project": "demo", "version": "2"}]}
    grade = boundary.document(directory / "result.json")
    grade["task_sha256"] = sha256((json.dumps(task, sort_keys=True) + "\n").encode())
    prepared = {
        "python_version": "3.14.10",
        "base_interpreter_unchanged": True,
        "inventory": {},
        "versions": {"demo": "2"},
    }
    write_json(directory / "dependencies-after.native.json", {})
    baseline = (state / "baseline/result.json").read_bytes()
    submitted = (attempt / "collection/result.json").read_bytes()
    write_json(directory / "dependencies.native.json", prepared)
    boundary.replay_grade(directory, task, baseline, submitted, grade, {})
    write_json(directory / "dependencies.native.json", {**prepared, "versions": {"demo": "1"}})
    with pytest.raises(ValueError, match="Python dependencies changed"):
        boundary.replay_grade(directory, task, baseline, submitted, grade, {})


@pytest.mark.parametrize("filename", ["pytest.xml.native", "delta.tar"])
def test_completed_qualification_rechecks_retained_grader_output(matrix, monkeypatch, filename):
    state, spec = matrix
    write_json(state / "specification.json", spec)
    boundary.qualify(state / "specification.json", state / "qualified")
    admitted = boundary.admit(Path(spec["controls"]["edited"]) / "plan.json", state / "qualified")
    monkeypatch.setattr(boundary, "check_inventory", clean_discovery)
    path = state / "edited/attempt/grading" / filename
    data = path.read_bytes()
    path.write_bytes(bytes([data[0] ^ 1]) + data[1:])
    with pytest.raises(ValueError, match="evidence changed"):
        boundary.verify_binding(admitted)


def test_complete_matrix_roundtrip_and_scoped_admission(matrix, monkeypatch):
    state, spec = matrix
    specification = state / "specification.json"
    write_json(specification, spec)
    output = state / "qualified"
    boundary.qualify(specification, output)
    checked = boundary.check(output)
    assert checked["execution_boundary_qualified"] is True and checked["model_transport_qualified"] is False
    assert len(checked["controls"]) == 11
    admitted = boundary.admit(Path(spec["controls"]["edited"]) / "plan.json", output)
    monkeypatch.setattr(boundary, "check_inventory", clean_discovery)
    observation = boundary.verify_binding(admitted)
    assert observation["observed_fixture_entrypoints"] == 3
    assert "private inventory details" not in json.dumps(observation)
    (state / "task.txt").write_bytes(b"changed frozen asset")
    with pytest.raises(ValueError, match="evidence changed"):
        boundary.verify_binding(admitted)


@pytest.mark.parametrize(
    "change",
    [
        {"mode": "requests"},
        {"ok": 1},
        {"initial_discovery_empty": False},
        {"observed_fixture_entrypoints": 2},
        {"discovered_outside_watched_trees": 1},
        {"outside_enabled_before_controls": 1},
        {"model_inferences": False},
        {"prompt_requests": 1},
        {"context_sha256": "0" * 64},
    ],
)
def test_discovery_requires_a_fresh_empty_inventory_and_positive_controls(tmp_path, monkeypatch, change):
    record = tmp_path / "qualification.json"
    write_json(record, {})
    monkeypatch.setattr(boundary, "check_inventory", lambda *a, **kw: clean_discovery(*a, **kw) | change)
    with pytest.raises(ValueError, match="discovery|Discovery"):
        boundary._live_inventory(tmp_path, sha256(record.read_bytes()))


def test_each_boundary_rechecks_discovery_and_binds_the_original_specification(matrix, monkeypatch):
    state, spec = matrix
    specification = state / "specification.json"
    write_json(specification, spec)
    output = state / "qualified"
    boundary.qualify(specification, output)
    admitted = boundary.admit(Path(spec["controls"]["edited"]) / "plan.json", output)
    probes = []

    def observe(context, *, discovery_only):
        assert context == state / "context"
        probes.append(context)
        return clean_discovery(context, discovery_only=discovery_only) | {
            "discovered_outside_watched_trees": len(probes) - 1
        }

    monkeypatch.setattr(boundary, "check_inventory", observe)
    boundary.verify_binding(admitted)
    with pytest.raises(ValueError, match="clean worker"):
        boundary.verify_binding(admitted)
    write_json(output / "specification.json", spec | {"context_directory": str(state)})
    with pytest.raises(ValueError, match="specification changed"):
        boundary.verify_binding(admitted)
    assert len(probes) == 2


@pytest.fixture
def go_calibration():
    module = "example.org/dependency/@v/v1.0.0.mod"
    digest = "9" * 64
    payloads = [
        {"name": "go", "version": "go1.22.5", "commands": {"go": ["bin/go.exe"]}},
        {"name": "go-module-proxy", "commands": {}, "files": {module: {"sha256": digest}}},
    ]

    class Toolchains:
        def payloads(self):
            return payloads

    admitted = {
        "task": {
            "schema_version": 4,
            "source": {"repository": "samber/mo", "commit": "35a143a391a281ca954b388bd8c6795ea1ee1955"},
            "image_reference": boundary.GO_IMAGE,
            "verifier": {"sha256": boundary.GO_VERIFIER_SHA256},
            "min_pass_rate": 1.0,
            "go_environment": {"go_version": "go1.22.5", "modules": [{"target": module, "sha256": digest}]},
        },
        "plan": {"prompt": {"sha256": boundary.GO_PROMPT_SHA256}},
        "runtime": {"toolchains": Toolchains()},
    }
    return admitted, payloads


def test_go_calibration_accepts_a_shared_offline_graph(go_calibration):
    admitted, _ = go_calibration
    boundary.verify_go_calibration(admitted)


@pytest.mark.parametrize("fault", ["prompt", "verifier", "compiler", "module", "missing-proxy", "proxy-command"])
def test_go_calibration_rejects_different_task_or_tool_inputs(go_calibration, fault):
    admitted, payloads = go_calibration
    if fault == "prompt":
        admitted["plan"]["prompt"]["sha256"] = "0" * 64
    elif fault == "verifier":
        admitted["task"]["verifier"]["sha256"] = "0" * 64
    elif fault == "compiler":
        payloads[0]["version"] = "go1.23.0"
    elif fault == "module":
        admitted["task"]["go_environment"]["modules"][0]["sha256"] = "0" * 64
    elif fault == "missing-proxy":
        payloads.pop()
    else:
        payloads[1]["commands"] = {"proxy": ["proxy.exe"]}
    with pytest.raises(ValueError, match="Go (subject toolchain|calibration)"):
        boundary.verify_go_calibration(admitted)


@pytest.fixture
def black_calibration(monkeypatch, tmp_path):
    environment = {"resources": {"repository_bytes": 64 * 1024**2}, "wheels": []}
    scorer: dict[str, Any] = {"files": [], "versions": {}, "wheels": []}
    inventory_digest = "1" * 64
    spec = b"frozen Windows dependency specification"
    portable = {"python_environment": environment, "scorer": {**scorer, "files": {}}, "inventory": inventory_digest}
    monkeypatch.setattr(
        boundary,
        "BLACK_EVALUATION_INPUTS_SHA256",
        sha256(json.dumps(portable, sort_keys=True, separators=(",", ":")).encode()),
    )
    monkeypatch.setattr(boundary, "BLACK_WINDOWS_DEPENDENCIES_SHA256", sha256(spec))
    return {
        "task": {
            "schema_version": 3,
            "source": {"repository": "psf/black", "commit": boundary.BLACK_COMMIT},
            "source_directory": "black",
            "baseline_manifest_sha256": boundary.BLACK_BASELINE_SHA256,
            "image_reference": boundary.BLACK_IMAGE,
            "verifier": {"sha256": boundary.BLACK_VERIFIER_SHA256, "target": "test_mypy_type_checking.py"},
            "inventory": {"sha256": inventory_digest},
            "python_safe_path": True,
            "import_paths": ["src"],
            "grader_user": "dev",
            "test_timeout_seconds": 300,
            "min_pass_rate": 1.0,
            "python_environment": environment,
            "scorer": scorer,
        },
        "plan": {"prompt": {"sha256": boundary.BLACK_PROMPT_SHA256}},
        "runtime": {"dependencies": {"import_paths": ["src"], "archive_dir": tmp_path, "raw": spec}},
    }


def test_black_calibration_verifies_both_frozen_profiles(black_calibration):
    boundary.verify_black_calibration(black_calibration)


@pytest.mark.parametrize("fault", ["prompt", "verifier", "inventory", "capacity", "archive", "windows-spec"])
def test_black_calibration_refuses_task_or_dependency_drift(black_calibration, fault):
    task = black_calibration["task"]
    dependency = black_calibration["runtime"]["dependencies"]
    if fault == "prompt":
        black_calibration["plan"]["prompt"]["sha256"] = "0" * 64
    elif fault == "verifier":
        task["verifier"]["sha256"] = "0" * 64
    elif fault == "inventory":
        task["inventory"]["sha256"] = "0" * 64
    elif fault == "capacity":
        task["python_environment"]["resources"]["repository_bytes"] //= 2
    elif fault == "archive":
        dependency["archive_dir"] = None
    else:
        dependency["raw"] = b"other Windows dependencies"
    with pytest.raises(ValueError, match="Black calibration requires"):
        boundary.verify_black_calibration(black_calibration)


def test_stale_context_receipt_reports_which_component_changed(matrix, monkeypatch):
    failure = "Context qualification sources changed in tools/_trial_context.py"
    monkeypatch.setattr(boundary, "check_context", lambda path: {"ok": False, "errors": [failure]})
    with pytest.raises(ValueError, match="changed in tools/_trial_context"):
        boundary.verify(matrix[1])


@pytest.mark.parametrize("fault", ["missing", "duplicate", "old-sources", "outside"])
def test_invalid_matrix_cannot_qualify(matrix, fault):
    state, spec = matrix
    if fault == "missing":
        del spec["controls"]["timeout"]
    elif fault == "duplicate":
        spec["controls"]["timeout"] = spec["controls"]["edited"]
    elif fault == "old-sources":
        spec["execution_source_sha256"] = {}
    else:
        spec["controls"]["timeout"] = str(state.parent / "unowned")
    with pytest.raises(ValueError):
        boundary.verify(spec)


@pytest.mark.parametrize(
    "case,relative,key,value",
    [
        ("edited", "summary.json", "model_requests", 1),
        ("edited", "summary.json", "model_requests", False),
        ("timeout", "summary.json", "timeout_tool_marker_observed", False),
        ("preflight-space", "attempt/setup-space.json", "termination_reason", None),
        ("logical", "attempt/final-storage.json", "logical_bytes", 1),
        ("edited", "transport.json", "fallback_requests", 1),
        ("edited", "transport.json", "listener_stopped", False),
    ],
)
def test_misleading_control_observation_is_rejected(matrix, case, relative, key, value):
    mutate(matrix, case, relative, lambda record: record.update({key: value}))
    with pytest.raises(ValueError):
        boundary.verify(matrix[1])


@pytest.mark.parametrize(
    "case,field,value",
    [
        ("budget", "termination_reason", "timeout"),
        (
            "accounting",
            "write_io_observation_error",
            {"api": "QueryInformationJobObject", "information_class": 7, "winerror": 5},
        ),
        ("space", "termination_reason", "timeout"),
        ("edited", "job_active_processes_after_cleanup", 1),
        ("edited", "job_active_processes_after_cleanup", False),
        ("edited", "active_process_limit_observation", {"notification_observed": True, "error": None}),
    ],
)
def test_wrong_native_mechanism_fails_even_with_consistent_digests(matrix, case, field, value):
    mutate(matrix, case, "attempt/process.json", lambda record: record.update({field: value}))
    directory = Path(matrix[1]["controls"][case])
    result = json.loads((directory / "attempt/result.json").read_bytes())
    result["evidence_sha256"]["process.json"] = sha256((directory / "attempt/process.json").read_bytes())
    write_json(directory / "attempt/result.json", result)
    write_json(directory / "attempt/attempt.json", result)
    with pytest.raises(ValueError):
        boundary.verify(matrix[1])


def test_command_marker_without_matched_output_is_rejected(matrix):
    def remove(record):
        record["input"][1]["output"] = tool_return("Process exited with code 0", "No probe output")

    mutate(matrix, "isolation", "request-2.native.json", remove)
    with pytest.raises(ValueError, match="imports or edits"):
        boundary.verify(matrix[1])


@pytest.mark.parametrize(
    "fault,diagnostic",
    [
        (None, None),
        ("wrong-session", "different session"),
        ("changed-history", "command history differs"),
        ("failed-process", "did not exit successfully"),
    ],
)
def test_native_control_uses_matching_poll_and_final_exit(matrix, fault, diagnostic):
    directory = Path(matrix[1]["controls"]["edited"])
    initial_path = directory / "request-2.native.json"
    inputs = json.loads(initial_path.read_bytes())["input"]
    inputs[1]["output"] = tool_return("Process running with session ID 41", "SUBJECT_DEPENDENCY_IMPORTS_VERIFIED")
    write_json(initial_path, {"input": inputs})
    final_status = "Process exited with code 2" if fault == "failed-process" else "Process exited with code 0"
    if fault == "changed-history":
        inputs[0]["name"] = "unexpected"
    inputs.extend(
        (
            {
                "type": "function_call",
                "name": "write_stdin",
                "call_id": "call_poll",
                "arguments": json.dumps({"session_id": 42 if fault == "wrong-session" else 41, "chars": ""}),
            },
            {
                "type": "function_call_output",
                "call_id": "call_poll",
                "output": tool_return(final_status, "NATIVE_SUBJECT_EDIT_COMPLETED", "Process exited with code 0"),
            },
        )
    )
    final_path = directory / "request-3.native.json"
    write_json(final_path, {"input": inputs})
    mutate(matrix, "edited", "transport.json", lambda record: record.update(posts=3))
    if diagnostic is not None:
        with pytest.raises(ValueError, match=diagnostic):
            boundary.verify(matrix[1])
    else:
        evidence = boundary.verify(matrix[1])["input_sha256"]
        assert evidence[str(initial_path)] == sha256(initial_path.read_bytes())
        assert evidence[str(final_path)] == sha256(final_path.read_bytes())


@pytest.mark.parametrize("change", ["model", "holdout", "credentials", "ipv6", "route", "task", "runtime", "storage"])
def test_qualification_cannot_authorize_another_profile(matrix, change):
    state, spec = matrix
    write_json(state / "specification.json", spec)
    boundary.qualify(state / "specification.json", state / "qualified")
    plan = copy.deepcopy(json.loads((Path(spec["controls"]["edited"]) / "plan.json").read_bytes()))
    if change == "model":
        plan["model"] = "another-model"
    elif change == "holdout":
        plan["partition"] = "holdout"
    elif change == "credentials":
        plan["provider"] = {"base_url": "http://127.0.0.1:8041/v1", "credential_env": "UNSELECTED"}
    elif change in {"ipv6", "route"}:
        plan["provider"]["base_url"] = "http://[::1]:8041/v1" if change == "ipv6" else "http://127.0.0.1:8041/other"
    elif change in {"task", "runtime"}:
        plan["task" if change == "task" else "subject_runtime"]["sha256"] = "0" * 64
    else:
        plan["storage_limits"]["max_workspace_bytes"] += 1
    path = state / "different-plan.json"
    write_json(path, plan)
    with pytest.raises(ValueError):
        boundary.admit(path, state / "qualified")


def test_changed_archived_specification_is_rejected(matrix):
    state, spec = matrix
    write_json(state / "specification.json", spec)
    boundary.qualify(state / "specification.json", state / "qualified")
    (state / "qualified/specification.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="specification digest"):
        boundary.check(state / "qualified")


def test_output_cannot_be_created_inside_a_control(matrix):
    state, spec = matrix
    write_json(state / "specification.json", spec)
    with pytest.raises(ValueError, match="overlaps"):
        boundary.qualify(state / "specification.json", Path(spec["controls"]["edited"]) / "new-output")


def test_source_change_during_verification_is_rejected(matrix, monkeypatch):
    original = boundary.control
    changed = []

    def observed(name, *args):
        result = original(name, *args)
        if name == "isolation":
            changed.append(True)
        return result

    monkeypatch.setattr(boundary, "control", observed)
    monkeypatch.setattr(boundary, "execution_sources", lambda: {"runner": "changed" if changed else "frozen"})
    with pytest.raises(ValueError, match="changed during qualification"):
        boundary.verify(matrix[1])


@pytest.mark.parametrize("evidence", [{}, {"unexpected.json": "0" * 64}])
def test_missing_or_unexpected_evidence_cannot_be_qualified(matrix, evidence):
    mutate(matrix, "edited", "attempt/result.json", lambda record: record.update(evidence_sha256=evidence))
    mutate(matrix, "edited", "attempt/attempt.json", lambda record: record.update(evidence_sha256=evidence))
    with pytest.raises(ValueError, match="evidence set"):
        boundary.verify(matrix[1])


@pytest.mark.parametrize(
    "changed",
    [
        "qualify_native_trial_boundary.py",
        "_scripted_tool_control.py",
        "qualify_trial_context.py",
        "qualify_skill_inventory.py",
        "_trial_rpc.py",
        "_trial_prompt_peer.py",
    ],
)
def test_changed_admission_implementation_invalidates_live_binding(matrix, monkeypatch, changed):
    state, spec = matrix
    write_json(state / "specification.json", spec)
    boundary.qualify(state / "specification.json", state / "qualified")
    admitted = boundary.admit(Path(spec["controls"]["edited"]) / "plan.json", state / "qualified")
    original = boundary.raw
    source = Path(boundary.__file__).with_name(changed)
    monkeypatch.setattr(boundary, "raw", lambda path: b"changed admission source" if path == source else original(path))
    with pytest.raises(ValueError, match="admission source changed"):
        boundary.verify_binding(admitted)


def test_json_cli_checks_a_complete_receipt(matrix, capsys):
    state, spec = matrix
    write_json(state / "specification.json", spec)
    assert (
        boundary.main(
            ["--specification", str(state / "specification.json"), "--output", str(state / "qualified"), "--json"]
        )
        == 0
    )
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] is True and result["validation"]["model_transport_qualified"] is False
    assert result["validation"]["admission_source_sha256"] == boundary.admission_source_digest()


@pytest.mark.parametrize(
    "observations", [[], [{"pid": 12345, "creation_filetime": 123456789, "seen_running": False, "stopped": True}]]
)
def test_timeout_must_observe_the_actual_tool_identity_and_termination(matrix, observations):
    mutate(
        matrix, "timeout", "summary.json", lambda record: record.update(native_tool_process_observations=observations)
    )
    with pytest.raises(ValueError, match="tool"):
        boundary.verify(matrix[1])
