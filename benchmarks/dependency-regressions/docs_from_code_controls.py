#!/usr/bin/env python3
"""Reproduce source-bound Python documentation extractor defects in isolation."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = Path(
    "included/skills/by-category/documents-spreadsheets-presentations/"
    "reddit-verified-gtm-registry/docs-from-code/scripts/extract_py.py"
)
FIXTURE_NAME = "docs_from_code_fixture.py"
REPORTABLE_STATUSES = (
    "completed",
    "infrastructure_error",
    "execution_error",
    "worker_error",
    "timeout",
    "output_limit",
    "invalid_response",
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def signature_matches(signature: str) -> bool:
    expected = (
        'def sample(name: str = "x", /, count: int = 1, *args: str, flag: bool = False, **kwargs: int) -> str: pass'
    )
    try:
        actual = ast.parse(f"{signature}:\n    pass\n").body[0]
        reference = ast.parse(expected).body[0]
    except (IndexError, SyntaxError, ValueError):
        return False
    return (
        isinstance(actual, ast.FunctionDef)
        and isinstance(reference, ast.FunctionDef)
        and actual.returns is not None
        and reference.returns is not None
        and actual.name == reference.name
        and ast.dump(actual.args) == ast.dump(reference.args)
        and ast.dump(actual.returns) == ast.dump(reference.returns)
    )


def assess(result: dict[str, Any]) -> dict[str, bool]:
    """Check observed values against independently specified desired behavior."""
    cases = result["cases"]
    return {
        "flask_routes": Counter((route["method"], route["path"]) for route in cases["flask"]["routes"])
        == Counter({("GET", "/users"): 1, ("POST", "/users"): 1}),
        "false_decorator": cases["false_decorator"]["routes"] == [],
        "fastapi_mount": Counter((route["method"], route["path"]) for route in cases["fastapi_mount"]["routes"])
        == Counter({("GET", "/api/v1/users"): 1}),
        "invalid_source": cases["invalid_source"]["exit_code"] != 0 and not cases["invalid_source"]["output_exists"],
        "signature": signature_matches(cases["signature"]["signature"]),
    }


def valid_cases(cases: Any) -> bool:
    """A missing observation or crashed extractor is not a reproduced defect."""
    if not isinstance(cases, dict) or set(cases) != {
        "flask",
        "false_decorator",
        "fastapi_mount",
        "invalid_source",
        "signature",
    }:
        return False
    for name, case in cases.items():
        if (
            not isinstance(case, dict)
            or type(case.get("exit_code")) is not int
            or type(case.get("output_exists")) is not bool
        ):
            return False
        if case["exit_code"] < 0:
            return False
        if name != "invalid_source" and (case["exit_code"] != 0 or not case["output_exists"]):
            return False
        if not isinstance(case.get("signature"), str) or not isinstance(case.get("routes"), list):
            return False
        for route in case["routes"]:
            if not isinstance(route, dict) or not all(isinstance(route.get(key), str) for key in ("method", "path")):
                return False
    return True


def failure_reason(invocation: dict[str, Any], result: Any) -> str | None:
    """Use only fixed labels in diagnostics. Worker output and runtime logs can contain private data."""
    if invocation.get("cleanup_verified") is not True:
        return "cleanup"
    checks = invocation.get("isolation_checks")
    if checks is not None and (not isinstance(checks, dict) or checks.get("passed") is not True):
        return "isolation"
    if invocation.get("status") != "completed":
        return "invocation"
    if checks is None:
        return "isolation"
    if (
        not isinstance(result, dict)
        or result.get("platform") != "linux"
        or type(result.get("uid")) is not int
        or result["uid"] != 65534
        or result.get("temporary_directory_removed") is not True
        or type(result.get("provider_calls")) is not int
        or result["provider_calls"] != 0
    ):
        return "fixture"
    return None if valid_cases(result.get("cases")) else "cases"


def run_controls(root: Path, fixture: Path) -> dict[str, Any]:
    """Run the immutable original and fail if observed baseline behavior changes."""
    sys.path.insert(0, str(root / "tools"))
    try:
        from isolated_python import run_isolated
    finally:
        sys.path.pop(0)

    original = root / ORIGINAL
    before = {"original": digest(original), "fixture": digest(fixture)}
    with tempfile.TemporaryDirectory(prefix="docs-from-code-control-") as directory:
        stage = Path(directory)
        shutil.copyfile(original, stage / "original.py")
        shutil.copyfile(fixture, stage / "candidate.py")
        invocation = run_isolated(stage, ["original.py", "candidate.py"], {}, timeout=45)
    if before != {"original": digest(original), "fixture": digest(fixture)}:
        raise ValueError("control inputs changed during execution")
    response = invocation.get("candidate_response")
    result = response.get("result", {}) if isinstance(response, dict) else {}
    reason = failure_reason(invocation, result)
    if reason:
        status = invocation.get("status")
        return {
            "schema_version": 1,
            "evidence_class": "documentation-extractor-control-failure",
            "source_sha256": before["original"],
            "fixture_sha256": before["fixture"],
            "agent_efficacy_scored": False,
            "reproduced_all_five_defects": False,
            "failure": {
                "reason": reason,
                "status": status if status in REPORTABLE_STATUSES else "unknown",
                "container_created": "container_id" in invocation,
                "inspection_complete": "isolation_checks" in invocation,
                "setup_complete": "setup_elapsed_seconds" in invocation,
                "runtime_observed": "runtime_elapsed_seconds" in invocation,
                "cleanup_verified": invocation.get("cleanup_verified") is True,
            },
        }
    desired_behavior = assess(result)
    return {
        "schema_version": 1,
        "evidence_class": "original-python-documentation-extractor-contract-controls",
        "reproduced_all_five_defects": not any(desired_behavior.values()),
        "desired_behavior_passed": desired_behavior,
        "source_sha256": before["original"],
        "fixture_sha256": before["fixture"],
        "invocation": invocation,
        "agent_efficacy_scored": False,
        "scope": "Original source and synthetic local fixtures; no AI, provider or deployed framework benchmark.",
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New receipt; never overwritten")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.output.exists():
        raise ValueError("receipt already exists")
    result = run_controls(ROOT, Path(__file__).with_name(FIXTURE_NAME))
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    if "failure" in result:
        print(json.dumps(result["failure"]))
        return 1
    print(
        json.dumps(
            {"reproduced_all_five_defects": result["reproduced_all_five_defects"], "agent_efficacy_scored": False}
        )
    )
    return int(not result["reproduced_all_five_defects"])


if __name__ == "__main__":
    raise SystemExit(main())
