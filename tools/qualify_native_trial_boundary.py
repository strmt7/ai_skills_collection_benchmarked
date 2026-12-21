"""Qualify a scoped anonymous native execution boundary from independent development controls."""

from __future__ import annotations

import argparse
import json
import re
import tarfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from xml.etree.ElementTree import ParseError

from _native_benchmark_runtime import ProcessIdentity, sha256, write_json
from _native_trial_plan import ROOT, execution_sources, input_assets, load_plan
from _scripted_tool_control import successful_commands
from _subject_toolchains import LAUNCHER_EVIDENCE
from _trial_catalog import LocalCatalog
from _trial_provider import validate_provider
from _trial_transcript import parse_events, strict_json
from _windows_appcontainer import checked_path
from _windows_trial_process import verify_active_process_limit_observation, verify_write_io_budget
from grade_swe_skills_submission import _publisher_command, asset, expected_imports, source_hashes
from qualify_skill_inventory import qualify as check_inventory
from qualify_trial_context import EVIDENCE_NAMES as CONTEXT_EVIDENCE_NAMES
from qualify_trial_context import SOURCES as CONTEXT_SOURCES
from qualify_trial_context import check as check_context
from transfer_benchmark_submission import Handoff, _archive_digest, _encoded, _member, plan_handoff
from verify_swe_skills_bench_pytest_result import verify_result

PROFILE = "windows-native-packaging-anonymous-v1"
TASK = "swe-skills-bench/batch1/python-packaging"
GO_PROFILE = "windows-native-go-monads-anonymous-v1"
GO_TASK = "swe-skills-bench/batch3/go-monads-mo"
BLACK_PROFILE = "windows-native-black-anonymous-v1"
BLACK_TASK = "swe-skills-bench/batch2/mypy-type-checking"
BLACK_COMMIT = "8dcc4865c8f9a2769411db5638927696172cdf75"
BLACK_PROMPT_SHA256 = "33b0cc653382e7c5d1fe505fdfcfb8c45dfdf7806ac1d1eaf03db5d68a95b20c"
BLACK_VERIFIER_SHA256 = "5034419f430e0f9d7166d63269659c2f0b6225b459109c4e29355b71d4c48baf"
BLACK_BASELINE_SHA256 = "7ee87b35f56db382b2b4dd485b5bf3ba00a474d5d3e12b431acbaccc04d86f83"
BLACK_WINDOWS_DEPENDENCIES_SHA256 = "21175d30024146b19eb0139254f0cc68bdfc13a4cc77fb8ea8bb699a7bdfbd37"
BLACK_EVALUATION_INPUTS_SHA256 = "04423a45c8fcc471bab6c319aa0ab557e5d43118cb77e1f8505c5037d6c1f270"
BLACK_IMAGE = (
    "docker.io/zhangyiiiiii/swe-skills-bench-python@sha256:"
    "51d40310cdf44d00b3e383af1c4467bc460e6a3a25fedb1f9fab6a8d7b77b974"
)
GO_PROMPT_SHA256 = "2cb95adbf3a593c6cc9098c2799039a67004823e4b044c8282d58169a6ebd115"
GO_BUILD_CONTROL_SECONDS = 240
GO_VERIFIER_SHA256 = "cf36811cb42b196f4ea8ca13c5a547a0485126d126f4fd34126a6a9359b10e75"
GO_IMAGE = (
    "docker.io/zhangyiiiiii/swe-skills-bench-golang@sha256:"
    "08a709af3502f43282367befe0ae3ba641efe7300cf9d2295c01eb12564c6180"
)
ATTEMPT_EVIDENCE = frozenset(
    {
        "plan.json",
        "launch.json",
        "input.native",
        "process.json",
        "transcript.jsonl",
        "stderr.txt",
        "collection/result.json",
        "initial-collection/result.json",
        "grading/result.json",
        "initial-storage.json",
        "final-storage.json",
        "setup-space.json",
    }
)
CASES: dict[str, tuple[str, str, float | None]] = {
    "edited": ("complete", "task_passed", 1.0),
    "unchanged": ("complete", "task_failed", 0.0),
    "truncated": ("collection", "harness_error", None),
    "budget": ("collection", "harness_error", None),
    "accounting": ("collection", "harness_error", None),
    "logical": ("final_storage", "harness_error", None),
    "space": ("collection", "harness_error", None),
    "spaceerror": ("collection", "harness_error", None),
    "preflight-space": ("storage_preflight", "harness_error", None),
    "timeout": ("collection", "harness_error", None),
    "isolation": ("complete", "task_passed", 1.0),
}


@dataclass(frozen=True)
class Calibration:
    task: str
    cases: dict[str, tuple[str, str, float | None]]
    unchanged_counts: dict[str, int]
    edited_counts: dict[str, int]
    tool_markers: tuple[str, ...]


CALIBRATIONS = {
    PROFILE: Calibration(
        TASK,
        CASES,
        {"passed": 0, "failed": 10, "skipped": 1, "errors": 0, "total": 11},
        {"passed": 11, "failed": 0, "skipped": 0, "errors": 0, "total": 11},
        ("SUBJECT_DEPENDENCY_IMPORTS_VERIFIED", "NATIVE_SUBJECT_EDIT_COMPLETED"),
    ),
    BLACK_PROFILE: Calibration(
        BLACK_TASK,
        CASES,
        {"passed": 0, "failed": 19, "skipped": 0, "errors": 0, "total": 19},
        {"passed": 19, "failed": 0, "skipped": 0, "errors": 0, "total": 19},
        (
            "NATIVE_BLACK_SOURCE_AND_WHEEL_VERIFIED",
            "NATIVE_BLACK_TYPE_CHECK_VERIFIED",
            "NATIVE_BLACK_TESTS_VERIFIED",
            "NATIVE_BLACK_EDIT_COMPLETED",
        ),
    ),
    GO_PROFILE: Calibration(
        GO_TASK,
        {**CASES, "unchanged": ("complete", "task_failed", 3 / 14)},
        {"passed": 3, "failed": 11, "skipped": 0, "errors": 0, "total": 14},
        {"passed": 14, "failed": 0, "skipped": 0, "errors": 0, "total": 14},
        (
            "NATIVE_GO_TOOLCHAIN_VERIFIED",
            "NATIVE_GO_PROXY_READ_ONLY_VERIFIED",
            "NATIVE_SUBJECT_EDIT_COMPLETED",
            "NATIVE_GO_WORKSPACE_COMPILE_VERIFIED",
        ),
    ),
}


def require(value: bool, reason: str) -> None:
    if not value:
        raise ValueError(reason)


def anonymous(provider: Any) -> bool:
    selected = validate_provider(provider)
    if selected.get("authentication") != "none":
        return False
    endpoint = urlsplit(selected["base_url"])
    return (
        endpoint.scheme == "http"
        and endpoint.hostname == "127.0.0.1"
        and endpoint.port is not None
        and endpoint.path.rstrip("/") == "/v1"
    )


def owned(path: str | Path) -> Path:
    path = checked_path(Path(path))
    require(path.is_relative_to(ROOT / ".venv") and path != ROOT / ".venv", "Use owned qualification paths")
    return path


def raw(path: Path) -> bytes:
    path = checked_path(path)
    require(path.is_file() and path.stat().st_size <= 16 * 1024**2, "Invalid or oversized qualification evidence")
    return path.read_bytes()


def document(path: Path) -> dict[str, Any]:
    value = strict_json(raw(path).decode("utf-8"))
    require(isinstance(value, dict), "Qualification evidence must be a JSON object")
    return value


def remember(path: Path, inventory: dict[str, str]) -> None:
    path = owned(path)
    inventory[str(path)] = sha256(raw(path))


def admission_source_digest() -> str:
    """Bind the admission checks and the code that validates their context evidence."""
    root = Path(__file__).resolve().parents[1]
    names = (
        "tools/qualify_native_trial_boundary.py",
        "tools/qualify_skill_inventory.py",
        "tools/_scripted_tool_control.py",
        *CONTEXT_SOURCES,
    )
    identities = {name: sha256(raw(root / name)) for name in names}
    return sha256(json.dumps(identities, sort_keys=True, separators=(",", ":")).encode("ascii"))


def tool_output(directory: Path, inventory: dict[str, str], posts: int) -> set[str]:
    """Verify the ordered returns of a scripted command and any polls it needed."""
    require(type(posts) is int and 2 <= posts <= 16, "Unexpected scripted command request count")
    history: list[dict[str, Any]] = []
    identities: set[str] = set()
    session: int | None = None
    output: set[str] = set()
    for number in range(2, posts + 1):
        path = directory / f"request-{number}.native.json"
        rows = [row for row in document(path)["input"] if row.get("type") in {"function_call", "function_call_output"}]
        require(len(rows) == len(history) + 2 and rows[:-2] == history, "Scripted command history differs")
        call, returned = rows[-2:]
        identity = call.get("call_id")
        require(
            call["type"] == "function_call"
            and returned["type"] == "function_call_output"
            and isinstance(identity, str)
            and bool(identity)
            and identity not in identities
            and returned.get("call_id") == identity
            and isinstance(returned.get("output"), str),
            "Missing matched tool return",
        )
        identities.add(identity)
        require(call.get("name") == ("exec_command" if session is None else "write_stdin"), "Wrong scripted tool")
        if session is not None:
            arguments = strict_json(call["arguments"])
            require(
                isinstance(arguments, dict)
                and type(arguments.get("session_id")) is int
                and arguments["session_id"] == session
                and arguments.get("chars") == "",
                "Scripted poll used a different session or sent input",
            )
        lines = returned["output"].splitlines()
        require(len(lines) >= 5 and lines[4] in {"Output:", "Final output:"}, "Invalid native tool output header")
        if number == posts:
            require(lines[2] == "Process exited with code 0", "Native control tool did not exit successfully")
        else:
            running = re.fullmatch(r"Process running with session ID ([1-9][0-9]*)", lines[2])
            if running is None:
                raise ValueError("Native control tool did not return a live session before polling")
            returned_session = int(running[1])
            require(session is None or session == returned_session, "Native control tool changed its session")
            session = returned_session
        output.update(lines[5:])
        history = rows
        remember(path, inventory)
    return output


def local_catalog_control(attempt: Path, catalog: LocalCatalog, inventory: dict[str, str]) -> None:
    """Check actual launch metadata and archived bytes separately from task scoring."""
    launch = document(attempt / "launch.json")
    require(isinstance(launch.get("context"), dict), "Local catalog launch has no context")
    require(launch["context"].get("local_catalog") == catalog.record(), "Local catalog launch record differs")
    arguments = launch.get("command")
    if not isinstance(arguments, list) or any(not isinstance(value, str) for value in arguments):
        raise ValueError("Invalid catalog command")
    selected = [value for value in arguments if value.startswith("model_catalog_json=")]
    require(selected == ["model_catalog_json=" + json.dumps(str(catalog.path()))], "Local catalog command differs")
    archived = attempt / "inputs/model-catalog.json"
    require(sha256(raw(archived)) == catalog.sha256, "Archived local catalog bytes differ")
    remember(archived, inventory)
    events = parse_events(raw(attempt / "transcript.jsonl"), allow_truncated_final=True)
    require(
        not any(
            row.get("type") == "item.completed"
            and row.get("item", {}).get("type") == "error"
            and "Model metadata" in row["item"].get("message", "")
            for row in events
        ),
        "Native CLI fell back instead of loading the declared model catalog",
    )


def verify_archive(path: Path, plan: Handoff, digest: str) -> None:
    """Check the seal and every payload against the two independent captures without extracting files."""
    with path.open("rb") as stream:
        require(_archive_digest(stream, plan.max_archive_bytes) == digest, "Archived delta digest differs")
        try:
            with tarfile.open(fileobj=stream, mode="r:") as archive:
                manifest = _encoded(plan.delta)
                require(_member(archive, "manifest.json", len(manifest)) == manifest, "Archived delta manifest differs")
                for name, identity in sorted(plan.delta["writes"].items()):
                    data = _member(archive, "payload/" + name, identity["bytes"])
                    require(sha256(data) == identity["sha256"], "Archived delta payload differs")
                require(archive.next() is None, "Archived delta has extra members")
        except tarfile.TarError as error:
            raise ValueError("Malformed archived delta") from error


def replay_grade(
    directory: Path,
    task: dict[str, Any],
    baseline: bytes,
    submitted: bytes,
    graded: dict[str, Any],
    inventory: dict[str, str],
) -> None:
    """Reconcile the archived native evidence before accepting a control summary."""

    def evidence(name: str) -> bytes:
        path = owned(directory / name)
        data = raw(path)
        inventory[str(path)] = sha256(data)
        return data

    def record(name: str) -> dict[str, Any]:
        value = strict_json(evidence(name).decode("utf-8"))
        require(isinstance(value, dict), "Expected a native grading record")
        return value

    require(
        graded["stage"] == "complete"
        and graded["task_sha256"] == sha256((json.dumps(task, sort_keys=True) + "\n").encode())
        and graded["baseline_manifest_sha256"] == task["baseline_manifest_sha256"] == sha256(baseline)
        and graded["submission_manifest_sha256"] == sha256(submitted),
        "Grader task or capture differs from the control",
    )
    plan = plan_handoff(baseline, submitted)
    archive = owned(directory / "delta.tar")
    verify_archive(archive, plan, graded["archive_sha256"])
    inventory[str(archive)] = graded["archive_sha256"]
    seal = {**plan.delta, "archive_sha256": graded["archive_sha256"]}
    rebuilt = evidence("reconstruction.native.json")
    counts = {key: plan.submission[key] for key in ("file_count", "directory_count", "total_bytes")}
    for observed, expected in (
        (record("handoff.json"), {**seal, "status": "handoff_sealed"}),
        (strict_json(rebuilt), {**seal, **counts, "status": "grader_tree_rebuilt"}),
    ):
        require(
            json.dumps(observed, sort_keys=True) == json.dumps(expected, sort_keys=True),
            "Reconstruction receipt or handoff differs from the captures",
        )
    native = record("execution.json")
    command = _publisher_command(task, native)
    mapped = record("publisher.json")
    require(
        all(type(row["uid"]) is int and row["uid"] > 0 for row in (native, mapped))
        and native["python_safe_path"] is task["python_safe_path"]
        and native["imports"] == expected_imports(task, plan.submission)
        and mapped["versions"] == task["scorer"]["versions"],
        "Archived grader runtime differs from the frozen task",
    )
    if "python_environment" in task:
        prepared = record("dependencies.native.json")
        versions = {row["project"]: row["version"] for row in task["python_environment"]["wheels"]}
        require(
            prepared["python_version"] == task["python_environment"]["python_version"]
            and prepared["versions"] == versions
            and prepared["base_interpreter_unchanged"] is True
            and prepared["inventory"] == record("dependencies-after.native.json"),
            "Archived Python dependencies changed",
        )
    if "go_environment" in task:
        require(
            record("go-setup.native.json")["proxy"] == record("go-proxy-after.native.json"),
            "Archived Go proxy changed",
        )
    verdict = mapped["verdict"]
    publisher = evidence("publisher-result.json")
    require(
        publisher == (json.dumps(verdict, sort_keys=True) + "\n").encode()
        and verdict["details"]["test_command"] == command,
        "Archived publisher verdict or command differs",
    )
    profile = asset(task["inventory"])
    requires_handoff = strict_json(profile)["schema_version"] == 2
    try:
        replay = verify_result(
            inventory=profile,
            console=evidence("pytest.stdout.native"),
            junit=evidence("pytest.xml.native"),
            publisher=publisher,
            exit_code=native["exit_code"],
            timed_out=native["timed_out"],
            submission_manifest=submitted if requires_handoff else None,
            handoff_result=rebuilt if requires_handoff else None,
        )
    except ParseError as error:
        raise ValueError("Malformed archived pytest XML") from error
    require(
        json.dumps(replay, sort_keys=True) == json.dumps(record("admission.json"), sort_keys=True)
        and graded["score"] == replay["score"]
        and graded["status"] == ("task_passed" if replay["score"] >= task["min_pass_rate"] else "task_failed")
        and graded["native_counts"] == {key: replay[key] for key in ("passed", "failed", "skipped", "errors", "total")},
        "Stored grade differs from replayed evidence",
    )


def control(
    name: str,
    directory: Path,
    positive: dict[str, Any],
    inventory: dict[str, str],
    task: dict[str, Any],
    local: LocalCatalog | None = None,
    calibration: Calibration = CALIBRATIONS[PROFILE],
) -> dict[str, Any]:
    attempt = directory / "attempt"
    summary, plan, result, transport = (
        document(path)
        for path in (
            directory / "summary.json",
            directory / "plan.json",
            attempt / "result.json",
            directory / "transport.json",
        )
    )
    require(summary["passed"] is True, "The control producer reported failure: " + name)
    require(
        (result["stage"], result["status"], result["score"]) == calibration.cases[name],
        "Wrong control outcome: " + name,
    )
    require(
        all(type(value) is int and value == 0 for value in (summary["model_requests"], transport["model_requests"])),
        "Model results are not scripted controls",
    )
    require(result["score"] is None or type(result["score"]) is float, "Control score must be a native numeric score")
    require(
        summary["authentication"] == "none" and summary["credential_binding_released"] is True, "Wrong credential path"
    )
    require(
        transport["listener_stopped"] is True and not transport["errors"], "Control transport did not close cleanly"
    )
    require(transport["fallback_requests"] == 0, "Unexpected fallback route")
    require(
        all(
            row.get("authorization_present") is False and row.get("authentication") == "none"
            for row in transport["requests"]
        ),
        "Control sent an authorization header",
    )
    require(set(plan) == set(positive) and plan["schema_version"] == 3, "Control plan schema differs")
    require(plan["execution_source_sha256"] == execution_sources(), "Control execution sources changed")
    require(anonymous(plan["provider"]), "Control is not the qualified anonymous IPv4 route")
    stable = (
        "partition",
        "condition",
        "model",
        "reasoning_effort",
        "storage_limits",
        "interventions",
        "baseline_collection",
    )
    require(all(plan[key] == positive[key] for key in stable), "Controls do not share one frozen profile")
    expected_deadline = 5 if name == "timeout" else 90
    if calibration.task == GO_TASK and name in {"edited", "isolation"}:
        expected_deadline = GO_BUILD_CONTROL_SECONDS
    require(plan["time_limit_seconds"] == expected_deadline, "Control deadline differs")
    require(plan["write_io_limit_bytes"] == (1 if name == "budget" else 1024**3), "Control write budget differs")
    for key, entry in input_assets(plan).items():
        asset(entry)
        require(entry["sha256"] == input_assets(positive)[key]["sha256"], "Control assets differ: " + key)
        remember(Path(entry["path"]), inventory)
    require(sha256(raw(attempt / "plan.json")) == sha256(raw(directory / "plan.json")), "Archived control plan differs")
    require(raw(attempt / "attempt.json") == raw(attempt / "result.json"), "Control lifecycle and result disagree")
    if name != "preflight-space":
        require(result["execution_source_sha256"] == execution_sources(), "Attempt sources differ")
        require(result["plan_sha256"] == sha256(raw(directory / "plan.json")), "Attempt plan digest differs")
        if local is not None:
            local_catalog_control(attempt, local, inventory)
    required = (
        {"plan.json", "setup-space.json"}
        if name == "preflight-space"
        else ATTEMPT_EVIDENCE - {"collection/result.json", "grading/result.json"}
    )
    if name in {"edited", "unchanged", "isolation"}:
        required = ATTEMPT_EVIDENCE
    if calibration.task == GO_TASK and name != "preflight-space":
        required = required | {LAUNCHER_EVIDENCE}
    allowed = ATTEMPT_EVIDENCE | {LAUNCHER_EVIDENCE}
    require(
        isinstance(result["evidence_sha256"], dict) and required <= result["evidence_sha256"].keys() <= allowed,
        "Native evidence set is incomplete or unexpected",
    )
    for relative, expected in result["evidence_sha256"].items():
        path = checked_path(attempt / relative)
        require(
            path.is_relative_to(attempt) and sha256(raw(path)) == expected,
            "Native evidence digest differs: " + relative,
        )
        remember(path, inventory)
    for relative in (
        "summary.json",
        "implementation.py.txt",
        "plan.json",
        "transport.json",
        "space-injections.json",
        "attempt/result.json",
        "attempt/attempt.json",
    ):
        remember(directory / relative, inventory)
    injections_path = directory / "space-injections.json"
    injections = strict_json(raw(injections_path).decode("utf-8"))
    require(
        isinstance(injections, list)
        and len(injections) == summary["space_injections"]
        and all(row["real_disk_pressure_created"] is False for row in injections),
        "Space injections differ",
    )
    if name == "preflight-space":
        require(not (attempt / "process.json").exists() and transport["posts"] == 0, "Preflight launched a subject")
        require(
            document(attempt / "setup-space.json")["termination_reason"] == "free_space_limit" and injections,
            "Wrong preflight fault",
        )
        return {"case": name, "stage": result["stage"], "status": result["status"], "score": None}
    process = document(attempt / "process.json")
    require(
        process["windows_job"] is True
        and process["assigned_before_resume"] is True
        and process["kill_on_close"] is True
        and type(process["job_active_processes_after_cleanup"]) is int
        and process["job_active_processes_after_cleanup"] == 0,
        "Owned subject cleanup is not established",
    )
    require(
        process["job_memory_limit_bytes"] == 2 * 1024**3
        and process["active_process_limit"] == 32
        and process["output_limit_bytes"] == 8 * 1024**2
        and process["explicit_environment"] is True
        and process["wall_time_limit_seconds"] == plan["time_limit_seconds"],
        "Native resource profile differs",
    )
    verify_active_process_limit_observation(process)
    verify_write_io_budget(process, plan["write_io_limit_bytes"])
    transcript = raw(attempt / "transcript.jsonl")
    events = parse_events(transcript, allow_truncated_final=result["status"] == "harness_error")
    if name in {"edited", "unchanged", "isolation"}:
        require(
            process["exit_code"] == 0
            and process["termination_reason"] is None
            and any(event["type"] == "turn.completed" for event in events),
            "Native turn did not complete",
        )
        counts = calibration.unchanged_counts if name == "unchanged" else calibration.edited_counts
        graded = document(attempt / "grading/result.json")
        require(type(graded["score"]) is float, "Native grader score must be numeric")
        require(
            all(type(value) is int for value in graded["native_counts"].values())
            and all(type(value) is int for value in result["native_counts"].values()),
            "Native counts must be integers",
        )
        require(
            graded["native_counts"] == result["native_counts"] == counts and graded["score"] == result["score"],
            "Original native scorer counts differ",
        )
        require(
            graded["task_id"] == calibration.task
            and graded["execution_source_sha256"] == source_hashes()
            and graded["model_requests"] == 0,
            "Native grader profile differs",
        )
        require(
            result["grading_result_sha256"] == result["evidence_sha256"]["grading/result.json"],
            "Control grading digest differs",
        )
        baseline_path = owned(Path(plan["baseline_collection"]) / "result.json")
        baseline = raw(baseline_path)
        inventory[str(baseline_path)] = sha256(baseline)
        replay_grade(attempt / "grading", task, baseline, raw(attempt / "collection/result.json"), graded, inventory)
        if name != "unchanged":
            (command,) = successful_commands(transcript, expected_count=1)
            output = tool_output(directory, inventory, transport["posts"]).intersection(
                command["aggregated_output"].splitlines()
            )
            require(
                set(calibration.tool_markers) <= output,
                "Prepared tools, imports or edits did not execute",
            )
            if name == "isolation":
                require(
                    summary["native_integrated_isolation_observed"] is True
                    and "NATIVE_INTEGRATED_ISOLATION_VERIFIED" in output,
                    "Integrated isolation probe did not execute",
                )
                if calibration.task == GO_TASK:
                    require(
                        "NATIVE_GO_REFERENCE_ACCESS_DENIED" in output,
                        "Go isolation did not verify that the subject lacks reference access",
                    )
    else:
        require(not (attempt / "grading").exists(), "Interrupted control reached grading")
        if name == "truncated":
            require(
                process["exit_code"] != 0
                and process["termination_reason"] is None
                and any(
                    event["type"] == "turn.failed" and "stream closed before response.completed" in json.dumps(event)
                    for event in events
                ),
                "Native incomplete-stream fault not observed",
            )
            path = directory / "response-1.native.sse"
            require(b"event: response.completed" not in raw(path), "Control stream was not truncated")
            remember(path, inventory)
        elif name == "budget":
            require(
                process["termination_reason"] == "write_io_limit" and process["job_write_io_bytes"] > 1,
                "Native write limit did not trip",
            )
        elif name == "accounting":
            require(
                process["termination_reason"] == "resource_observation_error"
                and process["write_io_observation_error"]
                == {"api": "QueryInformationJobObject", "information_class": 8, "winerror": 5},
                "Wrong accounting fault",
            )
        elif name == "logical":
            observation = document(attempt / "final-storage.json")
            require(
                observation["termination_reason"] == "workspace_logical_bytes_limit"
                and observation["logical_bytes"] > plan["storage_limits"]["max_workspace_bytes"],
                "Wrong logical-size fault",
            )
        elif name in {"space", "spaceerror"}:
            reason = "free_space_limit" if name == "space" else "storage_observation_error"
            require(
                process["termination_reason"] == process["space_budget"]["termination_reason"] == reason and injections,
                "Wrong active-space fault",
            )
            if name == "spaceerror":
                require(process["space_budget"]["observation_error"]["winerror"] == 5, "Wrong native space error")
        elif name == "timeout":
            require(
                process["termination_reason"] == "timeout"
                and result["timed_out"] is True
                and summary["timeout_tool_marker_observed"] is True,
                "Timeout did not interrupt a running tool",
            )
            observations = summary["native_tool_process_observations"]
            require(
                summary["native_tool_process_stopped"] is True
                and isinstance(observations, list)
                and len(observations) == 1,
                "Actual timed-out tool termination is not established",
            )
            observed = observations[0]
            ProcessIdentity(observed["pid"], observed["creation_filetime"])
            require(
                observed.get("seen_running") is True and observed.get("stopped") is True and "error" not in observed,
                "Timed-out tool identity or cleanup countercontrol failed",
            )
    return {"case": name, "stage": result["stage"], "status": result["status"], "score": result["score"]}


def verify_go_calibration(admitted: dict[str, Any]) -> None:
    task, plan, runtime = admitted["task"], admitted["plan"], admitted["runtime"]
    require(
        task["schema_version"] == 4
        and task["source"] == {"repository": "samber/mo", "commit": "35a143a391a281ca954b388bd8c6795ea1ee1955"}
        and task["image_reference"] == GO_IMAGE
        and task["verifier"]["sha256"] == GO_VERIFIER_SHA256
        and task["min_pass_rate"] == 1.0
        and plan["prompt"]["sha256"] == GO_PROMPT_SHA256,
        "Go calibration requires the frozen publisher task, prompt, image and verifier",
    )
    toolchains = runtime.get("toolchains")
    if toolchains is None:
        raise ValueError("Go calibration requires the qualified compiler and module proxy")
    payloads = {item["name"]: item for item in toolchains.payloads()}
    modules = {row["target"]: row["sha256"] for row in task["go_environment"]["modules"]}
    require(
        set(payloads) == {"go", "go-module-proxy"}
        and payloads["go"]["version"] == task["go_environment"]["go_version"]
        and "go" in payloads["go"]["commands"]
        and not payloads["go-module-proxy"]["commands"]
        and {name: row["sha256"] for name, row in payloads["go-module-proxy"]["files"].items()} == modules,
        "Go subject toolchain differs from the frozen developer runtime",
    )


def verify_black_calibration(admitted: dict[str, Any]) -> None:
    task, plan, runtime = admitted["task"], admitted["plan"], admitted["runtime"]
    require(
        task["schema_version"] == 3
        and task["source"] == {"repository": "psf/black", "commit": BLACK_COMMIT}
        and task["source_directory"] == "black"
        and task["baseline_manifest_sha256"] == BLACK_BASELINE_SHA256
        and task["image_reference"] == BLACK_IMAGE
        and task["verifier"]["sha256"] == BLACK_VERIFIER_SHA256
        and task["verifier"]["target"] == "test_mypy_type_checking.py"
        and task["python_safe_path"] is True
        and task["import_paths"] == ["src"]
        and task["grader_user"] == "dev"
        and task["test_timeout_seconds"] == 300
        and task["min_pass_rate"] == 1.0
        and plan["prompt"]["sha256"] == BLACK_PROMPT_SHA256,
        "Black calibration requires the frozen publisher task, prompt, source and verifier",
    )

    def wheel_identities(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            {key: value for key, value in row.items() if key != "path"}
            for row in sorted(rows, key=lambda row: row["project"])
        ]

    environment, scorer = task["python_environment"], task["scorer"]
    portable = {
        "python_environment": {**environment, "wheels": wheel_identities(environment["wheels"])},
        "scorer": {
            "files": {row["target"]: row["sha256"] for row in scorer["files"]},
            "versions": scorer["versions"],
            "wheels": wheel_identities(scorer["wheels"]),
        },
        "inventory": task["inventory"]["sha256"],
    }
    require(
        sha256(json.dumps(portable, sort_keys=True, separators=(",", ":")).encode()) == BLACK_EVALUATION_INPUTS_SHA256,
        "Black calibration requires the frozen grader inventory, scorer and dependency graph",
    )
    dependencies = runtime.get("dependencies")
    if dependencies is None:
        raise ValueError("Black calibration requires the frozen Windows dependency graph")
    require(
        dependencies["import_paths"] == ["src"]
        and dependencies["archive_dir"] is not None
        and sha256(dependencies["raw"]) == BLACK_WINDOWS_DEPENDENCIES_SHA256,
        "Black calibration requires the frozen Windows dependencies and local wheel archive",
    )


def verify(specification: dict[str, Any]) -> dict[str, Any]:
    profile = specification.get("profile")
    calibration = CALIBRATIONS.get(profile) if isinstance(profile, str) else None
    if calibration is None:
        raise ValueError("Unsupported native boundary profile")
    require(
        set(specification) == {"schema_version", "profile", "context_directory", "controls", "execution_source_sha256"}
        and type(specification["schema_version"]) is int
        and specification["schema_version"] == 1,
        "Invalid boundary qualification specification",
    )
    sources = execution_sources()
    admission_sources = admission_source_digest()
    require(specification["execution_source_sha256"] == sources, "Boundary specification sources changed")
    directories = specification["controls"]
    require(
        isinstance(directories, dict) and set(directories) == set(calibration.cases),
        "The complete control matrix is required",
    )
    paths = {name: owned(path) for name, path in directories.items()}
    require(len(set(paths.values())) == len(calibration.cases), "Control directories must be distinct")
    positive_path = paths["edited"] / "plan.json"
    admitted = load_plan(positive_path)
    positive = admitted["plan"]
    require(
        admitted["task"]["id"] == calibration.task
        and positive["schema_version"] == 3
        and positive["partition"] == "development"
        and positive["condition"] == "default"
        and positive["interventions"] == [],
        "Unsupported calibration task",
    )
    if profile == GO_PROFILE:
        verify_go_calibration(admitted)
    elif profile == BLACK_PROFILE:
        verify_black_calibration(admitted)
    context = owned(specification["context_directory"])
    context_report = check_context(context)
    if context_report["ok"] is not True:
        raise ValueError("Native context qualification failed. " + ". ".join(context_report["errors"]))
    record = document(context / "qualification.json")
    require(
        checked_path(Path(record["cli"])) == admitted["runtime"]["cli"]
        and checked_path(Path(record["python"])) == admitted["runtime"]["python"],
        "Context and control runtimes differ",
    )
    inventory: dict[str, str] = {}
    for name in (*CONTEXT_EVIDENCE_NAMES, "qualification.json"):
        remember(context / name, inventory)
    local = admitted["runtime"].get("local_catalog")
    if local is not None:
        remember(Path(local.location), inventory)
    results = [
        control(name, paths[name], positive, inventory, admitted["task"], local, calibration)
        for name in calibration.cases
    ]
    require(execution_sources() == sources, "Boundary sources changed during qualification")
    require(admission_source_digest() == admission_sources, "Boundary admission sources changed during qualification")
    return {
        "profile": profile,
        "execution_boundary_qualified": True,
        "model_transport_qualified": False,
        "model_efficacy_established": False,
        "model_inferences": 0,
        "counted_model_trials": 0,
        **({"local_catalog_sha256": local.sha256} if local is not None else {}),
        "execution_source_sha256": sources,
        "admission_source_sha256": admission_sources,
        "controls": results,
        "context_checks": len(record["checks"]),
        "positive_plan": positive,
        "input_sha256": inventory,
        "scope": f"Serial Windows anonymous Responses development calibration for {calibration.task} and its declared runtime.",
    }


def qualify(specification: Path, output: Path) -> dict[str, Any]:
    specification, output = owned(specification), owned(output)
    require(not output.exists(), "Qualification output must be new")
    frozen = raw(specification)
    validation = verify(document(specification))
    require(raw(specification) == frozen, "Boundary specification changed during qualification")
    declared = document(specification)
    protected = [owned(declared["context_directory"]), *(owned(path) for path in declared["controls"].values())]
    require(
        not any(Path(path).is_relative_to(output) for path in validation["input_sha256"])
        and not any(output.is_relative_to(path) for path in protected),
        "Qualification output overlaps control evidence",
    )
    output.mkdir(parents=True)
    (output / "specification.json").write_bytes(frozen)
    report = {"schema_version": 1, "specification_sha256": sha256(frozen), "validation": validation}
    write_json(output / "qualification.json", report)
    return report


def check(output: Path) -> dict[str, Any]:
    output = owned(output)
    record = document(output / "qualification.json")
    require(
        set(record) == {"schema_version", "specification_sha256", "validation"}
        and type(record["schema_version"]) is int
        and record["schema_version"] == 1,
        "Invalid boundary receipt",
    )
    require(
        sha256(raw(output / "specification.json")) == record["specification_sha256"],
        "Boundary specification digest differs",
    )
    current = verify(document(output / "specification.json"))
    require(current == record["validation"], "Boundary qualification evidence changed")
    return current


@dataclass(frozen=True)
class QualifiedNativeTrial:
    plan_sha256: str
    receipt_sha256: str
    profile: str
    receipt_path: Path
    input_sha256: tuple[tuple[str, str], ...]
    admission_source_sha256: str
    archive_sizes: tuple[tuple[str, int], ...] = ()


class SkillDiscoveryMismatch(ValueError):
    """Distinguish a failed live baseline in a trial's message-free error record."""


def _live_inventory(context: Path, expected_digest: str) -> dict[str, Any]:
    """Recheck host discovery without sending a prompt or retaining personal skill names."""
    report = check_inventory(context, discovery_only=True)
    require(report.get("context_sha256") == expected_digest, "Discovery used a different context")
    require(report.get("mode") == "discovery", "Expected prompt-free discovery")
    expected = {
        "observed_fixture_entrypoints": 3,
        "discovered_outside_watched_trees": 0,
        "outside_enabled_before_controls": 0,
        "prompt_requests": 0,
        "model_inferences": 0,
    }
    if not (
        report.get("ok") is True
        and report.get("initial_discovery_empty") is True
        and all(type(report.get(key)) is int and report[key] == value for key, value in expected.items())
    ):
        raise SkillDiscoveryMismatch(
            "Native skill discovery must start empty, observe three fixtures and return to empty. "
            "Use a clean worker and run qualify_skill_inventory.py --qualification CONTEXT --check-discovery."
        )
    return {key: report[key] for key in ("context_sha256", "initial_discovery_empty", *expected)}


def verify_binding(qualification: QualifiedNativeTrial) -> dict[str, Any]:
    """Verify frozen evidence and independently observe the live inventory at each boundary."""
    require(admission_source_digest() == qualification.admission_source_sha256, "Boundary admission source changed")
    receipt = raw(qualification.receipt_path)
    require(sha256(receipt) == qualification.receipt_sha256, "Boundary receipt changed")
    specification = raw(qualification.receipt_path.with_name("specification.json"))
    require(sha256(specification) == strict_json(receipt)["specification_sha256"], "Boundary specification changed")
    context = owned(strict_json(specification)["context_directory"])
    context_key = str(owned(context / "qualification.json"))
    inputs = dict(qualification.input_sha256)
    require(context_key in inputs, "Discovery context missing from boundary evidence")
    require(sha256(raw(context / "qualification.json")) == inputs[context_key], "Discovery context changed")
    observation = _live_inventory(context, inputs[context_key])
    require(admission_source_digest() == qualification.admission_source_sha256, "Admission changed during discovery")
    require(raw(qualification.receipt_path) == receipt, "Boundary receipt changed during discovery")
    require(
        raw(qualification.receipt_path.with_name("specification.json")) == specification,
        "Boundary specification changed during discovery",
    )
    sizes = dict(qualification.archive_sizes)
    for path, expected in qualification.input_sha256:
        source = owned(path)
        if path in sizes:
            require(source.stat().st_size == sizes[path], "Boundary evidence changed: " + path)
            with source.open("rb") as stream:
                actual = _archive_digest(stream, sizes[path])
        else:
            actual = sha256(raw(source))
        require(actual == expected, "Boundary evidence changed: " + path)
    return observation


def admit(plan_path: Path, qualification: Path) -> QualifiedNativeTrial:
    receipt = owned(qualification) / "qualification.json"
    frozen = raw(receipt)
    validation = check(qualification)
    admitted = load_plan(plan_path)
    plan, positive = admitted["plan"], validation["positive_plan"]
    require(
        plan["schema_version"] == 3 and plan["partition"] == "development" and anonymous(plan["provider"]),
        "Profile permits anonymous development only",
    )
    for key in ("model", "reasoning_effort", "storage_limits", "write_io_limit_bytes", "baseline_collection"):
        require(plan[key] == positive[key], "Trial differs from the qualified profile: " + key)
    for key in ("task", "subject_runtime", "grader_runtime"):
        require(plan[key]["sha256"] == positive[key]["sha256"], "Trial uses an unqualified asset: " + key)
    if validation["profile"] == GO_PROFILE:
        require(plan["prompt"]["sha256"] == GO_PROMPT_SHA256, "Go trial uses an unqualified publisher prompt")
    elif validation["profile"] == BLACK_PROFILE:
        require(plan["prompt"]["sha256"] == BLACK_PROMPT_SHA256, "Black trial uses an unqualified publisher prompt")
    require(raw(receipt) == frozen, "Boundary receipt changed during admission")
    return QualifiedNativeTrial(
        admitted["plan_sha256"],
        sha256(frozen),
        validation["profile"],
        receipt,
        tuple(sorted(validation["input_sha256"].items())),
        validation["admission_source_sha256"],
        tuple((p, owned(p).stat().st_size) for p in validation["input_sha256"] if Path(p).name == "delta.tar"),
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--specification", type=Path)
    mode.add_argument("--check", type=Path, metavar="QUALIFICATION_DIRECTORY")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--json", action="store_true", help="Include the full qualification validation envelope")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.check:
            require(args.output is None, "Check mode does not write output")
            validation = check(args.check)
        else:
            require(args.output is not None, "Qualification requires --output")
            validation = qualify(args.specification, args.output)["validation"]
        report = {
            "ok": True,
            **{
                key: validation[key]
                for key in (
                    "profile",
                    "execution_boundary_qualified",
                    "model_transport_qualified",
                    "model_inferences",
                    "counted_model_trials",
                )
            },
            "controls": len(validation["controls"]),
            "context_checks": validation["context_checks"],
        }
        if args.json:
            report["validation"] = validation
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
        report = {"ok": False, "errors": [str(error)], "model_inferences": 0}
    print(json.dumps(report, sort_keys=True))
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
