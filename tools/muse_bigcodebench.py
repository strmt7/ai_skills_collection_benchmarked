"""Run or replay the BigCodeBench development study offline. No model invocation."""

from __future__ import annotations

import argparse
import json
import subprocess
import tarfile
from collections import Counter
from pathlib import Path
from typing import Any

import _bigcodebench as bench
import _bigcodebench_order as order
import _bigcodebench_runtime as native
import muse_evalplus as coding
from _confirmation import development_tasks
from _muse_pair import ARMS, compare, completion, encode, options, paired_status, pinned, read_model, save, sha256
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

STUDY = "bigcodebench"
CONTROLS_SHA256 = "3c62a124146ebbc3dbc882e4d236b0bed4e158dbb8d9cf14b7dbc1b31d98c930"
PROTOCOL = "7e5ced6c9dd5b3ee132af315f8d7f58906c11687e07abe2890dd17433db02bd3"


def campaign(tasks: list[dict[str, Any]], guide: bytes, model: str) -> tuple[dict[str, Any], list[bytes]]:
    """Alternate the two groups and counterbalance the first condition within each."""
    settings = options(model)
    if (
        not guide.strip()
        or [t["task_id"] for t in tasks] != development_tasks()[STUDY]
        or len(tasks) != 2 * bench.PER_GROUP
    ):
        raise ValueError("Unexpected BigCodeBench population")
    requests = []
    schedule = []
    for i, task in enumerate(tasks):
        for arm in ARMS[::-1] if i % 4 in (1, 2) else ARMS:
            raw = coding.request(task["complete_prompt"], guide.decode() if arm == "collection" else "", settings)
            requests.append(raw)
            schedule.append(
                dict(position=len(requests), task_id=task["task_id"], condition=arm, request_sha256=sha256(raw))
            )
    pinned(native.LOCK.with_name("README.md"), PROTOCOL)
    plan = dict(
        schema_version=1,
        scope="published_library_development",
        protocol_sha256=PROTOCOL,
        source=coding.TRANSFER_SOURCE,
        manifest_sha256=coding.TRANSFER_MANIFEST,
        guide_sha256=sha256(guide),
        options=settings,
        available_tools=[],
        data_sha256=bench.DATASET_SHA256,
        selection_sha256=bench.SELECTION_SHA256,
        worker_sha256=sha256(native.WORKER.read_bytes()),
        image=native.IMAGE,
        lock_sha256=native.LOCK_SHA256,
        primary="original_module_uncalibrated",
        schedule=schedule,
    )
    return plan, requests


def check_controls(
    tasks: list[dict[str, Any]], directory: Path, assets: Path, runtime: Path | None = None
) -> dict[str, Any]:
    """Qualify every assignment or recheck all original controls without executing a program."""
    if len(tasks) != 2 * bench.PER_GROUP:
        raise ValueError("Incomplete controls")
    if runtime is not None:
        directory = checked_path(directory)
        if not directory.is_relative_to(native.ROOT / ".venv"):
            raise ValueError("Use a new private directory")
        directory.mkdir(parents=True)
    records = []
    passed = rejected = total = 0
    for i, task in enumerate(tasks, 1):
        reference = (task["complete_prompt"] + "\n" + task["canonical_solution"]).encode()
        total += native.cases(task)
        for label, solution in (("reference", reference), ("invalid", b"")):
            out = directory / f"{i:02}" / label
            if runtime is not None:
                native.grade(assets, runtime, out, task, solution)
            row = native.replay(out, task, solution)
            records.append(sha256(encode(row)))
            if label == "reference":
                passed += row["result"]["status"] == "pass"
            else:
                rejected += row["result"]["status"] == "fail"
    digest = sha256(encode(records))
    return dict(
        qualified=passed == rejected == len(tasks) and digest == CONTROLS_SHA256,
        references=passed,
        invalid_rejected=rejected,
        tasks=len(tasks),
        declared_tests=total,
        controls_sha256=digest,
    )


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Each task contributes exactly one matched pair to its own library group."""
    if len(rows) != 4 * bench.PER_GROUP:
        raise ValueError("Incomplete grade inventory")
    groups = {}
    gains = []
    for j, group in enumerate(bench.GROUPS):
        pairs = []
        statuses = []
        usage = {arm: Counter(prompt_tokens=0, generated_tokens=0, truncated=0) for arm in ARMS}
        for i in range(j, 2 * bench.PER_GROUP, 2):
            pair = {}
            status = {}
            for arm, row in zip(ARMS[::-1] if i % 4 in (1, 2) else ARMS, rows[2 * i : 2 * i + 2], strict=True):
                if (
                    row["condition"] != arm
                    or row["status"] not in ("pass", "fail", "timeout")
                    or row["finish_reason"] not in ("stop", "length")
                ):
                    raise ValueError("Unexpected paired grade")
                pair[arm] = {"correct": row["status"] == "pass"}
                status[arm] = row["status"], row["finish_reason"] == "length"
                usage[arm].update(
                    prompt_tokens=row["prompt_tokens"],
                    generated_tokens=row["generated_tokens"],
                    truncated=int(row["finish_reason"] == "length"),
                )
            pairs.append(pair)
            statuses.append(status)
        metric = compare(pairs, "correct")
        gains.append(metric["wins"] - metric["losses"])
        groups[group] = dict(primary=metric, usage=usage, paired_status=paired_status(statuses))
    return dict(groups=groups, advance_to_validation=min(gains) >= 0 and sum(gains) >= 2)


def score(args: argparse.Namespace, tasks: list[dict[str, Any]]) -> dict[str, Any]:
    """Finish the serial audit before grading. Replay the native bytes before counting any scores."""
    from audit_muse_isolation import PLANS, verify_responses

    study = order.STUDY if args.original_responses is not None else STUDY
    diagnostic, hashes = verify_responses(study, args.assets, args.directory, args.responses)
    stored = pinned(args.directory / "plan.json", PLANS[study])
    plan, requests = campaign(tasks, coding.installed_guide(), strict_json(stored)["options"]["model"])
    original = None
    if args.original_responses is not None:
        plan, _ = order.prepare(plan, requests)
        original = order.verify_runs(args.original_responses, args.responses, diagnostic)
    if encode(plan) != stored or set(hashes) != set(range(1, 1 + len(plan["schedule"]))):
        raise ValueError("Incomplete or unrelated study")
    run = args.action == "grade"
    dest = checked_path(args.results)
    if run:
        if not dest.is_relative_to(native.ROOT / ".venv"):
            raise ValueError("Use private grade storage")
        dest.mkdir(parents=True)
    rows = []
    receipts = []
    for slot in plan["schedule"]:
        n = slot["position"]
        solution, meta = completion(pinned(args.responses / f"{n:03}.response.json", hashes[n]))
        task = tasks[(n - 1) // 2]
        out = dest / f"{n:03}"
        if run:
            native.grade(args.assets, args.runtime, out, task, solution)
        record = native.replay(out, task, solution)
        receipts.append(sha256(encode([slot, hashes[n], record])))
        rows.append(
            dict(
                condition=slot["condition"],
                status=record["result"]["status"],
                prompt_tokens=meta["prompt_tokens"],
                generated_tokens=meta["generated_tokens"],
                finish_reason=meta["finish_reason"],
            )
        )
    index = encode(receipts)
    if run:
        with (dest / "index.json").open("xb") as f:
            f.write(index)
    if pinned(dest / "index.json", sha256(index)) != index:
        raise ValueError("Grade index mismatch")
    result = dict(isolation=diagnostic, receipts_sha256=sha256(index), measurements=rows)
    if original is None:
        return {**result, **summarize(rows)}
    # Summarize in the original condition order while retaining the actual sequence in measurements.
    return dict(
        result,
        scope=plan["scope"],
        groups=summarize(order.reverse_pairs(rows))["groups"],
        order_diagnostics=order.diagnostics(original, rows),
    )


def build_parser() -> argparse.ArgumentParser:
    p = ReportParser(description=__doc__)
    p.add_argument("--assets", required=True, type=Path)
    p.add_argument("--controls", required=True, type=Path)
    modes = p.add_subparsers(dest="action", required=True)
    for name in ("qualify", "check", "freeze", "grade", "replay"):
        command = modes.add_parser(name)
        if name in ("qualify", "grade"):
            command.add_argument("--runtime", required=True, type=Path)
        if name in ("freeze", "grade", "replay"):
            command.add_argument("--directory", required=True, type=Path)
        if name == "freeze":
            command.add_argument("--model-file", required=True, type=Path)
            command.add_argument(
                "--reverse-order", action="store_true", help="Repeat the frozen tasks in opposite order"
            )
        if name in ("grade", "replay"):
            command.add_argument("--responses", required=True, type=Path)
            command.add_argument("--results", required=True, type=Path)
            command.add_argument("--original-responses", type=Path, help="Required for the order diagnostic only")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        tasks = bench.problems(args.assets / bench.DATASET)
        report = check_controls(tasks, args.controls, args.assets, args.runtime if args.action == "qualify" else None)
        if report["qualified"]:
            if args.action == "freeze":
                plan, requests = campaign(tasks, coding.installed_guide(), read_model(args.model_file))
                if args.reverse_order:
                    plan, requests = order.prepare(plan, requests)
                report.update(save(plan, requests, args.directory))
            elif args.action in ("grade", "replay"):
                report.update(score(args, tasks))
    except (*REPORT_ERRORS, RuntimeError, subprocess.SubprocessError, tarfile.TarError):
        print(json.dumps({"ok": False, "error": "Invalid or incomplete BigCodeBench evidence"}))
        return 1
    print(json.dumps({"ok": report["qualified"], **report}, indent=2))
    return 0 if report["qualified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
