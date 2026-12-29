"""Freeze and verify the 16-window BigCodeBench order diagnostic. No model invocation."""

from __future__ import annotations

import argparse
import json
import subprocess
import tarfile
from datetime import datetime
from pathlib import Path
from typing import Any

import _bigcodebench as bench
import _bigcodebench_order as order
import _bigcodebench_runtime as native
import audit_muse_isolation as isolation
import muse_bigcodebench as study
from _muse_pair import completion, encode, pinned, read_metadata, read_model, sha256
from _muse_windows import Block, History, audit_windows, freeze, identities, verify
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

PROTOCOL = order.PROTOCOL.with_name("windows.md")
PROTOCOL_SHA256 = "32d08699c0e692a2b94ad31989746f447de3eb7f85855eddbfec78f8c4aa724f"
SCHEDULE = order.ORIGINAL.parents[1] / "library-block-design/schedule.json"
SCHEDULE_SHA256 = "4064017beef58240a50fcaa52ee4dd4090cb7c0ebb68e7704cf2db3702f504af"
INTERRUPTION = order.ORIGINAL.parents[1] / "library-order-interruption/interruption.json"
INTERRUPTION_SHA256 = "6337dc0f2a3da902567c033b1a51e4120afea707c318fb5b4efeb2a86ed1dd33"
ORDER_SHA256 = "9e6c64e3b688f394dc02b3e2966d3d3ebfd048bc5766eaa049f0733332eaa270"
WINDOWS = tuple(f"{n:02}" for n in range(1, 17))
SCOPE = "library_window_development"


def prepare(tasks: list[dict[str, Any]], assets: Path, model: str) -> tuple[dict[str, Block], list[bytes]]:
    """Rebuild the original plan independently before applying the published permutation."""
    pinned(PROTOCOL, PROTOCOL_SHA256)
    layout = strict_json(pinned(SCHEDULE, SCHEDULE_SHA256))
    source, requests = study.campaign(tasks, study.coding.installed_guide(), model)
    original = sha256(encode(source))
    if (
        original != isolation.PLANS[study.STUDY]
        or original != layout["original_plan_sha256"]
        or requests != isolation.messages(study.STUDY, source, assets)
    ):
        raise ValueError("Original assignment drift")
    blocks = {}
    for key, positions in zip(WINDOWS, layout["request_positions"], strict=True):
        slots = [
            dict(source["schedule"][pos - 1], position=i, source_position=pos) for i, pos in enumerate(positions, 1)
        ]
        plan = dict(
            source,
            scope=SCOPE,
            window=key,
            original_plan_sha256=original,
            window_protocol_sha256=PROTOCOL_SHA256,
            layout_sha256=SCHEDULE_SHA256,
            schedule=slots,
        )
        blocks[key] = (plan, [requests[pos - 1] for pos in positions])
    # The independent rehearsal hashed each consecutive pair of windows together.
    pairs = [blocks[a][1] + blocks[b][1] for a, b in zip(WINDOWS[::2], WINDOWS[1::2], strict=True)]
    if sha256(encode([[sha256(raw) for raw in pair] for pair in pairs])) != ORDER_SHA256:
        raise ValueError("Request order drift")
    return blocks, requests


def history(previous: Path, interrupted: Path, requests: list[bytes]) -> History:
    """Reserve prior identities, including the control and prefix of the sealed attempt."""
    first = strict_json(pinned(order.ORIGINAL, order.ORIGINAL_SHA256))
    prior = [read_metadata(previous / f"{n:03}.meta.json") for n in range(len(requests) + 1)]
    if isolation.verify_run(previous, prior) != first["isolation"]["records_sha256"]:
        raise ValueError("Original history drift")
    start, last, ids = prior[0], prior[-1], identities(previous, prior)
    stop = strict_json(pinned(INTERRUPTION, INTERRUPTION_SHA256))
    count = stop["unanswered_position"]
    records = [read_metadata(interrupted / f"{n:03}.meta.json") for n in range(count)]
    pending = read_metadata(interrupted / f"{count:03}.attempt.json")
    if sha256(encode({"completed": records, "unanswered": pending})) != stop["prefix_sha256"]:
        raise ValueError("Interrupted history drift")
    body = order.reverse_pairs(requests)[count - 1]
    if isolation.verify_run(interrupted, records, pending=body) != stop["prefix_sha256"]:
        raise ValueError("Unexpected unanswered request")
    earlier = identities(interrupted, records)
    if (
        ids & earlier
        or start["run_id"] == records[0]["run_id"]
        or start["profile_revision"] != records[0]["profile_revision"]
        or datetime.fromisoformat(last["end"]) >= datetime.fromisoformat(records[0]["start"])
    ):
        raise ValueError("Overlapping historical identities")
    return History(
        ids | earlier,
        {start["run_id"], records[0]["run_id"]},
        start["profile_revision"],
        datetime.fromisoformat(pending["start"]),
    )


def evaluate(
    args: argparse.Namespace,
    blocks: dict[str, Block],
    tasks: list[dict[str, Any]],
    audited: dict[str, dict[int, str]],
    audit_sha256: str,
) -> dict[str, Any]:
    """Replay the native records in collection order and bind each grade to its audited reply."""
    run = args.action == "grade"
    dest = checked_path(args.results)
    if run:
        if not dest.is_relative_to(native.ROOT / ".venv"):
            raise ValueError("Use private grade storage")
        dest.mkdir(parents=True)
    receipts = []
    containers: set[str] = set()
    periods: list[dict[int, dict[str, Any]]] = [{}, {}]
    for key, (plan, _) in blocks.items():
        period = (int(key) - 1) % 2
        for slot in plan["schedule"]:
            n, pos = slot["position"], slot["source_position"]
            task = tasks[(pos - 1) // 2]
            if slot["task_id"] != task["task_id"] or pos in periods[period]:
                raise ValueError("Unexpected task assignment")
            digest = audited[key][n]
            solution, meta = completion(pinned(args.responses / key / f"{n:03}.response.json", digest))
            out = dest / key / f"{n:03}"
            if run:
                native.grade(args.assets, args.runtime, out, task, solution)
            record = native.replay(out, task, solution)
            container = isolation.identifier(strict_json((out / "lease.json").read_bytes())["container_id"])
            if container in containers:
                raise ValueError("Reused grading container")
            containers.add(container)
            receipts.append(sha256(encode([key, slot, digest, container, record])))
            periods[period][pos] = dict(
                condition=slot["condition"],
                status=record["result"]["status"],
                finish_reason=meta["finish_reason"],
                prompt_tokens=meta["prompt_tokens"],
                generated_tokens=meta["generated_tokens"],
            )

    index = encode(dict(audit_sha256=audit_sha256, receipts=receipts))
    path = dest / "index.json"
    if run:
        with path.open("xb") as stream:
            stream.write(index)
        return {"grades_sha256": sha256(index)}
    if pinned(path, args.grades_sha256) != index:
        raise ValueError("Grade index mismatch")
    # Restore original task order for each period. The second period swapped the two arms.
    first, second = ([period[n] for n in range(1, 2 * len(tasks) + 1)] for period in periods)
    groups = order.diagnostics(first, order.reverse_pairs(second))
    return dict(
        grades_sha256=args.grades_sha256,
        by_period=[study.summarize(rows)["groups"] for rows in (first, second)],
        by_order=groups,
        positive_in_all_cells=all(group["positive_in_both_orders"] for group in groups.values()),
    )


def execute(args: argparse.Namespace) -> dict[str, Any]:
    tasks = bench.problems(args.assets / bench.DATASET)
    controls = study.check_controls(tasks, args.controls, args.assets)
    if not controls["qualified"]:
        raise ValueError("Unqualified native controls")
    blocks, requests = prepare(tasks, args.assets, read_model(args.model_file))
    prior = history(args.previous, args.interrupted, requests)
    result: dict[str, Any] = dict(scope=SCOPE, confirmation_tasks=0, controls_sha256=controls["controls_sha256"])
    if args.action == "freeze":
        return {**result, **freeze(args.directory, blocks)}
    # A full response audit already binds every request to its on-disk bytes.
    verify(args.directory, blocks, args.study_sha256, check_bodies=args.action in ("audit", "check"))
    result["study_sha256"] = args.study_sha256
    if args.action == "check":
        return result
    if args.action == "audit":
        blocks = {key: blocks[key] for key in WINDOWS[: args.through]}
    evidence, audited = audit_windows(args.directory, args.responses, blocks, prior)
    result.update(isolation=evidence, complete=len(blocks) == len(WINDOWS))
    if args.action in ("grade", "score"):
        result.update(evaluate(args, blocks, tasks, audited, sha256(encode(result))))
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__, allow_abbrev=False)
    for name in ("assets", "controls", "model-file", "directory", "previous", "interrupted"):
        parser.add_argument("--" + name, type=Path, required=True)
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("freeze", "check", "audit", "grade", "score"):
        command = actions.add_parser(name, allow_abbrev=False)
        if name != "freeze":
            command.add_argument("--study-sha256", required=True)
        if name in ("audit", "grade", "score"):
            command.add_argument("--responses", type=Path, required=True)
        if name == "audit":
            command.add_argument("--through", type=int, choices=range(1, 17), default=16)
        if name in ("grade", "score"):
            command.add_argument("--results", type=Path, required=True)
        if name == "grade":
            command.add_argument("--runtime", type=Path, required=True)
        if name == "score":
            command.add_argument("--grades-sha256", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    try:
        result = execute(build_parser().parse_args(argv))
    except (*REPORT_ERRORS, RuntimeError, subprocess.SubprocessError, tarfile.TarError):
        print('{"ok":false}')
        return 1
    print(json.dumps({"ok": True, **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
