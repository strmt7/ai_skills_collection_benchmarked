"""Audit extended-test overlap on the archived installed Python comparison. Never assign new scores."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tarfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

import _evalplus_pilot as pilot
import muse_evalplus as study
from _muse_pair import ARMS, encode, pinned, sha256
from _native_benchmark_runtime import verify_worker_processes, write_json
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path
from audit_muse_isolation import PLANS

WORKER = Path(__file__).with_name("_evalplus_case_worker.py")
PUBLIC = pilot.ROOT / "artifacts/research/2026-12-27/muse-python-transfer"
SPLITS = ("base", "plus")
Flags = list[int]


def validate(result: Any, expected: dict[str, Any]) -> dict[str, Flags]:
    """Accept an empty trace for a pre-case failure, never for a pass or a partial execution."""
    if not isinstance(result, dict) or set(result) != set(SPLITS):
        raise ValueError("Missing or unexpected split")
    flags = {}
    for key in SPLITS:
        row = result[key]
        if not isinstance(row, list) or len(row) != 2 or not isinstance(row[1], list):
            raise ValueError("Malformed case result")
        verdict, values = row
        if (
            verdict != expected[key]
            or verdict not in ("pass", "fail")
            or any(type(value) is not int or value not in (0, 1) for value in values)
            or len(values) not in (0, expected["cases"][key])
            or (verdict == "pass") != (bool(values) and all(values))
        ):
            raise ValueError("Incomplete or inconsistent case flags")
        flags[key] = values
    return flags


def overlap(default: Flags, collection: Flags, total: int) -> dict[str, int]:
    """Count only jointly observed cases. Never interpret missing flags as failures."""
    if not default or not collection:
        return {"cases": total, "unobserved_pairs": total}
    if len(default) != total or len(collection) != total:
        raise ValueError("Mismatched case count")
    pairs = list(zip(default, collection, strict=True))
    return {
        "cases": total,
        "unobserved_pairs": 0,
        "both_passed": pairs.count((1, 1)),
        "both_failed": pairs.count((0, 0)),
        "default_only_passed": pairs.count((1, 0)),
        "collection_only_passed": pairs.count((0, 1)),
    }


def packet_identity(files: dict[str, bytes]) -> dict[str, int | str]:
    """Independently reconstruct the tar body identity without persisting another copy."""
    digest = hashlib.sha256()
    size = 0
    for name, data in sorted(files.items()):
        member = tarfile.TarInfo(name)
        member.mode = 0o444
        member.size = len(data)
        header = member.tobuf(tarfile.PAX_FORMAT)
        padding = bytes(-len(data) % tarfile.BLOCKSIZE)
        digest.update(header)
        digest.update(data)
        digest.update(padding)
        size += len(header) + len(data) + len(padding)
    tail = 2 * tarfile.BLOCKSIZE
    tail += -(size + tail) % tarfile.RECORDSIZE
    digest.update(bytes(tail))
    return {"uid": 0, "bytes": size + tail, "sha256": digest.hexdigest()}


def observe(
    folder: Path, files: dict[str, bytes], expected: dict[str, Any], runtime: Path | None
) -> tuple[dict[str, Flags], str]:
    """Capture only on explicit request. Verify the retained native stream and cleanup in both modes."""
    folder = checked_path(folder)
    inputs = {key: sha256(value) for key, value in files.items()}
    path = folder / "capture.json"
    if runtime is not None:
        packet, raw = pilot.run_worker(runtime, folder, files, cohort=pilot.Cohort.TRANSFER)
        write_json(path, {"packet": packet, "native": sha256(raw), "inputs": inputs})
    record = strict_json(checked_path(path).read_bytes())
    (stream,) = (folder / "client").glob("*-evaluate.stdout.native")
    native = pinned(stream, record["native"])
    lease = strict_json(checked_path(folder / "lease.json").read_bytes())
    verify_worker_processes(folder, lease["container_id"])
    ack = strict_json(checked_path(folder / "packet/stdout.native").read_bytes())
    if (
        lease["stage"] != "closed"
        or lease["image_id"] != pilot.IMAGE_ID
        or encode(lease["resources"]) != encode(asdict(pilot.TRANSFER_LIMITS))
        or record["inputs"] != inputs
        or encode(ack) != encode(packet_identity(files))
        or record["packet"] != ack["sha256"]
    ):
        raise ValueError("Unbound or unfinished case replay")
    return validate(strict_json(native), expected), sha256(encode(record))


def selected_pairs(records: dict[int, Any]) -> list[tuple[int, int]]:
    """Select both answers whenever either extracted submission missed a split."""
    pairs = []
    for pos in range(1, len(records) + 1, 2):
        left, right = records[pos], records[pos + 1]
        if left["task_id"] != right["task_id"] or {left["condition"], right["condition"]} != set(ARMS):
            raise ValueError("Unmatched case replay")
        if any(row["extracted"]["result"][key] != "pass" for row in (left, right) for key in SPLITS):
            pairs.append((pos, pos + 1))
    return pairs


def archived(args: argparse.Namespace) -> tuple[dict[str, Any], dict[int, Any]]:
    """Bind the entire cohort before selecting cases, even when replaying without execution."""
    plan, tasks = study.verify_plan(args.assets, args.directory, PLANS["python-transfer"])
    responses = study.audited_transcripts(args, plan)
    review = strict_json((PUBLIC / "review.json").read_bytes())
    index = strict_json(pinned(args.results / "receipts.json", review["grading_index_sha256"]))
    if not isinstance(index, dict) or set(index) != {str(n) for n in responses}:
        raise ValueError("Incomplete grade index")
    records = {}
    for pos, response_hash in responses.items():
        folder = args.results / f"{pos:03d}"
        record = strict_json(pinned(folder / "receipt.json", index[str(pos)]))
        reply = pinned(args.responses / f"{pos:03d}.response.json", response_hash)
        study.check_submission(folder, record, reply)
        records[pos] = record
    summary = study.summarize(plan, tasks, records)
    if not summary["complete"] or encode(summary) != encode(strict_json((PUBLIC / "summary.json").read_bytes())):
        raise ValueError("Unreconciled transfer evidence")
    return tasks, records


def diagnose(args: argparse.Namespace) -> dict[str, Any]:
    """Run reference and empty controls before any submission. Keep all case flags private."""
    tasks, records = archived(args)
    pairs = selected_pairs(records)
    out = checked_path(args.cases)
    if args.runtime is not None:
        if not out.is_relative_to(pilot.ROOT / ".venv") or out == pilot.ROOT / ".venv":
            raise ValueError("Private case storage required")
        out.mkdir(parents=True)
    wheels = {name: pilot.read_pin(args.assets / name, digest) for name, digest in pilot.WHEELS.items()}
    files = {**wheels, "adapter.py": pilot.WORKER.read_bytes(), "worker.py": WORKER.read_bytes()}
    receipts = []
    for pos, _ in pairs:
        task = tasks[records[pos]["task_id"]]
        common = {**files, "problem.json": json.dumps(task).encode()}
        counts = records[pos]["extracted"]["result"]["cases"]
        for label, verdict in (("reference", "pass"), ("negative", "fail")):
            packet = common if label == "reference" else {**common, "solution.py": b"pass\n"}
            expected = {"base": verdict, "plus": verdict, "cases": counts}
            flags, stamp = observe(out / f"{pos:03d}" / label, packet, expected, args.runtime)
            if verdict == "fail" and any(flags.values()):
                raise ValueError("Empty module unexpectedly reached cases")
            receipts.append(stamp)
    rows = []
    for first, second in pairs:
        task = tasks[records[first]["task_id"]]
        traces = {}
        for pos in (first, second):
            arm = records[pos]["condition"]
            grade = records[pos]["extracted"]
            solution = pinned(args.results / f"{pos:03d}/extraction/01.py", grade["solution_sha256"])
            packet = {**files, "problem.json": json.dumps(task).encode(), "solution.py": solution}
            traces[arm], stamp = observe(out / f"{pos:03d}" / arm, packet, grade["result"], args.runtime)
            receipts.append(stamp)
        counts = records[first]["extracted"]["result"]["cases"]
        rows.append(
            {
                "dataset": task["task_id"].split("/")[0],
                "missing_traces": {key: [arm for arm in ARMS if not traces[arm][key]] for key in SPLITS},
                **{key: overlap(traces["default"][key], traces["collection"][key], counts[key]) for key in SPLITS},
            }
        )
    return {
        "scope": "Extracted submissions, pairs with at least one failure. Diagnostic only.",
        "plan_sha256": PLANS["python-transfer"],
        "capture_index_sha256": sha256(encode(receipts)),
        "model_invocations": 0,
        "assigned_pairs": len(records) // 2,
        "diagnosed_pairs": len(rows),
        "pairs": rows,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--directory", required=True, type=Path, help="Frozen transfer plan and requests")
    parser.add_argument("--responses", required=True, type=Path, help="Private transfer transcripts")
    parser.add_argument("--results", required=True, type=Path, help="Original transfer grades")
    parser.add_argument("--cases", required=True, type=Path, help="Separate diagnostic directory")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Verify existing captures without executing submissions")
    mode.add_argument("--runtime", type=Path, help="Run the isolated evaluator using this approved runtime")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = diagnose(args)
    except (*REPORT_ERRORS, RuntimeError, subprocess.SubprocessError, tarfile.TarError):
        print(json.dumps({"ok": False, "error": "Case replay failed"}))
        return 1
    print(json.dumps({"ok": True, **report}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
