"""Reproduce the installed whole-guide and single-procedure MBPP+ study. Offline only."""

from __future__ import annotations

import argparse
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Any

import _evalplus_pilot as evaluator
import _publisher_evalplus as grader
import muse_evalplus as coding
import package_skills
from _confirmation import PROCEDURE, PROCEDURE_SHA256
from _installed_search import procedures
from _muse_installed import guides
from _muse_pair import ARMS, encode, options, pinned, read_model, sha256
from _muse_windows import Block, freeze, manifest, verify
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json

PROTOCOL = PROCEDURE.with_name("README.md")
PROTOCOL_SHA256 = "46dddf89ddb8016354c9680ee5d33a51542375e8b39395c425302ee4e9b228f7"
CONTROLS = coding.ROOT / "artifacts/research/2026-12-29/procedure-qualification/controls.json"
CONTROLS_SHA256 = "4bc6125f62cfdc29634589df35f13c42a3f616a7f98ca0a8cfa6b612416bad4f"
STUDY_SHA256 = "1aac27f1a456481a6de306182d59d4d501f0acce707159ae9a380a085a46da64"
VARIANTS = ("whole", "procedure")
MATCHES = 12


def allocation() -> dict[str, Any]:
    """The failed two-suite proposal and its successor reserve the same tasks."""
    pinned(PROTOCOL, PROTOCOL_SHA256)
    result: dict[str, Any] = strict_json(pinned(PROCEDURE, PROCEDURE_SHA256))
    return result


def deliveries(study: dict[str, Any]) -> dict[str, str]:
    """Use only the reviewed standalone procedure from this exact installed version."""
    with tempfile.TemporaryDirectory() as tmp:
        package, installed = Path(tmp) / "python.zip", Path(tmp) / "installed"
        package_skills.assemble(coding.ROOT, study["source"], [coding.SKILL], package, maintained=True)
        package_skills.extract(package, installed)
        (guide,) = guides(package, installed, coding.ROOT, study["manifest_sha256"]).values()
        declarations = installed / "included/improved/skills" / guide.name / "references/actions.json"
        actions = procedures(declarations.read_bytes())
    usable = [name for name, needs in actions.items() if set(needs) == {"read-prompt"}]
    body, separator, _ = guide.body.partition("\n## Trace the contract")
    if usable != ["reason-from-spec"] or not separator or "(`reason-from-spec`)" not in body:
        raise ValueError("Unexpected procedure boundary or prerequisites")
    texts = {"whole": guide.delivery(), "procedure": replace(guide, body=body).delivery()}
    for variant, text in texts.items():
        expected = study["variants"][variant]
        if len(text.encode()) != expected["bytes"] or sha256(text.encode()) != expected["delivery_sha256"]:
            raise ValueError("Different installed instructions")
    return texts


def verify_controls(study: dict[str, Any], records: list[dict[str, Any]], tasks: dict[str, Any]) -> None:
    """Require both controls on every task in the selected suite, without dropping failures."""
    assigned = study["assignments"]
    keys = [*assigned["humaneval"], *assigned["mbpp"]]
    if list(tasks) != list(assigned["mbpp"]) or len(set(keys)) != 4 * MATCHES:
        raise ValueError("Incomplete assignment")
    seen: set[str] = set()
    for i, record in zip(range(2 * len(keys)), records, strict=True):
        case, expected = ("reference", "pass") if i % 2 == 0 else ("empty", "fail")
        position = i // 2 + 1
        if (
            record["position"] != position
            or record["case"] != case
            or record["receipt"] in seen
            or record["cases"] != records[i - i % 2]["cases"]
        ):
            raise ValueError("Inconsistent control inventory")
        seen.add(record["receipt"])
        key = keys[position - 1]
        if key in tasks:
            result = {field: record[field] for field in ("cases", "base", "plus")}
            evaluator.check_grade({"task_id": key, **result}, tasks[key])
            if result["base"] != expected or result["plus"] != expected:
                raise ValueError("Failed MBPP+ control")


def positions(source: str) -> dict[str, list[tuple[int, str, str]]]:
    """Return one-based match index, representation and condition for each request."""
    indices = sorted(range(1, MATCHES + 1), key=lambda n: sha256(encode([source, n])))
    result = {}
    for block, (first, second) in enumerate(zip(indices[::2], indices[1::2], strict=True), 1):
        variants = VARIANTS if block % 2 else VARIANTS[::-1]
        tasks = [(first, name, ARMS) for name in variants] + [(second, name, ARMS[::-1]) for name in reversed(variants)]
        result[f"{block:02}"] = [
            (index, variant, arm) for period in (1, -1) for index, variant, order in tasks for arm in order[::period]
        ]
    return result


def prepare(assets: Path, model: str) -> tuple[dict[str, Block], dict[str, Any]]:
    """Bind all MBPP+ assignments to positive and negative controls before building any request."""
    study = allocation()
    records = strict_json(pinned(CONTROLS, CONTROLS_SHA256))
    grader.check_grader({"mbpp": study}, assets)
    data = evaluator.publisher_rows(assets, "MbppPlus.jsonl.gz")
    rows = {row["task_id"]: row for row in data}
    ids = list(study["assignments"]["mbpp"])
    if len(rows) != len(data) or len(ids) != 2 * MATCHES:
        raise ValueError("Unexpected publisher inventory")
    tasks = {key: rows[key] for key in ids}
    verify_controls(study, records, tasks)
    for key, row in tasks.items():
        if sha256(row["prompt"].encode()) != study["assignments"]["mbpp"][key]:
            raise ValueError("Changed publisher prompt")
    texts = deliveries(study)
    settings = options(model)
    blocks = {}
    for key, layout in positions(study["source"]).items():
        bodies = []
        schedule = []
        for n, (match, variant, arm) in enumerate(layout, 1):
            task = ids[2 * (match - 1) + VARIANTS.index(variant)]
            body = coding.request(tasks[task]["prompt"], texts[variant] if arm == "collection" else "", settings)
            bodies.append(body)
            schedule.append(
                dict(position=n, task_id=task, match=match, variant=variant, condition=arm, request_sha256=sha256(body))
            )
        plan = dict(
            schema_version=1,
            experiment="mbpp_procedure_development",
            source=study["source"],
            block=key,
            options=settings,
            available_tools=[],
            allocation_sha256=PROCEDURE_SHA256,
            protocol_sha256=PROTOCOL_SHA256,
            controls_sha256=CONTROLS_SHA256,
            grader_sha256=study["grader_sha256"],
            schedule=schedule,
        )
        blocks[key] = (plan, bodies)
    return blocks, tasks


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--evalplus", type=Path, required=True, help="Local publisher archive and grader wheels")
    parser.add_argument("--model-file", type=Path, required=True, help="Private file with the approved deployment ID")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path, help="Write requests to a new private directory outside the checkout")
    mode.add_argument("--check", type=Path, help="Check the blocks and all requests of a private plan")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        blocks, tasks = prepare(args.evalplus, read_model(args.model_file))
        digest = sha256(encode(manifest(blocks)))
        if digest != STUDY_SHA256:
            raise ValueError("Unexpected study")
        if args.output:
            if args.output.resolve().is_relative_to(coding.ROOT):
                raise ValueError("Private plan belongs outside the repository")
            freeze(args.output, blocks)
        if args.output or args.check:
            verify(args.output or args.check, blocks, digest, check_bodies=True)
    except REPORT_ERRORS:
        print('{"ok":false}' if args.json else "Check the pinned inputs, deployment and private study directory.")
        return 1
    summary = dict(ok=True, scope="planning_only", tasks=len(tasks), blocks=len(blocks), study_sha256=digest)
    print(encode(summary).decode() if args.json else f"Offline MBPP+ plan {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
