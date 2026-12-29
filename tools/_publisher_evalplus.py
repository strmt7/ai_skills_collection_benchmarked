"""Capture bounded EvalPlus windows and replay all native grades before comparing conditions."""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any

import _evalplus_extraction as extraction
import _evalplus_pilot as evaluator
from _confirmation import publisher_digest
from _muse_pair import ARMS, Pair, compare, completion, encode, pinned, sha256
from _muse_windows import Block
from _native_benchmark_runtime import packet_identity, verify_worker_processes
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

FAMILIES = {"humaneval", "mbpp"}
METRICS = ("extracted", "raw", "extracted_base", "raw_base")


def grader_sha256() -> str:
    files = (
        "_publisher_evalplus.py",
        "_evalplus_pilot.py",
        "_evalplus_extraction.py",
        "_evalplus_extract_worker.py",
        "_evalplus_worker.py",
        "_native_benchmark_runtime.py",
        "_muse_pair.py",
        "_trial_transcript.py",
    )
    return sha256(encode({name: sha256(Path(__file__).with_name(name).read_bytes()) for name in files}))


def check_grader(drafts: dict[str, dict[str, Any]], assets: Path) -> None:
    digest = grader_sha256()
    selected = drafts.keys() & FAMILIES
    if not selected or any(drafts[f]["grader_sha256"] != digest for f in selected):
        raise ValueError("Missing EvalPlus family or different grader")
    for name, expected in (evaluator.WHEELS | extraction.PARSERS).items():
        evaluator.read_pin(assets / name, expected)


def _tasks(assets: Path) -> dict[str, Any]:
    return {
        publisher_digest(name.removesuffix("Plus.jsonl.gz").lower(), row["task_id"]): row
        for name in evaluator.DATASETS
        for row in evaluator.publisher_rows(assets, name)
    }


def _read(path: Path) -> dict[str, Any]:
    with checked_path(path).open("rb") as stream:
        raw = stream.read(1024**2 + 1)
    if len(raw) > 1024**2:
        raise ValueError("Oversized worker evidence")
    value = strict_json(raw)
    if not isinstance(value, dict):
        raise ValueError("Invalid worker evidence")
    return value


def _native(
    folder: Path, files: dict[str, bytes], receipt: dict[str, Any], seen: set[str], *, extracting: bool = False
) -> Any:
    """Reconstruct the bytes accepted by the staging client, including code, wheels and task."""
    label, script, limits = (
        ("extract", "extract.py", extraction.LIMITS)
        if extracting
        else ("evaluate", "worker.py", evaluator.TRANSFER_LIMITS)
    )
    lease = _read(folder / "lease.json")
    identity = lease["container_id"]
    ack = _read(folder / "packet/stdout.native")
    if (
        not isinstance(identity, str)
        or not identity
        or identity in seen
        or lease["stage"] != "closed"
        or lease["image_id"] != evaluator.IMAGE_ID
        or encode(lease["resources"]) != encode(asdict(limits))
        or encode(ack) != encode(packet_identity(files))
        or ack["sha256"] != receipt["packet_sha256"]
    ):
        raise ValueError("Unbound or unfinished EvalPlus worker")
    seen.add(identity)
    verify_worker_processes(folder, identity, entrypoint=script)
    (stream,) = (folder / "client").glob(f"*-{label}.stdout.native")
    return strict_json(pinned(stream, receipt["native_sha256"]))


def _verdict(
    folder: Path, task: dict[str, Any], solution: bytes, wheels: dict[str, bytes], seen: set[str], runtime: Path | None
) -> tuple[bool, bool, str, bool]:
    if runtime is not None:
        evaluator.grade_task(runtime, folder, task, solution, wheels, cohort=evaluator.Cohort.TRANSFER)
    receipt = _read(folder / "grade.json")
    files = evaluator.grading_files(task, solution, wheels)
    result = _native(folder, files, receipt, seen)
    evaluator.check_grade(result, task)
    if (
        receipt["worker_sha256"] != sha256(files["worker.py"])
        or receipt["solution_sha256"] != sha256(solution)
        or encode(receipt["result"]) != encode(result)
    ):
        raise ValueError("EvalPlus grade does not match the submission")
    base = result["base"] == "pass"
    return (
        base and result["plus"] == "pass",
        base,
        sha256(encode(receipt)),
        "timeout" in (result["base"], result["plus"]),
    )


def _window(
    args: argparse.Namespace,
    window: str,
    plan: dict[str, Any],
    hashes: dict[int, str],
    tasks: dict[str, Any],
    wheels: dict[str, bytes],
    seen: set[str],
) -> list[dict[str, Any]]:
    """One extraction per window. A changed module always gets a separate fresh grade."""
    folder = checked_path(args.evalplus_grades / window)
    runtime = args.evalplus_runtime
    entries = []
    replies = []
    problems = {}
    for slot in plan["schedule"]:
        n = slot["position"]
        task = tasks[slot["task_id"]]
        problems[task["task_id"]] = task
        raw = pinned(args.responses / window / f"{n:03}.response.json", hashes[n])
        reply, meta = completion(raw)
        entries.append(dict(task_id=task["task_id"], solution=reply.decode()))
        replies.append((slot, task, reply, meta))
    extracted = folder / "extraction"
    if runtime is not None:
        folder.mkdir(parents=True, mode=0o700)
        extraction.extract_tasks(args.evalplus, runtime, extracted, entries, problems)
    files = extraction.extraction_files(args.evalplus, entries, problems)
    receipt = _read(extracted / "extraction.json")
    cleaned = _native(extracted, files, receipt, seen, extracting=True)
    if not isinstance(cleaned, list) or not all(isinstance(s, str) for s in cleaned):
        raise ValueError("Invalid extracted modules")

    grades = []
    for (slot, task, reply, meta), text, record in zip(replies, cleaned, receipt["records"], strict=True):
        n = slot["position"]
        module = pinned(extracted / f"{n:02}.py", sha256(text.encode()))
        expected = dict(
            position=n, task_id=task["task_id"], original_sha256=sha256(reply), solution_sha256=sha256(module)
        )
        if encode(record) != encode(expected):
            raise ValueError("Misassigned extraction")
        path = folder / f"{n:03}"
        original = _verdict(path / "raw", task, reply, wheels, seen, runtime)
        published = original if reply == module else _verdict(path / "extracted", task, module, wheels, seen, runtime)
        metrics = dict(raw=original[0], raw_base=original[1], extracted=published[0], extracted_base=published[1])
        grades.append(
            dict(
                slot=slot,
                metrics=metrics,
                metadata=meta,
                raw_timeout=original[3],
                extracted_timeout=published[3],
                raw_sha256=original[2],
                extracted_sha256=published[2],
            )
        )
    seal = encode(
        dict(
            plan_sha256=sha256(encode(plan)),
            records_sha256=args.records_sha256,
            extraction_sha256=sha256(encode(receipt)),
            grades=grades,
        )
    )
    path = folder / "window.json"
    if runtime is not None:
        with path.open("xb") as stream:
            stream.write(seal)
    else:
        pinned(path, sha256(seal))
    return grades


def _summarize(
    draft: dict[str, Any], grades: list[dict[str, Any]], tasks: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    observations: dict[str, Pair] = {}
    usage = {
        a: Counter(prompt_tokens=0, generated_tokens=0, truncated=0, raw_timeout=0, extracted_timeout=0) for a in ARMS
    }
    for grade in grades:
        slot, meta = grade["slot"], grade["metadata"]
        key, arm = slot["task_id"], slot["condition"]
        pair = observations.setdefault(key, {})
        if arm in pair:
            raise ValueError("Repeated EvalPlus response")
        pair[arm] = grade["metrics"]
        usage[arm]["truncated"] += meta["finish_reason"] == "length"
        for field in ("raw_timeout", "extracted_timeout"):
            usage[arm][field] += grade[field]
        for field in ("prompt_tokens", "generated_tokens"):
            usage[arm][field] += meta[field]
    paired = []
    order: dict[str, list[Pair]] = {}
    outcomes = []
    counts: Counter[str] = Counter()
    for task in draft["pairs"]:
        key = task["publisher_id_sha256"]
        pair = observations.pop(key)
        if set(pair) != set(ARMS):
            raise ValueError("Incomplete EvalPlus pair")
        paired.append(pair)
        order.setdefault(next(iter(pair)), []).append(pair)
        counts.update(
            base=len(tasks[key]["base_input"]),
            plus=len(tasks[key]["plus_input"]),
            without_additional_cases=int(not tasks[key]["plus_input"]),
        )
        outcomes.append({**task, **{a: pair[a]["extracted"] for a in ARMS}})
    if observations or not paired:
        raise ValueError("Unmatched EvalPlus task")
    result = dict(
        overall=compare(paired, "extracted"),
        secondary={key: compare(paired, key) for key in METRICS[1:]},
        by_first={arm: compare(rows, "extracted") for arm, rows in order.items()},
        assigned_cases_per_condition=counts,
        usage=usage,
    )
    return result, dict(draft, pairs=outcomes)


def run(
    args: argparse.Namespace,
    blocks: dict[str, Block],
    audited: dict[str, dict[int, str]],
    drafts: dict[str, dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Capture only explicitly named windows. Offline scoring requires all assigned windows."""
    root = checked_path(args.evalplus_grades)
    if not root.is_relative_to(evaluator.ROOT / ".venv") or root == evaluator.ROOT / ".venv":
        raise ValueError("Use a private EvalPlus evidence directory")
    windows = {key: plan for key, (plan, _) in blocks.items() if plan["benchmark"] in FAMILIES}
    capture = args.evalplus_runtime is not None
    if capture:
        chosen = args.grade_windows
        if (
            not 1 <= len(chosen) <= 8
            or len(set(chosen)) != len(chosen)
            or any(key not in windows or (root / key).exists() for key in chosen)
        ):
            raise ValueError("Expected new EvalPlus windows")
        windows = {key: windows[key] for key in chosen}
    elif {entry.name for entry in root.iterdir()} != set(windows):
        raise ValueError("Incomplete EvalPlus evidence")
    tasks = _tasks(args.evalplus)
    wheels = {name: evaluator.read_pin(args.evalplus / name, digest) for name, digest in evaluator.WHEELS.items()}
    seen: set[str] = set()
    rows: dict[str, list[dict[str, Any]]] = {}
    for window, plan in windows.items():
        grades = _window(args, window, plan, audited[window], tasks, wheels, seen)
        rows.setdefault(plan["benchmark"], []).extend(grades)
    if capture:
        return dict(graded_windows=list(windows), graded_responses=sum(map(len, rows.values()))), {}
    reports, outcomes = {}, {}
    for name in sorted(drafts.keys() & FAMILIES):
        reports[name], outcomes[name] = _summarize(drafts[name], rows[name], tasks)
    return reports, outcomes
