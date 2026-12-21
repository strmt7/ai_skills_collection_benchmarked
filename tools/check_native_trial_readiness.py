#!/usr/bin/env python3
"""Check official CLI account/quota/model metadata without starting a model trial."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from _lib_b.io_utils import write_json
from _native_trial_plan import ROOT, archive_sources, execution_sources, load_plan
from _trial_account_readiness import probe
from _trial_context import TRIAL_PATH_HINT, TrialPathAdmissionError, create_context, temporary_trial_paths
from _trial_provider import validate_provider
from _trial_signin import home_identity, shared_skills_populated
from _windows_appcontainer import checked_path

SUMMARY_FIELDS = (
    "schema_version",
    "scope",
    "status",
    "stage",
    "eligible",
    "model",
    "reasoning_effort",
    "reasons",
    "model_inferences",
    "global_instruction_entries_present",
    "profile_context_issues",
    "whole_model_trial_boundary_qualified",
    "error_type",
    "error_code",
    "hint",
)


def run(plan_path: Path, output: Path, *, require_clean_profile: bool = False) -> dict[str, Any]:
    """Admit frozen inputs, run one model-free check and retain sanitized evidence.

    Parameters
    ----------
    plan_path : Path
        Source-bound native plan declaring an admitted CLI and sign-in profile.
    output : Path
        New evidence directory separate from the plan, source and runtime.
    require_clean_profile : bool
        Reject observed profile issues before sign-in and after each completed check.

    Returns
    -------
    dict
        Readiness decision, process evidence and exact implementation inputs.

    Raises
    ------
    ValueError
        If plan, runtime, sign-in or evidence paths fail admission.
    OSError
        If a required input or evidence file cannot be accessed.
    """
    admitted = load_plan(plan_path)
    plan, runtime = admitted["plan"], admitted["runtime"]
    provider = validate_provider(plan["provider"])
    if provider.get("authentication") != "codex_signin":
        raise ValueError("This readiness check requires official CLI sign-in")
    output = checked_path(output)
    home = checked_path(Path(provider["codex_home"]))
    protected = [home, *runtime["roots"], plan_path.resolve(), *[ROOT / name for name in execution_sources()]]
    if output.exists() or any(output.is_relative_to(path) or path.is_relative_to(output) for path in protected):
        raise ValueError("Readiness evidence must be new and separate from protected inputs")
    if output.is_relative_to(ROOT) and not output.is_relative_to(ROOT / ".venv"):
        raise ValueError("Review readiness evidence outside tracked source before publication")
    if home_identity(str(home)) != home_identity(provider["codex_home"]):
        raise ValueError("The selected sign-in home changed during path admission")
    output.mkdir(parents=True)
    archive_sources(output / "sources", plan["execution_source_sha256"])
    with temporary_trial_paths() as (workspace, controller_home):
        workspace.mkdir()
        context = create_context(controller_home, workspace, runtime["cli"], runtime["python"], runtime["roots"])
        report = probe(
            context, provider, plan["model"], plan["reasoning_effort"], require_clean_profile=require_clean_profile
        )
    if plan["execution_source_sha256"] != execution_sources():
        report.update(status="harness_error", eligible=False, error_type="SourceChanged")
    report.update(plan_sha256=admitted["plan_sha256"], execution_source_sha256=plan["execution_source_sha256"])
    write_json(output / "readiness.json", report)
    return report


def _check_shared_skills() -> dict[str, Any]:
    """Screen a Windows worker without inspecting a sign-in profile or admitting a trial."""
    report: dict[str, Any] = {
        "schema_version": 1,
        "scope": "windows_shared_skills_only",
        "eligible": False,
        "model_inferences": 0,
    }
    try:
        populated = shared_skills_populated()
    except (OSError, ValueError, RuntimeError) as error:
        report.update(
            status="harness_error",
            error_type=type(error).__name__,
            error_code="shared_skills_check_failed",
            hint="Check that the Windows worker profile and shared skills directory are accessible.",
        )
    else:
        if populated is None:
            report.update(status="harness_error", error_code="windows_profile_unavailable", hint="Run on Windows.")
        elif populated:
            report.update(
                status="ineligible",
                reasons=["shared_user_skills_not_empty"],
                hint="Use a dedicated Windows worker. Leave existing shared skills intact.",
            )
        else:
            report.update(status="clear", hint="Continue with the source-bound plan and --require-clean-profile.")
    return report


def _process_container_present() -> bool:
    """Check the Windows API contract used by the pinned MXC SDK, without starting a container."""
    import ctypes
    import sys

    if sys.platform != "win32":
        raise RuntimeError("Requires Windows")
    # Match the SDK's PCSTR and one-byte BOOLEAN. Load only from System32.
    query = ctypes.WinDLL("kernelbase.dll", winmode=0x800).IsApiSetImplemented
    query.argtypes = [ctypes.c_char_p]
    query.restype = ctypes.c_bool
    return bool(query(b"api-win-appmodel-processmodel~securityenvironment"))


def _check_worker() -> dict[str, Any]:
    """Report independent worker prerequisites without granting admission."""
    shared = _check_shared_skills()
    try:
        present = _process_container_present()
    except (AttributeError, OSError, RuntimeError):
        platform_status = "harness_error"
    else:
        platform_status = "clear" if present else "ineligible"
    checks = {"shared_skills": shared["status"], "process_container_api": platform_status}
    status = next(level for level in ("harness_error", "ineligible", "clear") if level in checks.values())
    return {
        "schema_version": 1,
        "scope": "windows_worker_prerequisites",
        "status": status,
        "checks": checks,
        "eligible": False,
        "model_inferences": 0,
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the readiness command parser.

    Returns
    -------
    argparse.ArgumentParser
        Parser for the plan, evidence directory and console output format.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", type=Path)
    mode.add_argument(
        "--check-worker", action="store_true", help="Screen Windows process container support and shared skills"
    )
    mode.add_argument(
        "--check-shared-skills",
        action="store_true",
        help="Screen Windows shared skill discovery without account access",
    )
    parser.add_argument("--output", type=Path, help="New evidence directory required with --plan")
    parser.add_argument(
        "--require-clean-profile",
        action="store_true",
        help="Reject global instructions, user rules or a populated skills directory before and after account checks",
    )
    parser.add_argument("--summary", action="store_true", help="Print only the decision and actionable diagnostics")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Print the readiness outcome and return its mapped exit status.

    Parameters
    ----------
    argv : list of str or None
        Arguments to parse. None reads the process argument list.

    Returns
    -------
    int
        Zero for eligible inputs or a clear preliminary check, one for a rejected profile or metadata, and two
        for an incomplete check or setup failure.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.check_shared_skills or args.check_worker:
        if args.output is not None or args.require_clean_profile:
            parser.error("--output and --require-clean-profile require --plan")
        screening = _check_worker() if args.check_worker else _check_shared_skills()
        print(json.dumps(screening, sort_keys=True))
        return {"clear": 0, "ineligible": 1, "harness_error": 2}[screening["status"]]
    if args.output is None:
        parser.error("--plan requires --output")
    try:
        report = run(args.plan, args.output, require_clean_profile=args.require_clean_profile)
    except (OSError, ValueError, RuntimeError) as error:
        report = {
            "schema_version": 1,
            "status": "harness_error",
            "eligible": False,
            "error_type": type(error).__name__,
            "model_inferences": 0,
            "error_code": "readiness_setup_failed",
            "hint": (
                TRIAL_PATH_HINT
                if isinstance(error, TrialPathAdmissionError)
                else "Use an admitted runtime and a fresh source-bound native plan. See docs/native-benchmark-controller.md."
            ),
        }
    console = report
    if args.summary:
        console = {name: report[name] for name in SUMMARY_FIELDS if name in report}
    print(json.dumps(console, sort_keys=True))
    return {"eligible": 0, "ineligible": 1, "harness_error": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
