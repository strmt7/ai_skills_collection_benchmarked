"""Replay both arms' recorded PHP-CS-Fixer drafts against ordinary tests. No inference or hidden grader."""

from __future__ import annotations

import argparse
import tarfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import audit_muse_installed as audit
import muse_installed as study
from _muse_draft_feedback import Draft, prepare, review_request
from _muse_pair import encode, read_model, sha256
from _native_benchmark_runtime import write_json
from _swebench_controls import controls
from _swebench_editor import InvalidEdit, render
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _windows_appcontainer import checked_path
from report_muse_installed import PLANS

# Hash of the task -> records_sha256 map only. No grades enter the runner.
RECORDS = "13d284ddce9c64a83dd0ed4a5a79d4d826c5a696b43dc0e220325257cd99fe02"
MODULES = (
    "replay_muse_drafts",
    "_muse_draft_feedback",
    "qualify_muse_feedback",
    "audit_muse_installed",
    "_native_benchmark_runtime",
)


@dataclass(frozen=True)
class Attempt:
    task: str
    condition: str
    draft: Draft | None
    status: str
    final_patch_sha256: str | None
    same_patch: bool
    base_review: bytes

    def record(self) -> dict[str, Any]:
        return {
            "task": self.task,
            "condition": self.condition,
            "status": self.status,
            "draft": self.draft.record() if self.draft else None,
            "final_patch_sha256": self.final_patch_sha256,
            "same_patch": self.same_patch,
            "base_review_sha256": sha256(self.base_review),
        }


def attempt(trial: study.Study, condition: str, answers: list[bytes]) -> Attempt:
    lookup, draft, review = answers
    _, shown, _ = trial.task.context(condition, lookup)
    files = trial.task.files
    prepared, status = prepare(draft, files, shown)
    base_review = trial.task.request(condition, [lookup, draft])
    final, _, _ = trial.task.submission(condition, [lookup, draft, review])
    try:
        patch, changed = render(final, files, shown)
    except InvalidEdit:
        return Attempt(trial.plan["task"], condition, prepared, status, None, False, base_review)
    same = prepared is not None and prepared.matches(patch, changed)
    return Attempt(trial.plan["task"], condition, prepared, status, sha256(patch), same, base_review)


def reconstruct(args: argparse.Namespace) -> tuple[list[Attempt], dict[str, Any]]:
    """Rebuild the whole assigned cohort before accepting any execution."""
    protocol, assignments, cases = study.cohort(PLANS)
    digest = protocol["package_manifest_sha256"]
    menu = study.guides(args.package, args.installed, study.publisher.ROOT, digest)
    model = read_model(args.model_file)
    runs = []
    attempts = []
    records = {}
    for key, expected in protocol["plans"].items():
        run = checked_path(args.sessions / key)
        archive = checked_path(args.archives / (key + ".tar.gz"))
        trial = study.build(key, cases[key], assignments[key]["first"], menu, digest, args.parquet, archive, model)
        answers, _, info = audit.replay(run, trial, expected)
        records[key] = info["records_sha256"]
        runs.append((run, len(answers), records[key]))
        for offset in range(0, len(answers), len(study.STAGES)):
            arm = trial.plan["schedule"][offset]["condition"]
            attempts.append(attempt(trial, arm, answers[offset : offset + len(study.STAGES)]))
    if sha256(encode(records)) != RECORDS:
        raise ValueError("Record inventory changed")
    audit.verify_sequence(runs)
    return attempts, cases


def plan(attempts: list[Attempt]) -> dict[str, Any]:
    return {
        "scope": "installed_draft_replay",
        "protocol_sha256": PLANS,
        "records_sha256": RECORDS,
        "implementation": {name: sha256(Path(__file__).with_name(name + ".py").read_bytes()) for name in MODULES},
        "attempts": [item.record() for item in attempts],
    }


def run_tests(attempts: list[Attempt], cases: dict[str, Any], runtimes: Path, output: Path) -> list[dict[str, Any]]:
    """Capture both checkouts for every applicable draft before interpreting any test logs."""
    logs: list[dict[str, Path] | None] = []
    for item in attempts:
        if item.draft is None:
            logs.append(None)
            continue
        case = cases[item.task]
        runtime = checked_path(runtimes / item.task / "runtime.json")
        engine = study.repair.environment(output / item.task / item.condition, runtime, case)
        logs.append(controls(engine("ordinary"), case["inputs"]["base_commit"], item.draft.runner, item.draft.patch))
    reports: list[dict[str, Any]] = []
    for item, paths in zip(attempts, logs, strict=True):
        result = None
        request = item.base_review
        if item.draft is not None:
            if paths is None:
                raise ValueError("Missing draft execution")
            request, result = review_request(
                item.base_review, item.draft, paths["unchanged"].read_bytes(), paths["reference"].read_bytes()
            )
        reports.append(
            {"attempt_sha256": sha256(encode(item.record())), "review_sha256": sha256(request), "tests": result}
        )
    return reports


def execute(args: argparse.Namespace) -> dict[str, Any]:
    attempts, cases = reconstruct(args)
    inventory = plan(attempts)
    digest = sha256(encode(inventory))
    if args.operation == "plan":
        return {"plan_sha256": digest, "plan": inventory}
    if args.expect_plan != digest:
        raise ValueError("Unreviewed draft plan")
    output = checked_path(args.output)
    if not output.is_relative_to(study.publisher.ROOT / ".venv"):
        raise ValueError("Expected private output")
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "plan.json", inventory)
    results = run_tests(attempts, cases, args.runtimes, output)
    write_json(output / "observations.json", results)
    return {
        "plan_sha256": digest,
        "assigned": len(attempts),
        "observed": sum(result["tests"] is not None for result in results),
        "same_patch": sum(item.same_patch for item in attempts),
        "observations_sha256": sha256(encode(results)),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    for name in ("sessions", "archives", "model-file", "package", "installed", "parquet"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--json", action="store_true")
    commands = parser.add_subparsers(dest="operation", required=True, parser_class=ReportParser)
    commands.add_parser("plan", help="Verify every recorded response and list the exact draft plan")
    run = commands.add_parser("run", help="Test the reviewed drafts in separate disposable checkouts")
    run.add_argument("--expect-plan", required=True)
    run.add_argument("--runtimes", type=Path, required=True)
    run.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = execute(args)
    except (*REPORT_ERRORS, RuntimeError, AttributeError, tarfile.TarError):
        print('{"ok":false}' if args.json else "Incomplete draft replay.")
        return 1
    print(encode({"ok": True, **result} if args.json else result).decode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
