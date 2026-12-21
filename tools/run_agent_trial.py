#!/usr/bin/env python3
"""Run a fresh CLI coding trial against a frozen, externally graded protocol."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Mapping
from contextlib import ExitStack
from pathlib import Path
from typing import Any

from _lib_b.io_utils import write_json
from _trial_catalog import catalog_lease
from _trial_collection import capture_owned
from _trial_collection_contract import BOOTSTRAP
from _trial_collection_manifest import validate_manifest
from _trial_context import TRIAL_PATH_HINT, TrialContext, TrialPathAdmissionError, create_context, temporary_trial_paths
from _trial_context import command as context_command
from _trial_execution_evidence import FAILURE_OBSERVATIONS, context_record, failure_measurements
from _trial_grading_process import (
    DRIVER_EXIT_CODES,
    DRIVER_MEMORY_LIMIT,
    DRIVER_OUTPUT_LIMIT,
    DRIVER_PROCESS,
    DRIVER_PROCESS_LIMIT,
    DRIVER_SOURCE,
    DRIVER_STDERR,
    DRIVER_STDOUT,
    DRIVER_TIMEOUT,
    driver_completed,
    driver_environment,
)
from _trial_manifest import read_grading_manifest, validate_grade_checks
from _trial_patch import diagnostic_patch
from _trial_protocol import validate_declaration
from _trial_provider import credential_lease
from _trial_signin import SigninAdmissionError
from _trial_transcript import parse_events, strict_json
from _trial_workspace_changes import workspace_changes
from _windows_appcontainer import checked_path as native_path
from _windows_storage_budget import SpaceBudget
from _windows_submission_reader import read_workspace_file
from _windows_trial_process import run_owned
from grade_validator_appcontainer_modern import EVALUATOR_FILES

ROOT = Path(__file__).resolve().parents[1]
EXECUTION_SOURCES = tuple(
    sorted(
        {
            *EVALUATOR_FILES,
            "tools/run_agent_trial.py",
            "tools/_trial_context.py",
            "tools/_trial_catalog.py",
            "toolchains/bootstrap/codex.json",
            "tools/_trial_collection.py",
            "tools/_trial_collection_contract.py",
            "tools/_trial_collection_manifest.py",
            "tools/_trial_collection_policy.py",
            "tools/_trial_declarations.py",
            "tools/_trial_execution_evidence.py",
            DRIVER_SOURCE,
            "tools/_trial_manifest.py",
            "tools/_trial_protocol.py",
            "tools/_trial_provider.py",
            "tools/_trial_signin.py",
            "tools/_windows_trial_profile.py",
            "tools/_trial_account_readiness.py",
            "tools/check_native_trial_readiness.py",
            "tools/_trial_patch.py",
            "tools/_trial_transcript.py",
            "tools/_trial_workspace_changes.py",
            "tools/_windows_directory_reader.py",
            "tools/collect_agent_workspace.py",
            "tools/_windows_trial_process.py",
            "tools/_windows_storage_budget.py",
            "tools/_lib_b/__init__.py",
            "tools/_lib_b/io_utils.py",
        }
    )
)


def execution_source_hashes() -> dict[str, str]:
    """Bind the controller, collector and confined evaluator, including their helpers."""
    return {name: sha256(checked_path(ROOT, name).read_bytes()) for name in EXECUTION_SOURCES}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def exception_metadata(exception: Exception) -> dict[str, Any]:
    """Keep OS error domains explicit without copying exception messages or locals."""
    codes = {name: getattr(exception, name, None) for name in ("errno", "winerror")}
    return {
        "error_type": type(exception).__name__,
        **{name: value if type(value) is int else None for name, value in codes.items()},
        **({"native_signin_admission": exception.admission} if isinstance(exception, SigninAdmissionError) else {}),
        **({"hint": TRIAL_PATH_HINT} if isinstance(exception, TrialPathAdmissionError) else {}),
    }


def checked_path(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()) or path == root.resolve():
        raise ValueError(f"path escapes its workspace: {relative}")
    return path


def pinned_file(commit: str, path: str) -> bytes:
    checked_path(ROOT, path)
    if len(commit) != 40 or any(character not in "0123456789abcdef" for character in commit):
        raise ValueError("source commit must be an immutable SHA")
    return subprocess.check_output(["git", "-c", "core.longpaths=true", "-C", str(ROOT), "show", f"{commit}:{path}"])


def prepare(
    protocol: dict[str, Any], condition: str, python: Path, *, workspace: Path
) -> tuple[Path, str, dict[str, bytes]]:
    task = protocol["task"]
    inputs = {name: pinned_file(task["source_commit"], name) for name in task["files"]}
    if {name: sha256(data) for name, data in inputs.items()} != protocol["input_sha256"]:
        raise ValueError("frozen task source hashes differ")
    grader = checked_path(ROOT, task["grader"])
    if sha256(grader.read_bytes()) != protocol["grader_sha256"]:
        raise ValueError("external grader changed after protocol freeze")
    instructions = []
    for skill in protocol["conditions"][condition]["skills"]:
        path = checked_path(ROOT, skill["path"])
        data = path.read_bytes()
        if sha256(data) != skill["sha256"]:
            raise ValueError("condition instructions changed after protocol freeze")
        instructions.append(data.decode("utf-8"))
    if not workspace.is_dir() or any(workspace.iterdir()):
        raise ValueError("trial setup requires its newly reserved empty workspace")
    for name, data in inputs.items():
        target = checked_path(workspace, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    for name, text in protocol.get("workspace_scaffold", {}).items():
        if name in inputs:
            raise ValueError("workspace scaffold must not replace pinned source inputs")
        target = checked_path(workspace, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode("utf-8"))
    prompt = (
        protocol["prompt_template"]
        .replace("<TASK_BRIEF>", task["brief"])
        .replace("<PYTHON_RUNTIME>", str(python.resolve()))
    )
    if instructions:
        prompt += "\n\nAdditional skill instructions for this condition:\n\n" + "\n\n".join(instructions)
    return workspace, prompt, inputs


def command(protocol: dict[str, Any], context: TrialContext) -> list[str]:
    return context_command(context, protocol["model"], protocol["reasoning_effort"], provider=protocol.get("provider"))


def read_events(path: Path, *, allow_truncated_final: bool = False) -> list[dict[str, Any]]:
    return parse_events(path.read_bytes(), allow_truncated_final=allow_truncated_final)


def external_grade(
    task: dict[str, Any],
    workspace: Path,
    python: Path,
    expected_cases: frozenset[str],
    *,
    runtime_home: Path | None = None,
    dependency_home: Path | None = None,
    output: Path | None = None,
) -> dict[str, Any]:
    """Accept scored outcomes only when the driver reports the committed cases consistently."""
    if output is None:
        return {
            "status": "harness_error",
            "error": "Explicit confined runtime, dependency home and output are required",
        }
    stdout_path, stderr_path, process_path = (
        output.parent / name for name in (DRIVER_STDOUT, DRIVER_STDERR, DRIVER_PROCESS)
    )
    if any(path.exists() or path.is_symlink() for path in (stdout_path, stderr_path, process_path)):
        return {"status": "harness_error", "error": "grading transport already exists; refusing to overwrite"}
    process: dict[str, Any]
    try:
        with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
            if runtime_home is None or dependency_home is None:
                process = {"exit_code": None, "termination_reason": "missing_configuration"}
            else:
                try:
                    python = python.resolve()
                    command = [
                        str(python),
                        "-I",
                        "-S",
                        "-B",
                        "-c",
                        BOOTSTRAP,
                        str(ROOT / "tools"),
                        str(ROOT / "tools/grade_agent_submission.py"),
                        str(checked_path(ROOT, task["grader"])),
                        str(workspace.resolve()),
                        "--fixture",
                        str(ROOT),
                        "--revision",
                        task["source_commit"],
                        "--runtime-home",
                        str(runtime_home.resolve()),
                        "--dependency-home",
                        str(dependency_home.resolve()),
                        "--output",
                        str(output.resolve()),
                    ]
                    with open(os.devnull, "rb") as stdin:
                        process = run_owned(
                            command,
                            cwd=ROOT,
                            stdin=stdin,
                            stdout=stdout,
                            stderr=stderr,
                            timeout=DRIVER_TIMEOUT,
                            output_limit=DRIVER_OUTPUT_LIMIT,
                            memory_limit=DRIVER_MEMORY_LIMIT,
                            process_limit=DRIVER_PROCESS_LIMIT,
                            environment=driver_environment(python, output.parent.resolve()),
                        )
                except (OSError, RuntimeError, ValueError) as exc:
                    process = {"exit_code": None, "termination_reason": "launch_error", **exception_metadata(exc)}
        with process_path.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(process, stream, sort_keys=True)
            stream.write("\n")
    except OSError as exc:
        return {"status": "harness_error", "error": f"grading transport unavailable: {type(exc).__name__}"}
    if process["termination_reason"] == "missing_configuration":
        return {
            "status": "harness_error",
            "error": "Explicit confined runtime, dependency home and output are required",
        }
    if process["termination_reason"] == "timeout":
        return {"status": "harness_error", "error": "grading driver exceeded the 240-second grading limit"}
    if not driver_completed(process, stdout_path.stat().st_size + stderr_path.stat().st_size):
        return {"status": "harness_error", "error": "grading driver did not finish inside its declared process limits"}
    try:
        response = strict_json(stdout_path.read_bytes().decode("utf-8"))
    except (OSError, UnicodeError, TypeError, ValueError):
        return {"status": "harness_error", "error": "grading driver returned invalid JSON"}
    if (
        not isinstance(response, dict)
        or not isinstance(response.get("status"), str)
        or response["status"] not in DRIVER_EXIT_CODES
    ):
        return {"status": "harness_error", "error": "grading driver returned an invalid status"}
    if process["exit_code"] != DRIVER_EXIT_CODES[response["status"]]:
        return {"status": "harness_error", "error": "grading driver exit status contradicts its result"}
    try:
        validate_grade_checks(response, expected_cases, scored=response["status"] != "harness_error")
    except ValueError as exc:
        return {"status": "harness_error", "error": str(exc)}
    return response


def execute_agent(
    invocation: list[str],
    prompt: str,
    output: Path,
    timeout: float,
    *,
    context: TrialContext,
    write_io_limit: int | None = None,
    space_budget: SpaceBudget | None = None,
) -> tuple[int | None, bool, float]:
    """Run one agent command and retain its transcript, errors and timing."""
    started = time.monotonic()
    input_path = output / "input.native"
    input_path.write_bytes(prompt.encode("utf-8"))
    with (
        input_path.open("rb") as stdin,
        (output / "transcript.jsonl").open("xb", buffering=0) as stdout,
        (output / "stderr.txt").open("xb", buffering=0) as stderr,
    ):
        try:
            process = run_owned(
                invocation,
                cwd=context.workspace,
                stdin=stdin,
                stdout=stdout,
                stderr=stderr,
                timeout=timeout,
                output_limit=8 * 1024 * 1024,
                memory_limit=2 * 1024 * 1024 * 1024,
                process_limit=32,
                monitor_active_process_limit=True,
                environment=context.controller_environment,
                write_io_limit=write_io_limit,
                **({"space_budget": space_budget} if space_budget is not None else {}),
            )
        except (OSError, RuntimeError, ValueError) as exc:
            process = {
                "exit_code": None,
                "termination_reason": "launch_error",
                **exception_metadata(exc),
            }
    write_json(output / "process.json", process)
    return process["exit_code"], process["termination_reason"] == "timeout", time.monotonic() - started


def collect_submission(
    workspace: Path, output: Path, inputs: dict[str, bytes], protocol: dict[str, Any], *, python: Path | None = None
) -> tuple[Path, list[str], list[str], list[str]]:
    """Capture the entire admitted source namespace before computing scope changes."""
    submission = output / "submission"
    manifest = capture_owned(
        workspace, submission, output / "collection", python or Path(sys.executable), protocol["collection_policy"]
    )
    if manifest["status"] != "collected":
        (output / "patch.diff").write_bytes(b"")
        write_json(output / "workspace-changes.json", {"complete": False, "changes": [], "diagnostic_patch": None})
        return submission, [], [], ["source collection did not complete"]
    validate_manifest(manifest, protocol["collection_policy"])
    changes, source_changes, violations = workspace_changes(protocol, manifest)
    original = {
        **inputs,
        **{name: value.encode("utf-8") for name, value in protocol.get("workspace_scaffold", {}).items()},
    }
    patch, diagnostic = diagnostic_patch(
        original,
        manifest,
        changes,
        lambda name: read_workspace_file(submission, name, max_bytes=protocol["collection_policy"]["max_file_bytes"]),
    )
    (output / "patch.diff").write_bytes(patch)
    write_json(
        output / "workspace-changes.json",
        {"complete": True, "changes": changes, "diagnostic_patch": diagnostic},
    )
    return submission, source_changes, violations, []


def collect_evidence(
    output: Path, names: list[str], *, observations: dict[str, bytes] | None = None
) -> tuple[dict[str, str], list[str]]:
    """Hash explicitly selected outputs without traversing untrusted grader scratch."""
    hashes, errors = {}, []
    for name in sorted(set(names)):
        try:
            content = read_workspace_file(output, name, max_bytes=8 * 1024 * 1024)
            hashes[name] = sha256(content)
            if observations is not None and name in {"process.json", "transcript.jsonl"}:
                observations[name] = content
        except (OSError, ValueError) as exc:
            errors.append(f"evidence {name}: {type(exc).__name__}")
    return hashes, errors


def grading_evidence(grade: dict[str, Any]) -> list[str]:
    """Admit only the confined grader's declared controller files and native streams."""
    names = [DRIVER_STDOUT, DRIVER_STDERR, DRIVER_PROCESS]
    if grade["status"] in {"task_passed", "task_failed"}:
        names.extend(["grading/result.json", "grading/checks.json"])
        for check in grade["checks"]:
            directory = check.get("observation_directory", "")
            if not isinstance(directory, str) or re.fullmatch(r"case-[0-9a-f]{32}/observations", directory) is None:
                raise ValueError("confined grader returned an invalid observation directory")
            names.extend(f"grading/{directory}/{stream}.native" for stream in ("stdout", "stderr"))
    return names


def trial_status(
    *,
    timed_out: bool,
    exit_code: int | None,
    completed: bool,
    collection_errors: list[str],
    transcript_error: str | None,
    blocked: bool,
    violations: list[str],
    grade: dict[str, Any],
) -> str:
    """Keep timeouts, infrastructure errors and scope failures out of task scores."""
    if timed_out:
        return "timed_out"
    if (
        blocked
        or type(exit_code) is not int
        or exit_code != 0
        or not completed
        or collection_errors
        or transcript_error
    ):
        return "harness_error"
    if violations:
        return "invalid_scope"
    return grade["status"]


def validate_protocol(protocol_path: Path, output: Path) -> tuple[dict[str, Any], str]:
    """Check frozen execution tooling and grading cases before creating an attempt."""
    protocol_bytes = protocol_path.read_bytes()
    protocol = strict_json(protocol_bytes.decode("utf-8"))
    if not isinstance(protocol, dict):
        raise ValueError("trial protocol must be an object")
    protocol_hash = sha256(protocol_bytes)
    if output.exists():
        raise ValueError("trial output already exists; refusing to overwrite an attempt")
    for name, key in (
        ("run_agent_trial.py", "runner_sha256"),
        ("grade_agent_submission.py", "grading_driver_sha256"),
        ("_trial_transcript.py", "transcript_parser_sha256"),
        ("_trial_manifest.py", "trial_manifest_sha256"),
    ):
        if sha256((ROOT / "tools" / name).read_bytes()) != protocol.get(key):
            raise ValueError("benchmark execution tooling changed after protocol freeze")
    if type(protocol.get("protocol_version")) is not int or protocol["protocol_version"] < 4:
        raise ValueError("new trials require protocol version 4 with committed grading cases and execution sources")
    read_grading_manifest(protocol_path, protocol, protocol_hash)
    if protocol.get("execution_source_sha256") != execution_source_hashes():
        raise ValueError("benchmark execution sources changed after protocol freeze")
    validate_declaration(protocol)
    return protocol, protocol_hash


def require_qualified_trial_execution() -> None:
    """Refuse model launches until the complete execution boundary is qualified."""
    raise RuntimeError(
        "Model trials are unavailable: the integrated runner, agent execution and collection boundary "
        "has not been independently qualified"
    )


def trial_identity(protocol: dict[str, Any], protocol_hash: str, condition: str) -> dict[str, Any]:
    return {
        "trial_version": 1,
        "protocol_sha256": protocol_hash,
        "task_id": protocol["task"]["id"],
        "partition": protocol["task"]["partition"],
        "condition": condition,
        "model_requested": protocol["model"],
        "provider_model_snapshot": None,
        "reasoning_effort_requested": protocol["reasoning_effort"],
        "latency_claim_eligible": False,
    }


def record_attempt(
    output: Path, protocol_hash: str, condition: str, phase: str, stage: str, workspace: Path | None
) -> None:
    """Persist lifecycle state before the next operation; this is not an execution attestation."""
    write_json(
        output / "attempt.json",
        {
            "attempt_version": 1,
            "protocol_sha256": protocol_hash,
            "condition": condition,
            "phase": phase,
            "stage": stage,
            "model_launch_attempted": phase not in {"setup", "setup_failed"},
            "workspace": str(workspace) if workspace is not None else None,
        },
    )


def failed_attempt(
    protocol: dict[str, Any],
    protocol_hash: str,
    condition: str,
    output: Path,
    stage: str,
    exception: Exception,
    elapsed: float,
    workspace: Path | None,
    *,
    phase: str,
) -> dict[str, Any]:
    """Retain infrastructure failures without inferring execution, scores or cleanup."""
    if phase not in FAILURE_OBSERVATIONS:
        raise ValueError("unknown infrastructure failure phase")
    name = "setup-error.json" if phase == "setup_failed" else "controller-error.json"
    record_attempt(output, protocol_hash, condition, phase, stage, workspace)
    write_json(
        output / name,
        {
            "stage": stage,
            **exception_metadata(exception),
        },
    )
    names = [name for name in FAILURE_OBSERVATIONS[phase] if (output / name).exists()]
    observations: dict[str, bytes] = {}
    hashes, errors = collect_evidence(output, names, observations=observations)
    result = {
        **trial_identity(protocol, protocol_hash, condition),
        "attempt_phase": phase,
        "status": "harness_error",
        **failure_measurements(observations.get("transcript.jsonl"), observations.get("process.json")),
        "elapsed_seconds": elapsed,
        "changed_source_files": [],
        "scope_violations": [],
        "evidence_collection_errors": errors,
        "grader": {
            "status": "harness_error",
            "error": "grading unavailable because setup failed before model launch"
            if phase == "setup_failed"
            else "scoring unavailable after a controller failure",
        },
        "limitations": protocol["limitations"],
        "evidence_sha256": hashes,
        "evidence_scope": "Declared pre-launch controller outputs only; no model execution observed"
        if phase == "setup_failed"
        else "Selected controller observations only; retained measurements are not execution or cleanup attestation",
    }
    write_json(output / "result.json", result)
    return result


def run(
    protocol_path: Path,
    condition: str,
    output: Path,
    cli: Path,
    python: Path,
    *,
    runtime_home: Path | None = None,
    dependency_home: Path | None = None,
    readable_roots: tuple[Path, ...] = (),
) -> dict[str, Any]:
    """Run one frozen trial and retain its grading and execution evidence."""
    protocol, protocol_hash = validate_protocol(protocol_path, output)
    validate_declaration(protocol, condition)
    read_grading_manifest(protocol_path, protocol, protocol_hash)
    require_qualified_trial_execution()
    return _run_controller(
        protocol_path,
        condition,
        output,
        cli,
        python,
        runtime_home=runtime_home,
        dependency_home=dependency_home,
        readable_roots=readable_roots,
    )


def _run_controller(
    protocol_path: Path,
    condition: str,
    output: Path,
    cli: Path,
    python: Path,
    *,
    runtime_home: Path | None = None,
    dependency_home: Path | None = None,
    readable_roots: tuple[Path, ...] = (),
    credential_source: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Share the actual lifecycle with model-free qualification; never authorize a model.

    Normal execution enters only through the gated run(). Qualification callers
    must supply their owned deterministic endpoint and canary credentials. They
    may not use this internal function for real-provider or model requests.
    """
    with ExitStack() as scratch, ExitStack() as credentials:
        protocol, protocol_hash = validate_protocol(protocol_path, output)
        validate_declaration(protocol, condition)
        expected_cases, _ = read_grading_manifest(protocol_path, protocol, protocol_hash)
        output = native_path(output)
        output.mkdir(parents=True, exist_ok=False)
        started, stage, workspace = time.monotonic(), "workspace", None
        record_attempt(output, protocol_hash, condition, "setup", stage, workspace)
        try:
            reserved_workspace, controller_home = scratch.enter_context(temporary_trial_paths())
            reserved_workspace.mkdir()
            workspace = reserved_workspace
            stage = "prepare"
            record_attempt(output, protocol_hash, condition, "setup", stage, workspace)
            workspace, prompt, inputs = prepare(protocol, condition, python, workspace=workspace)
            stage = "context"
            record_attempt(output, protocol_hash, condition, "setup", stage, workspace)
            context = create_context(controller_home, workspace, cli, python, readable_roots)
            if "provider" in protocol:
                context = credentials.enter_context(
                    credential_lease(
                        context, protocol["provider"], os.environ if credential_source is None else credential_source
                    )
                )
            context = credentials.enter_context(catalog_lease(context, protocol.get("provider")))
            stage = "prompt"
            record_attempt(output, protocol_hash, condition, "setup", stage, workspace)
            (output / "prompt.txt").write_text(prompt, encoding="utf-8")
            stage = "command"
            record_attempt(output, protocol_hash, condition, "setup", stage, workspace)
            invocation = command(protocol, context)
            stage = "launch_record"
            record_attempt(output, protocol_hash, condition, "setup", stage, workspace)
            write_json(
                output / "launch.json",
                {
                    "command": invocation,
                    "protocol_sha256": protocol_hash,
                    "execution_source_sha256": protocol["execution_source_sha256"],
                    "context": context_record(context),
                },
            )
        except Exception as exc:
            return failed_attempt(
                protocol,
                protocol_hash,
                condition,
                output,
                stage,
                exc,
                time.monotonic() - started,
                workspace,
                phase="setup_failed",
            )
        stage = "agent"
        try:
            record_attempt(output, protocol_hash, condition, "executing", "agent", workspace)
            exit_code, timed_out, elapsed = execute_agent(
                invocation, prompt, output, protocol["time_limit_seconds"], context=context
            )
            credentials.close()
            stage = "transcript"
            record_attempt(output, protocol_hash, condition, "executing", stage, workspace)
            termination_reason = strict_json((output / "process.json").read_text(encoding="utf-8"))[
                "termination_reason"
            ]
            transcript_error = None
            try:
                events = read_events(
                    output / "transcript.jsonl", allow_truncated_final=exit_code != 0 or termination_reason is not None
                )
            except ValueError as exc:
                transcript_error = str(exc)
                events = []
            usage = next((event.get("usage") for event in reversed(events) if event["type"] == "turn.completed"), None)
            completed = termination_reason is None and any(event["type"] == "turn.completed" for event in events)
            commands = [
                event["item"]
                for event in events
                if event["type"] == "item.completed" and event.get("item", {}).get("type") == "command_execution"
            ]
            stage = "submission"
            record_attempt(output, protocol_hash, condition, "collecting", stage, workspace)
            submission, changes, violations, collection_errors = collect_submission(
                workspace, output, inputs, protocol, python=python
            )
            grading_ran = (
                exit_code == 0 and not timed_out and completed and not transcript_error and not collection_errors
            )
            stage = "grader"
            record_attempt(output, protocol_hash, condition, "grading", stage, workspace)
            grade = (
                {
                    "status": "harness_error",
                    "error": "grading skipped because execution or collected evidence is incomplete",
                }
                if not grading_ran
                else external_grade(
                    protocol["task"],
                    submission,
                    python,
                    expected_cases,
                    runtime_home=runtime_home,
                    dependency_home=dependency_home,
                    output=output / "grading",
                )
            )
            stage = "evidence"
            record_attempt(output, protocol_hash, condition, "grading", stage, workspace)
            # Policy/tool launch errors are harness failures, not evidence that the
            # model failed the coding task. Keep them in accounting with actual usage.
            evidence_names = [
                "attempt.json",
                "prompt.txt",
                "input.native",
                "launch.json",
                "process.json",
                "transcript.jsonl",
                "stderr.txt",
                "patch.diff",
                "workspace-changes.json",
                *(f"collection/{name}" for name in ("launch.json", "input.native", "process.json", "result.json")),
            ]
            collection = strict_json((output / "collection/result.json").read_text(encoding="utf-8"))
            evidence_names.extend(
                f"collection/{name}"
                for name in ("stdout.native", "stderr.native")
                if (output / "collection" / name).exists()
            )
            if collection["status"] == "collected":
                evidence_names.extend("submission/" + name for name in collection["files"])
            if grading_ran:
                try:
                    evidence_names.extend(grading_evidence(grade))
                except ValueError as exc:
                    collection_errors.append(str(exc))
            stage = "cleanup"
            record_attempt(output, protocol_hash, condition, "grading", stage, workspace)
            scratch.close()
            stage = "evidence"
            record_attempt(output, protocol_hash, condition, "finished", "result", workspace)
            evidence_hashes, evidence_errors = collect_evidence(output, evidence_names)
            collection_errors.extend(evidence_errors)
            blocked = "blocked by policy" in (output / "stderr.txt").read_text(encoding="utf-8", errors="replace")
            status = trial_status(
                timed_out=timed_out,
                exit_code=exit_code,
                completed=completed,
                collection_errors=collection_errors,
                transcript_error=transcript_error,
                blocked=blocked,
                violations=violations,
                grade=grade,
            )
            result = {
                **trial_identity(protocol, protocol_hash, condition),
                "attempt_phase": "finished",
                "status": status,
                "usage": usage,
                "elapsed_seconds": elapsed,
                "process_exit_code": exit_code,
                "termination_reason": termination_reason,
                "commands_completed": None if transcript_error else len(commands),
                "transcript_error": transcript_error,
                "changed_source_files": changes,
                "scope_violations": violations,
                "evidence_collection_errors": collection_errors,
                "grader": grade,
                "limitations": protocol["limitations"],
                "evidence_sha256": evidence_hashes,
                "evidence_scope": "Declared controller outputs, collected submission and native grading streams; no scratch traversal",
            }
            stage = "result"
            write_json(output / "result.json", result)
            return result
        except Exception as exc:
            return failed_attempt(
                protocol,
                protocol_hash,
                condition,
                output,
                stage,
                exc,
                time.monotonic() - started,
                workspace,
                phase="controller_failed",
            )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--condition", required=True, help="Condition declared by the frozen protocol")
    parser.add_argument("--output", type=Path, required=True, help="New attempt directory; never overwritten")
    parser.add_argument("--cli", type=Path, required=True)
    parser.add_argument("--python", type=Path, default=Path(sys.executable))
    parser.add_argument("--runtime-home", type=Path, required=True, help="Qualified confined Python runtime")
    parser.add_argument("--dependency-home", type=Path, required=True, help="Qualified confined dependency bundle")
    parser.add_argument(
        "--readable-root", type=Path, action="append", required=True, help="Declared read-only tool runtime"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result = run(
        args.protocol,
        args.condition,
        args.output,
        args.cli,
        args.python,
        runtime_home=args.runtime_home,
        dependency_home=args.dependency_home,
        readable_roots=tuple(args.readable_root),
    )
    print(
        json.dumps(
            {
                "status": result["status"],
                "usage": result["usage"],
                "checks_passed": result["grader"].get("checks_passed"),
                "checks_total": result["grader"].get("checks_total"),
            }
        )
    )
    return 0 if result["status"] == "task_passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
