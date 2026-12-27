"""Qualify and replay installed skill selection on previously exposed SWE-bench Multilingual issues."""

from __future__ import annotations

import argparse
import re
import tarfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import muse_repair as repair
import muse_transfer as transfer
import qualify_swebench_multilingual as publisher
from _muse_installed import Guide, Repair, guides
from _muse_pair import ARMS, encode, options, pinned, read_model, sha256
from _native_benchmark_runtime import write_json
from _swebench_controls import export_sources
from _swebench_editor import select, sources
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

PRIOR = "643a84042e860a86248f876599008b8c8c24f954c11d210bc94c8f94be80f69e"
PROTOCOL = transfer.DIRECTORY.parent / "muse-installed/plans.json"
STAGES = ("navigate", "draft", "review")
MODULES = (
    "_muse_installed",
    "_muse_pair",
    "_swebench_editor",
    "_swebench_navigation",
    "_swebench_controls",
    "audit_muse_isolation",
    "muse_installed",
    "muse_repair",
    "muse_transfer",
    "package_skills",
    "qualify_swebench_multilingual",
)


@dataclass(frozen=True)
class Study:
    plan: dict[str, Any]
    task: Repair

    def body(self, index: int, answers: list[bytes]) -> bytes:
        """Take only the current arm's contiguous prefix. No prior task or other condition is forwarded."""
        if index != len(answers) or not 0 <= index < len(self.plan["schedule"]):
            raise ValueError("Invalid response prefix")
        slot = self.plan["schedule"][index]
        start = index - index % len(STAGES)
        return self.task.request(slot["condition"], answers[start:index])

    def advance(self, run: Path, position: int) -> dict[str, Any]:
        if position not in (2, 3, 5, 6):
            raise ValueError("Invalid dependent request")
        directory = run / "paired"
        replies, audit = repair.serial(directory, run, self.plan, position - 1, self.body)
        data = self.body(position - 1, replies)
        with checked_path(directory / f"{position:03}.request.json").open("xb") as stream:
            stream.write(data)
        return {"prefix_sha256": audit["records_sha256"], "request_sha256": sha256(data), "position": position}

    def save(self, directory: Path) -> None:
        directory.mkdir(parents=True)
        for slot in self.plan["schedule"]:
            if slot["stage"] == "navigate":
                data = self.task.request(slot["condition"], [])
                if sha256(data) != slot["request_sha256"]:
                    raise ValueError("Preview changed")
                (directory / f"{slot['position']:03}.request.json").write_bytes(data)
        (directory / "plan.json").write_bytes(encode(self.plan))


def build(
    key: str,
    case: dict[str, Any],
    first: str,
    menu: dict[str, Guide],
    manifest: str,
    parquet: Path,
    archive: Path,
    model: str,
) -> Study:
    if case["observed"]["holds"] or first not in ARMS:
        raise ValueError("Unassigned issue")
    base = case["inputs"]["base_commit"]
    issue = repair.project_issue(parquet, key, base, case["issue_sha256"])
    files = sources(archive, case["source_sha256"])
    if len(files) != case["source_count"]:
        raise ValueError("Source inventory drift")
    task = Repair(issue, files, menu, options(model))
    schedule: list[dict[str, Any]] = []
    for arm in ARMS if first == "default" else ARMS[::-1]:
        for stage in STAGES:
            pos = len(schedule) + 1
            slot: dict[str, Any] = {"position": pos, "condition": arm, "stage": stage}
            if stage == "navigate":
                slot["request_sha256"] = sha256(task.request(arm, []))
            else:
                slot["depends_on"] = pos - 1
            schedule.append(slot)
    plan = {
        "schema_version": 1,
        "scope": "exposed_development_replay",
        "task": key,
        "base_commit": base,
        "issue_sha256": case["issue_sha256"],
        "archive_sha256": case["source_sha256"],
        "prior_assignments_sha256": PRIOR,
        "package_manifest_sha256": manifest,
        "offers": [menu[name].record() for name in sorted(menu)],
        "sources": {name: sha256(Path(__file__).with_name(name + ".py").read_bytes()) for name in MODULES},
        "options": task.options,
        "schedule": schedule,
        "primary": "submitted_and_publisher_resolved",
        "attempts_per_stage": 1,
    }
    return Study(plan, task)


def cohort(digest: str) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Retain the complete earlier allocation including environmental holds and condition order."""
    allocation, cases = transfer.cohort(PRIOR)
    protocol = strict_json(pinned(PROTOCOL, digest))
    plans = protocol["plans"]
    eligible = [k for k in cases if allocation["assignments"][k] is not None]
    if (
        protocol["schema_version"] != 1
        or list(plans) != eligible
        or any(
            not re.fullmatch("[0-9a-f]{64}", digest)
            for digest in (protocol["package_manifest_sha256"], *plans.values())
        )
        or len(set(plans.values())) != len(eligible)
    ):
        raise ValueError("Missing or repeated assignment")
    return protocol, allocation["assignments"], cases


def execute(args: argparse.Namespace) -> dict[str, Any]:
    protocol, assignments, cases = cohort(args.manifest_sha256)
    expected = protocol["plans"][args.task]
    case = cases[args.task]
    pins = case["inputs"]
    run = checked_path(args.run)
    directory = run / "paired"
    if args.operation == "freeze" and run.exists():
        raise ValueError("Expected new run")
    manifest = protocol["package_manifest_sha256"]
    menu = guides(args.package, args.installed, publisher.ROOT, manifest)
    if args.operation in ("freeze", "grade"):
        engine = repair.environment(args.output, args.runtime, case)
        archive = export_sources(engine("base"), pins["base_commit"])
    else:
        archive = args.archive
    trial = build(
        args.task,
        case,
        assignments[args.task]["first"],
        menu,
        manifest,
        args.parquet,
        archive,
        read_model(args.model_file),
    )
    digest = sha256(encode(trial.plan))
    if digest != expected:
        raise ValueError("Unreviewed plan")
    result: dict[str, Any] = {"task": args.task, "scope": trial.plan["scope"], "plan_sha256": digest}
    if args.operation == "advance":
        return {**result, **trial.advance(run, args.position)}
    if args.operation != "freeze":
        answers, audit = repair.serial(directory, run, trial.plan, len(trial.plan["schedule"]), trial.body)
        result["isolation"] = audit
        if args.operation == "audit":
            return result
        if audit["records_sha256"] != args.records_sha256:
            raise ValueError("Unreviewed records")
    visible = select(trial.task.issue, trial.task.files)
    spec, result["controls"] = repair.recheck(engine, args.parquet, args.task, case, trial.task.files, visible)
    if args.operation == "freeze":
        trial.save(directory)
    else:
        results = {}
        for i in (0, len(STAGES)):
            arm = trial.plan["schedule"][i]["condition"]
            reply, shown, info = trial.task.submission(arm, answers[i : i + len(STAGES)])
            outcome = repair.trial(engine(arm), spec, pins, reply, trial.task.files, shown, "Muse")
            results[arm] = {**info, **outcome}
            write_json(args.output / f"{arm}.json", results[arm])
        result["results"] = results
    write_json(args.output / "result.json", result)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--task", choices=publisher.TRANSFER_CASES, required=True)
    parser.add_argument("--manifest-sha256", required=True, help="Digest of the published study protocol")
    for name in ("run", "package", "installed", "parquet", "model-file"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--json", action="store_true")
    ops = parser.add_subparsers(dest="operation", required=True)
    for name in ("freeze", "grade", "advance", "audit"):
        sub = ops.add_parser(name)
        if name in ("freeze", "grade"):
            sub.add_argument("--runtime", type=Path, required=True)
            sub.add_argument("--output", type=Path, required=True)
        else:
            sub.add_argument("--archive", type=Path, required=True)
        if name == "grade":
            sub.add_argument("--records-sha256", required=True)
        if name == "advance":
            sub.add_argument("--position", type=int, choices=(2, 3, 5, 6), required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = execute(args)
    except (*REPORT_ERRORS, RuntimeError, AttributeError, tarfile.TarError):
        print('{"ok":false}' if args.json else "Unqualified or incomplete installed skill trial.")
        return 1
    print(encode({"ok": True, **result}).decode() if args.json else "Verified. Use --json for the receipt.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
