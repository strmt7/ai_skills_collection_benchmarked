"""Freeze, audit and score six-block comparisons of installed Python guides on Muse. Offline only."""

from __future__ import annotations

import argparse
import json
import subprocess
import tarfile
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

import audit_muse_isolation as isolation
import muse_evalplus as coding
from _muse_pair import (
    ARMS,
    Pair,
    bound_records,
    compare,
    completion,
    encode,
    pinned,
    read_metadata,
    read_model,
    save,
    sha256,
)
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "benchmarks/agent-effectiveness/development/muse-python-order/README.md"
PROTOCOL_SHA256 = "51d2cb0cb524fb3a969b1c227ac168f2c139ebcb6361b7a2b6661919b0745aa2"
REHEARSAL = ROOT / "artifacts/research/2026-12-28/muse-request-order/review.json"
REHEARSAL_SHA256 = "16f1d0728272d210f5ba96aa384d67dc0f569613abd77b1122d57e5c9b86eea8"
ORIGINAL = "python-transfer"
PREVIOUS_RECORDS = "849bf7d85d6cf970cdcfd565fd8eb3ac440d4cfc4548a92f2aeda424f214aada"
REVISED_PROTOCOL = PROTOCOL.parent.parent / "muse-python-revised/README.md"
REVISED_PROTOCOL_SHA256 = "d3af3a7d739e4bb8b0bde7da9e4d01d2f9ca4a8a19de206c6cd206d8cc397d50"
REVISED_PLAN = "fa9b979e90703fb9936fd193f245760596cca09143552ac48624036f2589b04d"
REVISED_ORDER = "65590521763875f00f80b50747421f3b8a154133253e8d4b465e0ff81bcad546"
EARLIER_BLOCKS = "dbad9c533c7ae848c14e297edf939afb56f83a6f08da8748a405c876b86c709a"
BLOCKS = tuple(f"{i:02}" for i in range(1, 7))
METRICS = ("extracted", "extracted_base", "raw", "raw_base")
Block = tuple[dict[str, Any], list[bytes]]


def prepare(assets: Path, model: str, *, revised: bool = False) -> tuple[dict[str, Block], dict[str, Any]]:
    """Cross-check the original assignment with an independent reconstruction before reordering."""
    pinned(PROTOCOL, PROTOCOL_SHA256)
    layout = strict_json(pinned(REHEARSAL, REHEARSAL_SHA256))["rehearsal"]
    for name, digest in (coding.WHEELS | coding.PARSERS).items():
        coding.read_pin(assets / name, digest)
    if revised:
        pinned(REVISED_PROTOCOL, REVISED_PROTOCOL_SHA256)
        tasks = coding.transfer_tasks(assets, coding.Cohort.REVISED)
        guide = coding.installed_guide(coding.Cohort.REVISED)
        plan, requests = coding.campaign(tasks, coding.REVISED_SOURCE, guide, model)
        plan.update(
            scope=coding.TRANSFER_SCOPE,
            manifest_sha256=coding.REVISED_MANIFEST,
            evaluator_memory_bytes=coding.TRANSFER_MEMORY_BYTES,
        )
        study, expected, order_digest = "python-revised", REVISED_PLAN, REVISED_ORDER
    else:
        plan, requests, tasks = coding.prepare(assets, coding.TRANSFER_SOURCE, model, True)
        study, expected, order_digest = ORIGINAL, isolation.PLANS[ORIGINAL], layout["request_order_sha256"]
        if expected != layout["original_plan_sha256"]:
            raise ValueError("Original assignment mismatch")
    source = sha256(encode(plan))
    if source != expected or requests != isolation.messages(study, plan, assets):
        raise ValueError("Assignment mismatch")
    blocks = {}
    for key, positions in zip(BLOCKS, layout["blocks"], strict=True):
        slots = [dict(plan["schedule"][n - 1], position=i) for i, n in enumerate(positions, 1)]
        block = dict(
            plan,
            experiment="python_revised_development" if revised else "python_order_development",
            block=key,
            protocol_sha256=REVISED_PROTOCOL_SHA256 if revised else PROTOCOL_SHA256,
            source_plan_sha256=source,
            previous_records_sha256=PREVIOUS_RECORDS,
            schedule=slots,
        )
        if revised:
            block["previous_order_sha256"] = EARLIER_BLOCKS
        blocks[key] = (block, [requests[n - 1] for n in positions])
    order = [[sha256(body) for body in bodies] for _, bodies in blocks.values()]
    if sha256(encode(order)) != order_digest:
        raise ValueError("Unexpected order")
    return blocks, tasks


def manifest(blocks: dict[str, Block]) -> dict[str, str]:
    return {key: sha256(encode(plan)) for key, (plan, _) in blocks.items()}


def freeze(directory: Path, blocks: dict[str, Block]) -> dict[str, Any]:
    folder = checked_path(directory)
    folder.mkdir(parents=True)
    for key, (plan, bodies) in blocks.items():
        save(plan, bodies, folder / key)
    data = encode(manifest(blocks))
    (folder / "study.json").write_bytes(data)
    return {"study_sha256": sha256(data), "blocks": len(blocks), "requests": sum(len(b) for _, b in blocks.values())}


def verify(directory: Path, blocks: dict[str, Block], digest: str, *, check_bodies: bool) -> None:
    if pinned(directory / "study.json", digest) != encode(manifest(blocks)):
        raise ValueError("Unexpected study")
    for key, (plan, bodies) in blocks.items():
        pinned(directory / key / "plan.json", sha256(encode(plan)))
        # For response audits bound_records checks each body alongside its response.
        if check_bodies:
            for n, body in enumerate(bodies, 1):
                pinned(directory / key / f"{n:03}.request.json", sha256(body))


def identities(folder: Path, records: list[dict[str, Any]]) -> set[str]:
    """Bind response IDs to the exact metadata snapshot, including the control."""
    ids = {
        isolation.identifier(strict_json(pinned(folder / f"{n:03}.response.json", row["response_sha256"]))["id"])
        for n, row in enumerate(records)
    }
    if len(ids) != len(records):
        raise ValueError("Repeated response ID")
    return ids


def audit(args: argparse.Namespace, blocks: dict[str, Block]) -> tuple[dict[str, Any], dict[str, dict[int, str]]]:
    """Require one complete chronology, with a new run and readiness control per block."""
    previous = [read_metadata(args.previous / f"{n:03}.meta.json") for n in range(49)]
    if sha256(encode(previous)) != PREVIOUS_RECORDS:
        raise ValueError("Original study metadata drift")
    ids = identities(args.previous, previous)
    runs = {previous[0]["run_id"]}
    revision = isolation.identifier(previous[0]["profile_revision"])
    end = datetime.fromisoformat(previous[-1]["end"])
    if getattr(args, "revised", False):
        if not args.previous_order:
            raise ValueError("Prior order records required")
        earlier = checked_path(args.previous_order)
        fingerprints = {}
        for key in BLOCKS:
            folder = earlier / key
            prior = [read_metadata(folder / f"{n:03}.meta.json") for n in range(17)]
            fingerprints[key] = isolation.verify_run(folder, prior)
            prior_ids = identities(folder, prior)
            if prior_ids & ids or prior[0]["run_id"] in runs or datetime.fromisoformat(prior[0]["start"]) <= end:
                raise ValueError("Overlapping prior studies")
            ids.update(prior_ids)
            runs.add(prior[0]["run_id"])
            end = datetime.fromisoformat(prior[-1]["end"])
        if sha256(encode(fingerprints)) != EARLIER_BLOCKS:
            raise ValueError("Prior order metadata drift")
    root = checked_path(args.responses)
    if {entry.name for entry in root.iterdir()} != set(BLOCKS):
        raise ValueError("Unexpected block inventory")
    summaries = {}
    audited = {}
    for key, (plan, bodies) in blocks.items():
        folder = root / key
        control, start = isolation.readiness(plan["options"], sha256(encode(plan)), folder)
        if start["run_id"] in runs or datetime.fromisoformat(start["start"]) <= end:
            raise ValueError("Repeated run or overlapping block")
        runs.add(start["run_id"])
        records = [start]
        current = {isolation.identifier(control["id"])}
        caches: dict[str, Counter[int]] = {arm: Counter() for arm in ARMS}
        for n, raw, meta in bound_records(args.directory / key, folder, plan, bodies):
            completion(raw)
            response = strict_json(raw)
            current.add(isolation.identifier(response["id"]))
            caches[plan["schedule"][n - 1]["condition"]][isolation.cached(response)] += 1
            records.append(meta)
        digest = isolation.verify_run(folder, records)
        if len(current) != len(records) or current & ids:
            raise ValueError("Reused response from another run")
        ids.update(current)
        last = end
        for row in records:
            peak = row["peak_ram"]
            if (
                row["profile_revision"] != revision
                or type(peak) not in (int, float)
                or not 0 < peak < 90
                or datetime.fromisoformat(row["start"]) <= last
            ):
                raise ValueError("Deployment, memory or chronology mismatch")
            last = datetime.fromisoformat(row["start"])
        end = datetime.fromisoformat(records[-1]["end"])
        summaries[key] = dict(
            records_sha256=digest, readiness_cached_tokens=isolation.cached(control), cached_tokens_histogram=caches
        )
        audited[key] = {n: row["response_sha256"] for n, row in enumerate(records) if n}
    return dict(blocks=summaries, server_reset_verified=False), audited


def analyze(tasks: list[tuple[Pair, Pair]], metric: str) -> dict[str, Any]:
    """Each tuple contains both periods of a task. The first key of a pair is the scheduled lead."""
    by_period = [compare([pair[i] for pair in tasks], metric) for i in (0, 1)]
    by_lead = {
        arm: compare([pair for task in tasks for pair in task if next(iter(pair)) == arm], metric) for arm in ARMS
    }
    changes = {arm: sum(first[arm][metric] != second[arm][metric] for first, second in tasks) for arm in ARMS}
    baseline, guided = (by_lead[arm] for arm in ARMS)
    n = len(tasks)
    first_net, second_net = (row["wins"] - row["losses"] for row in (baseline, guided))
    return dict(
        tasks=n,
        by_period=by_period,
        by_first_condition=by_lead,
        changed_status=changes,
        mean_delta_pp=round(100 * (first_net + second_net) / (2 * n), 2),
        order_contrast_pp=round(100 * (second_net - first_net) / n, 2),
    )


def score(
    args: argparse.Namespace,
    blocks: dict[str, Block],
    tasks: dict[str, Any],
    audited: dict[str, dict[int, str]],
    audit_digest: str,
) -> dict[str, Any]:
    """Rebind all grades to the original native files and audited transcripts before computing any rate."""
    index = strict_json(pinned(args.results / "study.json", args.grades_sha256))
    if index["audit_sha256"] != audit_digest or set(index["blocks"]) != set(blocks):
        raise ValueError("Unexpected grading run")
    grouped: dict[str, list[tuple[Pair, Pair]]] = {"HumanEval": [], "Mbpp": []}
    usage = {
        dataset: {arm: Counter(prompt_tokens=0, generated_tokens=0, truncated=0) for arm in ARMS} for dataset in grouped
    }
    seen = set()
    for key, (plan, _) in blocks.items():
        folder = args.results / key
        hashes = strict_json(pinned(folder / "receipts.json", index["blocks"][key]))
        if set(hashes) != {str(n) for n in audited[key]}:
            raise ValueError("Incomplete receipt index")
        plan_digest = sha256(encode(plan))
        pairs: dict[str, list[Pair]] = {}
        for slot in plan["schedule"]:
            n, task, arm = slot["position"], slot["task_id"], slot["condition"]
            entry = folder / f"{n:03}"
            hit = strict_json(pinned(entry / "receipt.json", hashes[str(n)]))
            if encode({k: hit[k] for k in slot}) != encode(slot) or hit["plan_sha256"] != plan_digest:
                raise ValueError("Unbound grade")
            transcript = pinned(args.responses / key / f"{n:03}.response.json", audited[key][n])
            coding.check_submission(entry, hit, transcript)
            period = (n - 1) // 8
            pair = pairs.setdefault(task, [{}, {}])[period]
            if arm in pair:
                raise ValueError("Repeated assignment")
            pair[arm] = coding.scores(hit, tasks[task])
            counts = usage[task.split("/")[0]][arm]
            counts["truncated"] += hit["finish_reason"] == "length"
            for field in ("prompt_tokens", "generated_tokens"):
                counts[field] += hit[field]
        for task, (first, second) in pairs.items():
            if task in seen or tuple(first) not in (ARMS, ARMS[::-1]) or tuple(second) != tuple(reversed(first)):
                raise ValueError("Unpaired task")
            seen.add(task)
            grouped[task.split("/")[0]].append((first, second))
    if seen != set(tasks) or any(len(rows) != coding.COHORT_SIZE for rows in grouped.values()):
        raise ValueError("Incomplete cohort")
    return {
        name: dict(usage=usage[name], metrics={k: analyze(rows, k) for k in METRICS}) for name, rows in grouped.items()
    }


def execute(args: argparse.Namespace) -> dict[str, Any]:
    revised = getattr(args, "revised", False)
    if not revised and getattr(args, "previous_order", None) is not None:
        raise ValueError("Unexpected prior order records")
    blocks, tasks = prepare(args.assets, read_model(args.model_file), revised=revised)
    if args.action == "freeze":
        return freeze(args.directory, blocks)
    verify(args.directory, blocks, args.study_sha256, check_bodies=args.action == "check")
    report = dict(study_sha256=args.study_sha256, scope=blocks["01"][0]["experiment"], confirmation_tasks=0)
    if args.action == "check":
        return report
    evidence, audited = audit(args, blocks)
    report["isolation"] = evidence
    digest = sha256(encode(report))
    if args.action == "grade":
        root = checked_path(args.results)
        if not root.is_relative_to(ROOT / ".venv"):
            raise ValueError("Use a private grading directory")
        root.mkdir(parents=True)
        indexes = {}
        for key, (plan, _) in blocks.items():
            params = argparse.Namespace(
                assets=args.assets,
                runtime=args.runtime,
                responses=args.responses / key,
                results=root / key,
                plan_sha256=sha256(encode(plan)),
            )
            indexes[key] = coding.grade_transfer(params, plan, audited[key])["receipts_sha256"]
        data = encode(dict(audit_sha256=digest, blocks=indexes))
        (root / "study.json").write_bytes(data)
        report["grades_sha256"] = sha256(data)
    elif args.action == "score":
        report["datasets"] = score(args, blocks, tasks, audited, digest)
        report["grades_sha256"] = args.grades_sha256
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--revised", action="store_true", help="Use the third rank window and revised installation")
    for name in ("assets", "directory", "model-file"):
        parser.add_argument("--" + name, required=True, type=Path)
    modes = parser.add_subparsers(dest="action", required=True)
    for action in ("freeze", "check", "audit", "grade", "score"):
        mode = modes.add_parser(action)
        if action != "freeze":
            mode.add_argument("--study-sha256", required=True)
        if action in ("audit", "grade", "score"):
            mode.add_argument("--previous", required=True, type=Path)
            mode.add_argument("--previous-order", type=Path, help="Prior six-block records required for --revised")
            mode.add_argument("--responses", required=True, type=Path)
        if action in ("grade", "score"):
            mode.add_argument("--results", required=True, type=Path)
        if action == "grade":
            mode.add_argument("--runtime", required=True, type=Path)
        if action == "score":
            mode.add_argument("--grades-sha256", required=True)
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
