"""Prepare source-bound excerpts for optional native frontend component controls."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fenced(text: str, heading: str) -> str:
    section = text.split(heading, 1)[1]
    return section.split("```typescript\n", 1)[1].split("```", 1)[0]


def source_module(coding: Path, frontend: Path) -> str:
    code = coding.read_text(encoding="utf-8")
    ui = frontend.read_text(encoding="utf-8")
    fetch = fenced(code, "### Error Handling").split("// FAIL:", 1)[0].strip()
    query = fenced(ui, "### Async Data Fetching Hook").split("// Usage", 1)[0].strip()
    sort = re.search(r"return (.+\.sort\([^\n]+)", fenced(ui, "### Memoization"))
    issues = re.search(r"details: (error\.[A-Za-z]+)", fenced(code, "### Input Validation"))
    if sort is None or issues is None:
        raise ValueError("Pinned excerpt anchors changed; review rather than guessing")
    return (
        "import { useState, useEffect, useCallback, useRef } from 'react';\n"
        "import { z } from 'zod';\n"
        + fetch
        + "\nexport { fetchData };\n"
        + query
        + "\nexport function sorted(markets: { volume: number }[]) {\n  return "
        + sort.group(1)
        + ";\n}\n"
        + "export function invalidIssues() {\n"
        + "  try { z.string().parse(42); } catch (error) {\n"
        + "    if (error instanceof z.ZodError) return "
        + issues.group(1)
        + ";\n    throw error;\n  }\n  return [];\n}\n"
    )


def modules() -> tuple[dict[str, str], dict[str, str]]:
    locked = ROOT / "included/improved/skills"
    sources = {
        "locked-coding": locked / "coding-standards-current/provenance/original-SKILL.md",
        "locked-frontend": locked / "frontend-patterns-current/provenance/original-SKILL.md",
        "upstream-coding": HERE / "fixtures/coding-standards-upstream.SKILL.md",
        "upstream-frontend": HERE / "fixtures/frontend-patterns-upstream.SKILL.md",
        "maintained-coding": locked / "coding-standards-current/references/contracts.ts",
        "maintained-frontend": locked / "frontend-patterns-current/references/request.ts",
    }
    prepared = {
        "locked": source_module(sources["locked-coding"], sources["locked-frontend"]),
        "upstream": source_module(sources["upstream-coding"], sources["upstream-frontend"]),
        "maintained": sources["maintained-coding"].read_text(encoding="utf-8")
        + "\n"
        + sources["maintained-frontend"].read_text(encoding="utf-8"),
    }
    bindings = {path.relative_to(ROOT).as_posix(): digest(path) for path in sources.values()}
    bindings.update(
        {
            path.relative_to(ROOT).as_posix(): digest(path)
            for path in (
                HERE / "contract.json",
                HERE / "controls.mjs",
                HERE / "lifecycle.mjs",
                HERE / "prepare.py",
                HERE / "run_native.py",
                HERE / "package.json",
                HERE / "package-lock.json",
            )
        }
    )
    return prepared, bindings


def environment_errors(result: dict, root: Path) -> list[str]:
    """Cross-check published versions and counts against the captured inputs."""
    lock = root / "package-lock.json"
    audit = root / "native/npm-audit.json"
    try:
        manifest = json.loads((root / "package.json").read_bytes())
        packages = json.loads(lock.read_bytes())["packages"]
        metadata = json.loads(audit.read_bytes())["metadata"]
        direct = manifest["dependencies"]
        node = manifest["engines"]["node"]
        count = len(packages) - 1  # Exclude the root project.
        if (
            packages[""]["dependencies"] != direct
            or packages[""]["engines"]["node"] != node
            or any(packages[f"node_modules/{name}"]["version"] != direct[name] for name in direct)
        ):
            return ["Dependency lock differs from the declared frontend toolchain"]
        expected = {
            "node_version": f"v{node}",
            "npm_version": manifest["packageManager"].removeprefix("npm@"),
            "direct_versions": direct,
            "locked_packages": count,
            "lockfile_sha256": digest(lock),
            "known_advisories": metadata["vulnerabilities"]["total"],
        }
        if metadata["dependencies"]["total"] != count or digest(audit) != result.get("npm_audit_sha256"):
            return ["npm audit capture missing, changed or inconsistent with the dependency lock"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ["Incomplete or invalid frontend dependency evidence"]
    recorded = result.get("environment")
    if not isinstance(recorded, dict):
        return ["Missing frontend environment"]
    return [
        f"Frontend environment differs: {key}"
        for key, value in expected.items()
        if type(recorded.get(key)) is not type(value) or recorded[key] != value
    ]


def outcomes(report: object, required: set[str]) -> dict[str, bool] | None:
    """Reject missing, repeated or malformed observations before reducing to a map."""
    if not isinstance(report, dict) or report.get("measurement_kind") != "component_contract_controls":
        return None
    rows = report.get("results")
    if not isinstance(rows, list) or not required or len(rows) != len(required):
        return None
    observed = {}
    for row in rows:
        if not isinstance(row, dict) or type(row.get("passed")) is not bool:
            return None
        name = row.get("id")
        if not isinstance(name, str) or name not in required or name in observed:
            return None
        observed[name] = row["passed"]
    return observed


LIFECYCLE_CHECKS = [
    "StrictMode cleanup and stale result guard",
    "key clears previous data",
    "non-Error rejection preserved",
    "disable aborts and clears state",
    "disabled refetch is a no-op",
    "abort listener refresh takes precedence",
    "stale rejection leaves successor loading",
    "unmount aborts active work",
]


def valid_lifecycle(report: object) -> bool:
    """Require the complete maintained-only qualification, separate from comparative controls."""
    return isinstance(report, dict) and report.get("passed") is True and report.get("assertions") == LIFECYCLE_CHECKS


def valid_process(receipt: object, code: int) -> bool:
    """Check execution and cleanup independently of the recorded digest."""
    return (
        isinstance(receipt, dict)
        and type(receipt.get("exit_code")) is int
        and receipt["exit_code"] == code
        and receipt.get("windows_job") is True
        and receipt.get("kill_on_close") is True
        and receipt.get("real_interpreter_gated_before_site") is True
        and "termination_reason" in receipt
        and receipt["termination_reason"] is None
        and type(receipt.get("active_processes_after_cleanup")) is int
        and receipt["active_processes_after_cleanup"] == 0
    )


def validate_result(result: dict, bindings: dict[str, str], artifact_root: Path = HERE) -> list[str]:
    errors = environment_errors(result, artifact_root)
    if result.get("input_sha256") != bindings:
        errors.append("Published control inputs changed")
    if (
        result.get("measurement_kind") != "component_contract_controls"
        or result.get("agent_performance_claim") is not False
    ):
        errors.append("Component evidence cannot claim agent performance")
    contract = json.loads((artifact_root / "contract.json").read_text(encoding="utf-8"))
    ids = set(contract["requirements"])
    arms = result.get("arms", {})
    if set(arms) != {"locked", "upstream", "maintained"}:
        errors.append("Exactly three source-bound arms required")
    for arm, record in arms.items():
        if arm not in {"locked", "upstream", "maintained"}:
            continue
        path = artifact_root / "native" / (arm + "-controls.json")
        if not path.is_file() or digest(path) != record.get("controls_sha256"):
            errors.append(f"{arm}: native controls missing or changed")
            continue
        raw = json.loads(path.read_text(encoding="utf-8"))
        observed = outcomes(raw, ids)
        if observed is None:
            errors.append(f"{arm}: every declared contract needs one boolean result")
            continue
        summary = record.get("results")
        if (
            observed != summary
            or any(type(value) is not bool for value in summary.values())
            or type(record.get("passed")) is not int
            or sum(observed.values()) != record["passed"]
        ):
            errors.append(f"{arm}: summary differs from native observations")
        compile_log = artifact_root / "native" / (arm + "-compile.log")
        if not compile_log.is_file() or digest(compile_log) != record.get("compile_log_sha256"):
            errors.append(f"{arm}: compiler evidence missing or changed")
        process = artifact_root / "native" / (arm + "-process.json")
        if not process.is_file() or digest(process) != record.get("process_sha256"):
            errors.append(f"{arm}: native process evidence missing or changed")
        else:
            receipts = json.loads(process.read_text(encoding="utf-8"))
            compiler_exit = record.get("typecheck_exit_code")
            expected = {"compile": compiler_exit, "controls": 0}
            if arm == "maintained":
                expected.update({"strict-options": 0, "lifecycle": 0})
            if (
                type(compiler_exit) is not int
                or not isinstance(receipts, dict)
                or receipts.keys() != expected.keys()
                or any(not valid_process(receipts[key], code) for key, code in expected.items())
            ):
                errors.append(f"{arm}: invalid process or cleanup evidence")
    lifecycle = artifact_root / "native/lifecycle.json"
    if not lifecycle.is_file() or digest(lifecycle) != result.get("lifecycle_sha256"):
        errors.append("Lifecycle qualification missing or changed")
    elif not valid_lifecycle(json.loads(lifecycle.read_text(encoding="utf-8"))):
        errors.append("Lifecycle qualification failed")
    return errors


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, help="New directory inside the provisioned dependency workspace")
    parser.add_argument("--check", action="store_true", help="Verify the published result's exact inputs")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    prepared, bindings = modules()
    if args.check:
        result = json.loads((HERE / "result.json").read_text(encoding="utf-8"))
        errors = validate_result(result, bindings)
        print(json.dumps({"errors": errors}))
        return int(bool(errors))
    if args.workspace is None:
        raise SystemExit("--workspace or --check is required")
    workspace = args.workspace.resolve()
    if workspace.exists():
        raise SystemExit("Workspace already exists; preserve previous evidence")
    for name in ("package.json", "package-lock.json"):
        source = workspace.parent / name
        if not source.is_file() or digest(source) != digest(HERE / name):
            raise SystemExit(f"{name} differs from the qualified cohort")
    workspace.mkdir()
    for name, content in prepared.items():
        (workspace / (name + ".mts")).write_text(content, encoding="utf-8", newline="\n")
    (workspace / "inputs.json").write_text(json.dumps(bindings, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"workspace": str(workspace), "arms": sorted(prepared)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
