"""Replay a preregistered Muse repair study with independent navigation and native controls."""

from __future__ import annotations

import argparse
import re
import tarfile
from pathlib import Path
from typing import Any

import muse_repair as repair
import qualify_swebench_multilingual as publisher
from _muse_pair import ARMS, encode, options, pinned, read_model, sha256
from _native_benchmark_runtime import write_json
from _swebench_controls import export_sources
from _swebench_editor import select, sources
from _swebench_navigation import navigate, navigation_prompt
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path
from muse_navigation import Assignment, request

DIRECTORY = publisher.ROOT / "benchmarks/agent-effectiveness/development/muse-repair-v3"
GUIDE = DIRECTORY / "coordinated-change/SKILL.md"
MANIFEST = DIRECTORY / "plans.json"
REPORT = publisher.TRANSFER_REPORT


def cohort(manifest_sha256: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Check all assignments before letting a single task proceed. Never drop a held task from the inventory."""
    plan = strict_json(pinned(MANIFEST, manifest_sha256))
    cases = strict_json(pinned(REPORT, plan["controls_sha256"]))["cases"]
    assignments = plan["assignments"]
    if tuple(cases) != publisher.TRANSFER_CASES or tuple(assignments) != tuple(cases):
        raise ValueError("Unexpected task population")
    eligible = 0
    guided = 0
    seen = set()
    for key, case in cases.items():
        slot = assignments[key]
        if case["observed"]["holds"]:
            if slot is not None:
                raise ValueError("Unqualified environment")
            continue
        if not isinstance(slot, dict) or slot["first"] not in ARMS:
            raise ValueError("Missing assignment")
        digest = slot["plan_sha256"]
        if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest) or digest in seen:
            raise ValueError("Invalid or repeated plan")
        seen.add(digest)
        guided += slot["first"] == "collection"
        eligible += 1
    if not eligible or abs(2 * guided - eligible) > 1:
        raise ValueError("Unbalanced assignment")
    return plan, cases


def prepare(
    task: str, case: dict[str, Any], protocol: dict[str, Any], parquet: Path, archive: Path, model: str
) -> Assignment:
    """Bind the base projection, the tested guide and every request-building module to this observation."""
    if case["observed"]["holds"]:
        raise ValueError("Held control")
    base = case["inputs"]["base_commit"]
    issue = repair.project_issue(parquet, task, base, case["issue_sha256"])
    files = sources(archive, case["source_sha256"])
    if len(files) != case["source_count"]:
        raise ValueError("Source inventory drift")
    guide = pinned(GUIDE, protocol["guide_sha256"]).decode()
    preview = navigation_prompt(issue, files)
    settings = options(model)
    first = protocol["assignments"][task]["first"]
    if first not in ARMS:
        raise ValueError("Unexpected first condition")
    schedule: list[dict[str, Any]] = []
    for arm in ARMS if first == "default" else ARMS[::-1]:
        digest = sha256(request(settings, arm, preview, guide))
        pos = len(schedule) + 1
        schedule.append({"condition": arm, "position": pos, "stage": "navigate", "request_sha256": digest})
        schedule.append({"condition": arm, "position": pos + 1, "stage": "edit", "depends_on": pos})
    modules = (
        "_muse_pair",
        "_swebench_editor",
        "_swebench_navigation",
        "muse_navigation",
        "muse_transfer",
        "muse_repair",
        "audit_muse_isolation",
        "qualify_swebench_multilingual",
        "_swebench_controls",
    )
    plan = {
        "schema_version": 1,
        "scope": "public_development",
        "task": task,
        "base_commit": base,
        "issue_sha256": case["issue_sha256"],
        "archive_sha256": case["source_sha256"],
        "controls_sha256": protocol["controls_sha256"],
        "guide_sha256": protocol["guide_sha256"],
        "sources": {name: sha256(Path(__file__).with_name(name + ".py").read_bytes()) for name in modules},
        "options": settings,
        "schedule": schedule,
        "primary": "submitted_and_publisher_resolved",
        "attempts_per_stage": 1,
    }
    return Assignment(plan, files, issue, guide, preview)


def execute(args: argparse.Namespace) -> dict[str, Any]:
    protocol, cases = cohort(args.manifest_sha256)
    case = cases[args.task]
    assigned = protocol["assignments"][args.task]
    if assigned is None:
        raise ValueError("Held task")
    run = checked_path(args.run)
    directory = run / "paired"
    pins = case["inputs"]
    if args.operation == "freeze" and run.exists():
        raise ValueError("Use a new private run directory")
    if args.operation in {"freeze", "grade"}:
        engine = repair.environment(args.output, args.runtime, case)
        archive = export_sources(engine("base"), pins["base_commit"])
    else:
        archive = args.archive
    trial = prepare(args.task, case, protocol, args.parquet, archive, read_model(args.model_file))
    digest = sha256(encode(trial.plan))
    if digest != assigned["plan_sha256"]:
        raise ValueError("Unreviewed assignment")
    result: dict[str, Any] = {"task": args.task, "scope": trial.plan["scope"], "plan_sha256": digest}
    if args.operation == "advance":
        return {**result, **trial.advance(directory, run, args.position)}
    if args.operation in {"audit", "grade"}:
        answers, audit = repair.serial(directory, run, trial.plan, 4, trial.body)
        result["isolation"] = audit
        if args.operation == "audit":
            return result
        if audit["records_sha256"] != args.records_sha256:
            raise ValueError("Unreviewed records")
    visible = select(trial.issue, trial.files)
    spec, result["controls"] = repair.recheck(engine, args.parquet, args.task, case, trial.files, visible)
    if args.operation == "freeze":
        trial.save(directory)
    else:
        results = {}
        for i in (0, 2):
            arm = trial.plan["schedule"][i]["condition"]
            shown, stats = navigate(trial.issue, trial.files, answers[i])
            outcome = repair.trial(engine(arm), spec, pins, answers[i + 1], trial.files, shown, "Muse")
            results[arm] = {"navigation": stats, **outcome}
            write_json(args.output / f"{arm}.json", results[arm])
        result["results"] = results
    write_json(args.output / "result.json", result)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--task", choices=publisher.TRANSFER_CASES, required=True)
    parser.add_argument("--manifest-sha256", required=True, help="Precommitted digest of the complete public plan list")
    parser.add_argument("--json", action="store_true")
    for name in ("run", "parquet", "model-file"):
        parser.add_argument("--" + name, type=Path, required=True)
    ops = parser.add_subparsers(dest="operation", required=True)
    for name in ("freeze", "grade"):
        sub = ops.add_parser(name)
        sub.add_argument("--runtime", type=Path, required=True)
        sub.add_argument("--output", type=Path, required=True)
        if name == "grade":
            sub.add_argument("--records-sha256", required=True)
    for name in ("advance", "audit"):
        sub = ops.add_parser(name)
        sub.add_argument("--archive", type=Path, required=True)
        if name == "advance":
            sub.add_argument("--position", type=int, choices=(2, 4), required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = execute(args)
    except (*REPORT_ERRORS, RuntimeError, AttributeError, tarfile.TarError):
        print('{"ok": false}' if args.json else "Unqualified or incomplete transfer study.")
        return 1
    print(encode({"ok": True, **result}).decode() if args.json else "Verified. Use --json for the receipt.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
