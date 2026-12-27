"""Freeze and verify paired source navigation and repair on SWE-bench Multilingual. No inference."""

from __future__ import annotations

import argparse
import tarfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import muse_repair as repair
import qualify_swebench_multilingual as publisher
from _muse_pair import ARMS, encode, options, pinned, read_model, sha256
from _native_benchmark_runtime import write_json
from _swebench_controls import export_sources
from _swebench_editor import prompt, select, sources
from _swebench_navigation import navigate, navigation_prompt
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

GUIDE = publisher.ROOT / "benchmarks/agent-effectiveness/development/muse-repair-v2/coordinated-change/SKILL.md"
GUIDE_SHA256 = "837984cc7a531e801bbf3b5c6cf60f01ca4bdfa3b8054a9d7d489f62aead2f37"
REPORT_SHA256 = "a5623b63edfd021ba1d71551b9c6fa07ebd81c3cbdccf4a3b951b4c9db872af2"
MANIFEST = GUIDE.parent.parent / "plans.json"


def request(settings: dict[str, Any], arm: str, task: str, guide: str) -> bytes:
    if arm not in ARMS or not guide or guide in task:
        raise ValueError("Invalid condition or guide in shared input")
    content = task if arm == "default" else guide + "\n\n" + task
    return encode({**settings, "messages": [{"role": "user", "content": content}]})


@dataclass(frozen=True)
class Assignment:
    plan: dict[str, Any]
    files: dict[str, str]
    issue: str
    guide: str
    preview: str

    def body(self, index: int, answers: list[bytes]) -> bytes:
        """Only a lookup from this arm can affect its edit. Never copy reply text into another message."""
        slot = self.plan["schedule"][index]
        if index % 2:
            if slot["depends_on"] != index or slot["condition"] != self.plan["schedule"][index - 1]["condition"]:
                raise ValueError("Wrong lookup")
            excerpts, _ = navigate(self.issue, self.files, answers[index - 1])
            text = prompt(self.issue, excerpts)
        else:
            text = self.preview
        return request(self.plan["options"], slot["condition"], text, self.guide)

    def save(self, directory: Path) -> None:
        directory = checked_path(directory)
        directory.mkdir(parents=True)
        for i in (0, 2):
            (directory / f"{i + 1:03}.request.json").write_bytes(self.body(i, []))
        (directory / "plan.json").write_bytes(encode(self.plan))

    def advance(self, directory: Path, responses: Path, position: int) -> dict[str, Any]:
        if position not in (2, 4):
            raise ValueError("Expected an edit position")
        replies, audit = repair.serial(directory, responses, self.plan, position - 1, self.body)
        data = self.body(position - 1, replies)
        with checked_path(directory / f"{position:03}.request.json").open("xb") as stream:
            stream.write(data)
        return {"prefix_sha256": audit["records_sha256"], "request_sha256": sha256(data), "position": position}


def build(task: str, case: dict[str, Any], dataset: Path, archive: Path, model: str) -> Assignment:
    base = case["inputs"]["base_commit"]
    issue = repair.project_issue(dataset, task, base, case["issue_sha256"])
    files = sources(archive, case["source_sha256"])
    if len(files) != case["source_count"] or case["observed"]["holds"]:
        raise ValueError("Unqualified task")
    guide = pinned(GUIDE, GUIDE_SHA256).decode()
    preview = navigation_prompt(issue, files)
    settings = options(model)
    order = ARMS[::-1] if publisher.NAVIGATION_CASES.index(task) % 2 else ARMS
    schedule: list[dict[str, Any]] = []
    for arm in order:
        digest = sha256(request(settings, arm, preview, guide))
        pos = len(schedule) + 1
        schedule.append({"condition": arm, "position": pos, "stage": "navigate", "request_sha256": digest})
        schedule.append({"condition": arm, "position": pos + 1, "stage": "edit", "depends_on": pos})
    plan = {
        "schema_version": 1,
        "scope": "public_development",
        "task": task,
        "base_commit": base,
        "issue_sha256": case["issue_sha256"],
        "archive_sha256": case["source_sha256"],
        "controls_sha256": REPORT_SHA256,
        "guide_sha256": GUIDE_SHA256,
        "renderer_sha256": {
            name: sha256(Path(__file__).with_name(name).read_bytes())
            for name in ("_swebench_editor.py", "_swebench_navigation.py", "muse_navigation.py")
        },
        "options": settings,
        "schedule": schedule,
        "primary": "submitted_and_publisher_resolved",
        "attempts_per_stage": 1,
    }
    return Assignment(plan, files, issue, guide, preview)


def execute(args: argparse.Namespace) -> dict[str, Any]:
    task = args.task
    cases = strict_json(pinned(publisher.NAVIGATION_REPORT, REPORT_SHA256))["cases"]
    case = cases[task]
    pins = case["inputs"]
    plans = strict_json(MANIFEST.read_bytes())
    if tuple(cases) != tuple(plans) or tuple(plans) != publisher.NAVIGATION_CASES:
        raise ValueError("Incomplete cohort")
    if args.operation in ("freeze", "grade"):
        engine = repair.environment(args.output, args.runtime, case)
        archive = export_sources(engine("base"), pins["base_commit"])
    else:
        archive = args.archive
    study = build(task, case, args.parquet, archive, read_model(args.model_file))
    digest = sha256(encode(study.plan))
    if digest != plans[task]:
        raise ValueError("Unreviewed plan")
    result: dict[str, Any] = {"task": task, "scope": study.plan["scope"], "plan_sha256": digest}
    if args.operation == "advance":
        return {**result, **study.advance(args.directory, args.responses, args.position)}
    if args.operation != "freeze":
        answers, audit = repair.serial(args.directory, args.responses, study.plan, 4, study.body)
        result["isolation"] = audit
        if args.operation == "audit":
            return result
        if audit["records_sha256"] != args.records_sha256:
            raise ValueError("Unreviewed replies")

    excerpts = select(study.issue, study.files)
    spec, result["controls"] = repair.recheck(engine, args.parquet, task, case, study.files, excerpts)
    if args.operation == "freeze":
        study.save(args.directory)
    else:
        result["results"] = {}
        for i in (0, 2):
            arm = study.plan["schedule"][i]["condition"]
            visible, stats = navigate(study.issue, study.files, answers[i])
            outcome = repair.trial(engine(arm), spec, pins, answers[i + 1], study.files, visible, "Muse")
            row = {"navigation": stats, **outcome}
            write_json(args.output / f"{arm}.json", row)
            result["results"][arm] = row
    write_json(args.output / "result.json", result)
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--task", choices=publisher.NAVIGATION_CASES, required=True)
    parser.add_argument("--json", action="store_true")
    for name in ("directory", "parquet", "model-file"):
        parser.add_argument("--" + name, type=Path, required=True)
    operations = parser.add_subparsers(dest="operation", required=True)
    for name in ("freeze", "advance", "audit", "grade"):
        sub = operations.add_parser(name)
        if name in ("freeze", "grade"):
            sub.add_argument("--runtime", type=Path, required=True)
            sub.add_argument("--output", type=Path, required=True)
        else:
            sub.add_argument("--archive", type=Path, required=True)
        if name != "freeze":
            sub.add_argument("--responses", type=Path, required=True)
        if name == "advance":
            sub.add_argument("--position", type=int, choices=(2, 4), required=True)
        if name == "grade":
            sub.add_argument("--records-sha256", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = execute(args)
    except (*REPORT_ERRORS, RuntimeError, AttributeError, tarfile.TarError):
        print('{"ok": false}' if args.json else "Unqualified or incomplete navigation trial.")
        return 1
    print(encode({"ok": True, **result}).decode() if args.json else "Verified. Use --json for the receipt.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
