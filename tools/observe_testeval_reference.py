"""Observe a public TestEval reference call in isolation, separately from grading."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from _native_benchmark_runtime import DockerClient, write_json
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _windows_appcontainer import checked_path
from collect_testeval_submission import (
    ROOT,
    TEST_PREAMBLE,
    capture_directory,
    load_profile,
    object_from,
    read_asset,
    reference_task,
    report_file,
    run_stage,
    stage_environment,
)
from defusedxml import ElementTree as SafeXML
from grade_testeval_submission import (
    EVIDENCE_ERRORS,
    XPASS_PLUGIN,
    is_digest,
    load_test_snippets,
    pytest_outcome,
    sha256,
    snippet_module,
)
from validate_testeval_calibration import read_evidence

# The plugin runs only in the isolated reference container. Capture the original
# code object before pytest imports any submitted test modules.
OBSERVER = b"""
import sys
from under_test import Solution as _Provided

_target = getattr(_Provided, METHOD).__code__

@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_call(item):
    seen = False

    def observe(frame, event, arg):
        nonlocal seen
        if event == "call" and frame.f_code is _target:
            seen = True

    previous = sys.getprofile()
    if previous is not None:
        item.user_properties.append(("testeval.reference", "unknown"))
        return (yield)
    sys.setprofile(observe)
    try:
        return (yield)
    finally:
        intact = sys.getprofile() is observe
        sys.setprofile(previous)
        value = ("observed" if seen else "unobserved") if intact else "unknown"
        item.user_properties.append(("testeval.reference", value))
"""


def plugin(method: str) -> bytes:
    """Bind the call observer to a single method of the selected reference."""
    if not method.isidentifier():
        raise ValueError("Invalid reference method")
    return XPASS_PLUGIN + OBSERVER.replace(b"METHOD", ascii(method).encode("ascii"))


def case_observations(report: bytes) -> tuple[str, ...]:
    """Keep target-call observations aligned with the validated JUnit case order."""
    root = SafeXML.fromstring(report.decode("utf-8"), forbid_dtd=True)
    markers = []
    for case in root.iter("testcase"):
        props = case.findall("./properties/property[@name='testeval.reference']")
        called = case.findall("./properties/property[@name='testeval.call']")
        if not called and not props:
            markers.append("unknown")
            continue
        if len(props) != 1 or len(called) != 1 or props[0].get("value") not in ("observed", "unobserved", "unknown"):
            raise ValueError("Inconsistent reference observations")
        markers.append(props[0].attrib["value"])
    return tuple(markers)


def observations(report: bytes) -> dict[str, int]:
    """Count call markers in a validated JUnit inventory without returning case text."""
    markers = case_observations(report)
    return {key: markers.count(key) for key in ("observed", "unobserved", "unknown")}


def feedback(output: Path, capture: dict[str, Any]) -> dict[str, Any]:
    """Return bounded public diagnostics. Never forward test names, source or traceback text."""
    stage = capture["stage"]
    if stage["junit"] is not None and stage["junit"]["file"] != "reference.xml":
        raise ValueError("Unexpected reference report")
    result, cases = pytest_outcome(
        output, stage, capture["reference_sha256"], capture["tests_sha256"], None, require_plugin=True
    )
    status = result["status"]
    if cases is None:
        return {"status": status, "calls": None}
    if any(case.partition(".")[0].partition("::")[0] != snippet_module(1) for case in cases):
        raise ValueError("Unexpected reference test module")
    xml = read_asset(output / "reference.xml", stage["junit"]["sha256"])
    return {"status": status, "calls": observations(xml)}


def revision_prompt(result: dict[str, Any]) -> str:
    """Format one public retry without forwarding raw reports or infrastructure errors."""
    status = result["status"]
    calls = result["calls"]
    if status == "pytest_incomplete" and calls is None:
        detail = "Pytest could not complete the run. Call counts are unavailable."
    elif status in {"passed", "test_failed", "pytest_case_error", "pytest_case_skipped", "pytest_unexpected_pass"}:
        fields = {"observed", "unobserved", "unknown"}
        if (
            not isinstance(calls, dict)
            or set(calls) != fields
            or any(type(n) is not int or n < 0 for n in calls.values())
            or not 1 <= sum(calls.values()) <= 100_000
        ):
            raise ValueError("Invalid reference call counts")
        detail = (
            f"Pytest status = {status}. During the test body, the runner observed the supplied method "
            f"in {calls['observed']} case(s), did not observe it in {calls['unobserved']} case(s), "
            f"and could not determine this for {calls['unknown']} case(s)."
        )
    else:
        raise ValueError("No usable reference feedback")
    return (
        "I ran your previous reply against the supplied implementation. "
        + detail
        + " Review the original request and return your complete final test as Python source only."
    )


def observe(
    task_id: int,
    tests: Path,
    tests_sha256: str,
    assets: Path,
    runtime: Path,
    output: Path,
    *,
    followup: bool = False,
) -> dict[str, Any]:
    """Execute one exact reply against the public reference. No defect files enter this stage."""
    output = capture_directory(checked_path(output))
    if any(output.is_relative_to(checked_path(source)) for source in (assets, runtime, tests)):
        raise ValueError("Keep observations separate from frozen inputs")
    raw = read_evidence(checked_path(tests))
    if sha256(raw) != tests_sha256:
        raise ValueError("Submission differs from the frozen tests digest")
    snippets = load_test_snippets(raw)
    if len(snippets) != 1:
        raise ValueError("Expected one unedited reply")
    profile_raw, profile, selection = load_profile(followup=followup)
    task = reference_task(profile, selection, task_id, assets)
    reference = task["code"].encode()
    observer = plugin(task["func_name"])
    payload = {
        "stage/under_test.py": reference,
        "stage/_testeval_outcomes.py": observer,
        f"stage/{snippet_module(1)}.py": TEST_PREAMBLE + snippets[0].encode(),
    }
    environment, dependencies = stage_environment(profile, assets, runtime)
    output.mkdir(parents=True)
    client = DockerClient(ROOT, output / "client", runtime)
    termination, code, xml = run_stage(client, output, "reference", payload, dependencies, environment)
    capture = {
        "schema_version": 1,
        "task_id": task_id,
        "profile_sha256": sha256(profile_raw),
        "reference_sha256": sha256(reference),
        "observer_sha256": sha256(observer),
        "tests_sha256": tests_sha256,
        "stage": {
            "program_sha256": sha256(reference),
            "subject_suite_sha256": tests_sha256,
            "termination": termination,
            "exit_code": code,
            "junit": report_file(output, "reference.xml", xml),
        },
    }
    write_json(output / "capture.json", capture)
    digest = sha256(read_evidence(output / "capture.json"))
    return {"capture_sha256": digest, "feedback": feedback(output, capture)}


def replay(
    task_id: int, tests_sha256: str, assets: Path, output: Path, digest: str, *, followup: bool = False
) -> dict[str, Any]:
    """Reconstruct feedback against independent controller digests without a model or Docker."""
    if not is_digest(digest) or not is_digest(tests_sha256):
        raise ValueError("Expected frozen digests")
    output = checked_path(output)
    raw = read_asset(output / "capture.json", digest)
    capture = object_from(raw)
    profile_raw, profile, selection = load_profile(followup=followup)
    task = reference_task(profile, selection, task_id, assets)
    if (
        type(capture.get("schema_version")) is not int
        or capture["schema_version"] != 1
        or type(capture.get("task_id")) is not int
        or capture["task_id"] != task_id
        or capture["profile_sha256"] != sha256(profile_raw)
        or capture["reference_sha256"] != sha256(task["code"].encode())
        or capture["observer_sha256"] != sha256(plugin(task["func_name"]))
        or capture["tests_sha256"] != tests_sha256
    ):
        raise ValueError("Observation identity mismatch")
    return {"capture_sha256": digest, "feedback": feedback(output, capture)}


def build_parser() -> argparse.ArgumentParser:
    """Select a public task, frozen reply digest and new or retained evidence."""
    parser = ReportParser(description=__doc__)
    parser.add_argument("--task-id", type=int, required=True)
    parser.add_argument("--followup", action="store_true")
    parser.add_argument("--tests-sha256", required=True)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--prompt", action="store_true", help="Include the bounded follow-up message")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--tests", type=Path, help="Single-reply tests.json")
    mode.add_argument("--check", metavar="CAPTURE_SHA256", help="Replay the retained observation offline")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Print controller receipt and fixed-vocabulary feedback separately."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if (args.runtime is None) != (args.tests is None):
        parser.error("--runtime is required exactly when using --tests")
    try:
        if args.check is not None:
            result = replay(
                args.task_id, args.tests_sha256, args.assets, args.output, args.check, followup=args.followup
            )
        else:
            result = observe(
                args.task_id,
                args.tests,
                args.tests_sha256,
                args.assets,
                args.runtime,
                args.output,
                followup=args.followup,
            )
        if args.prompt:
            result["prompt"] = revision_prompt(result["feedback"])
    except (*REPORT_ERRORS, *EVIDENCE_ERRORS, RuntimeError):
        print(json.dumps({"ok": False, "error": "Invalid or unavailable TestEval observation"}))
        return 1
    print(json.dumps({"ok": True, **result}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
