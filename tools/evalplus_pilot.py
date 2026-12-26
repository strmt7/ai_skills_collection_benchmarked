"""Reproduce the EvalPlus sequence pilot without sending any model requests."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import prepare_karpathy_baseline as baseline
from _evalplus_extraction import PARSERS, extract
from _evalplus_pilot import (
    ARMS,
    DATASETS,
    IMAGE,
    ROOT,
    WHEELS,
    check_grade,
    grade,
    problems,
    read_pin,
    schedule,
    sha256,
)
from _overlay_inventory import MANIFEST_PATH
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

RELEASES = {
    "HumanEvalPlus.jsonl.gz": "humanevalplus_release/releases/download/v0.1.10",
    "MbppPlus.jsonl.gz": "mbppplus_release/releases/download/v0.2.0",
}
PACKAGES = {
    "tree_sitter": "e5/3f/1284fd331f72d4fd6683dc57b26c9bf55297ac8e4570b5c5670ce95473f2",
    "tree_sitter_python": "aa/cb/d9b0b67d037922d60cbe0359e0c86457c2da721bc714381a63e2c8e35eba",
    "evalplus": "13/66/de5ac13e00c681cff679c981b1bae98ab3b940fa3db2f0d8d70a0213424d",
    "numpy": "a4/1f/fcdce1061fba2bfb2e9bfda01fbd8132d5f7522a4f7c8e2b2f629d54ee38",
    "psutil": "b5/70/5d8df3b09e25bce090399cf48e452d25c935ab72dad19406c77f4e828045",
}


def prepare(assets: Path, *, with_extractor: bool = False) -> None:
    """Reuse verified local inputs. Never replace a different cache entry."""
    assets = checked_path(assets)
    if assets.is_relative_to(ROOT) and not assets.is_relative_to(ROOT / ".venv"):
        raise ValueError("Keep the cache outside tracked source")
    assets.mkdir(parents=True, exist_ok=True)
    for name, digest in (DATASETS | WHEELS | (PARSERS if with_extractor else {})).items():
        target = checked_path(assets / name)
        if target.exists():
            read_pin(target, digest)
            continue
        if name in RELEASES:
            url = f"https://github.com/evalplus/{RELEASES[name]}/{name}"
        else:
            url = f"https://files.pythonhosted.org/packages/{PACKAGES[name.split('-')[0]]}/{name}"
        with urllib.request.urlopen(url, timeout=60) as response:
            raw = response.read(16 * 1024**2 + 1)
        if sha256(raw) != digest:
            raise ValueError("Unexpected publisher download")
        stream = target.open("xb")
        try:
            with stream:
                stream.write(raw)
            read_pin(target, digest)
        except BaseException:
            target.unlink(missing_ok=True)
            raise


def fingerprint(value: Any) -> str:
    """Match the original, compact public schedule encoding."""
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode())


def require_digest(value: Any) -> None:
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("Missing or invalid evidence digest")


def _passed(result: dict[str, Any]) -> bool:
    """An extended success requires both native splits to pass."""
    return result["base"] == result["plus"] == "pass"


def outcome(row: dict[str, Any], problem: dict[str, Any]) -> bool | None:
    """Only native passes on both splits count. Missing measurements stay unresolved."""
    common = {"position", "request_sha256", "status"}
    if row["status"] in ("client_failed", "timed_out"):
        if set(row) != common:
            raise ValueError("Unexpected evidence for an interrupted request")
        return None
    if row["status"] != "completed" or set(row) != common | {
        "solution_sha256",
        "native_sha256",
        "transcript_sha256",
        "result",
        "finish_reason",
        "prompt_tokens",
        "generated_tokens",
    }:
        raise ValueError("Unexpected completion")
    for field in ("solution_sha256", "native_sha256", "transcript_sha256"):
        require_digest(row[field])
    if row["finish_reason"] not in ("stop", "length"):
        raise ValueError("Unexpected finish reason")
    if any(type(row[key]) is not int or row[key] < 0 for key in ("prompt_tokens", "generated_tokens")):
        raise ValueError("Invalid token counts")
    if not row["prompt_tokens"]:
        raise ValueError("Missing prompt cost")
    result = row["result"]
    check_grade(result, problem)
    native = {
        "task_id": result["task_id"],
        "cases": {split: result["cases"][split] for split in ("base", "plus")},
        "base": result["base"],
        "plus": result["plus"],
    }
    if sha256((json.dumps(native) + "\n").encode()) != row["native_sha256"]:
        raise ValueError("Native result differs from the published digest")
    return _passed(result)


Suite = dict[str, dict[str, Counter[str]]]


def empty_suite() -> Suite:
    return {
        "arms": {
            k: Counter(
                attempts=0,
                base=0,
                extended=0,
                unresolved=0,
                prompt_tokens=0,
                generated_tokens=0,
                output_limit=0,
            )
            for k in ARMS
        },
        "collection_vs": {k: Counter(wins=0, losses=0, ties=0, unresolved=0) for k in ARMS if k != "collection"},
    }


def paired_outcome(left: bool | None, right: bool | None) -> str:
    if left is None or right is None:
        return "unresolved"
    if left == right:
        return "ties"
    return "wins" if left else "losses"


def summarize(tasks: dict[str, dict[str, Any]], plan: dict[str, Any], report: dict[str, Any]) -> dict[str, Any]:
    """Pair assigned attempts within each task, preserving the original denominators."""
    if (
        set(report) != {"plan_sha256", "attempts"}
        or fingerprint(plan) != report["plan_sha256"]
        or type(plan["schema_version"]) is not int
        or plan["schema_version"] != 1
        or type(plan["options"]["num_ctx"]) is not int
        or type(plan["options"]["num_predict"]) is not int
        or not 0 < plan["options"]["num_predict"] < plan["options"]["num_ctx"]
        or plan["datasets"] != DATASETS
        or plan["wheels"] != WHEELS
        or plan["image"] != IMAGE
        or not isinstance(report["attempts"], list)
        or not isinstance(plan["schedule"], list)
    ):
        raise ValueError("Unbound study inputs")
    suites: dict[str, Suite] = defaultdict(empty_suite)
    scores: dict[str, bool | None] = {}
    seen: set[str] = set()
    transcripts: set[str] = set()
    actual = zip(schedule(tasks), plan["schedule"], report["attempts"], strict=True)
    for position, (slot, frozen, row) in enumerate(actual, 1):
        digest = row["request_sha256"]
        require_digest(digest)
        if (
            digest in seen
            or type(row["position"]) is not int
            or row["position"] != position
            or type(frozen["position"]) is not int
            or frozen != dict(slot, position=position, request_sha256=digest)
        ):
            raise ValueError("Duplicate or unexpected assignment")
        seen.add(digest)
        key, arm = slot["task_id"], slot["condition"]
        result = suites[key.split("/")[0]]
        counts = result["arms"][arm]
        counts["attempts"] += 1
        score = scores[arm] = outcome(row, tasks[key])
        if score is None:
            counts["unresolved"] += 1
        else:
            limits = plan["options"]
            if (
                row["transcript_sha256"] in transcripts
                or row["generated_tokens"] > limits["num_predict"]
                or row["prompt_tokens"] > limits["num_ctx"] - limits["num_predict"]
            ):
                raise ValueError("Repeated transcript or invalid token budget")
            transcripts.add(row["transcript_sha256"])
            counts["base"] += row["result"]["base"] == "pass"
            counts["extended"] += score
            counts["output_limit"] += row["finish_reason"] == "length"
            for field in ("prompt_tokens", "generated_tokens"):
                counts[field] += row[field]
        if len(scores) == len(ARMS):
            for control, pairs in result["collection_vs"].items():
                pairs[paired_outcome(scores["collection"], scores[control])] += 1
            scores.clear()
    return suites


def historical_guide(plan: dict[str, Any]) -> bytes:
    """Use the exact measured revision even after the maintained package changes."""
    from archive_catalog_source import git_bytes
    from validate_improved_skills import package_inventory

    if not isinstance(plan["source"], str) or not re.fullmatch("[a-f0-9]{40}", plan["source"]):
        raise ValueError("Missing intervention commit")
    package = package_inventory(ROOT / MANIFEST_PATH, plan["skill"], ROOT, commit=plan["source"])
    return git_bytes(ROOT, "cat-file", "blob", package["files"]["SKILL.md"]["git_blob"])


def verify_requests(tasks: dict[str, dict[str, Any]], plan: dict[str, Any], skill: bytes) -> None:
    """Rebuild the exact request bodies after validating the schedule. No inference."""
    guides = {
        "default": b"",
        "karpathy": read_pin(ROOT / baseline.TARGET, baseline.DIGEST),
        "collection": skill,
    }
    if plan["guide_sha256"] != {key: sha256(value) for key, value in guides.items()} or plan["available_tools"] != []:
        raise ValueError("Unexpected intervention")
    for slot in plan["schedule"]:
        system = plan["system"]
        guide = guides[slot["condition"]]
        if guide:
            system += "\n\n" + guide.decode("utf-8")
        request = {key: plan[key] for key in ("model", "options", "keep_alive", "stream", "think")}
        request["options"] = {
            key: plan["options"][key] for key in ("num_ctx", "num_predict", "temperature", "top_p", "seed")
        }
        if request["options"] != plan["options"]:
            raise ValueError("Unexpected model options")
        request["messages"] = [
            {"role": "system", "content": system},
            {"role": "user", "content": plan["user_prefix"] + tasks[slot["task_id"]]["prompt"]},
        ]
        wire = json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode()
        if sha256(wire) != slot["request_sha256"]:
            raise ValueError("Reconstructed request differs from the frozen schedule")


def _transitions(
    schedule_rows: list[dict[str, Any]], raw: list[dict[str, Any]], extracted: list[dict[str, Any]]
) -> dict[str, dict[str, Counter[str]]]:
    """Pair validated grades to expose gains and regressions hidden by equal totals."""
    changes: dict[str, dict[str, Counter[str]]] = defaultdict(dict)
    for slot, before, after in zip(schedule_rows, raw, extracted, strict=True):
        suite = changes[slot["task_id"].split("/")[0]]
        arm = slot["condition"]
        if arm not in suite:
            suite[arm] = Counter(
                both_pass=0,
                raw_only=0,
                extracted_only=0,
                neither_pass=0,
                unresolved=0,
                changed_replies=0,
                flips_without_byte_change=0,
            )
        counts = suite[arm]
        if before["status"] != "completed":
            counts["unresolved"] += 1
            continue
        left = _passed(before["result"])
        right = _passed(after["result"])
        if left == right:
            counts["both_pass" if left else "neither_pass"] += 1
        else:
            counts["raw_only" if left else "extracted_only"] += 1
        if before["solution_sha256"] != after["solution_sha256"]:
            counts["changed_replies"] += 1
        elif left != right:
            counts["flips_without_byte_change"] += 1
    return changes


def compare_extraction(
    tasks: dict[str, dict[str, Any]], plan: dict[str, Any], raw: dict[str, Any], extraction: dict[str, Any]
) -> dict[str, Any]:
    """The secondary view must use the exact same replies, costs, order and denominators."""
    primary = summarize(tasks, plan, raw)
    if (
        set(extraction) != {"raw_sha256", "parsers", "records"}
        or extraction["raw_sha256"] != fingerprint(raw)
        or extraction["parsers"] != PARSERS
        or not isinstance(extraction["records"], list)
    ):
        raise ValueError("Unbound extraction study")
    attempts = []
    for row, update in zip(raw["attempts"], extraction["records"], strict=True):
        if row["status"] != "completed":
            if update != {"position": row["position"], "status": row["status"]} or type(update["position"]) is not int:
                raise ValueError("An interrupted request must keep its position and status without a grade")
            attempts.append(row)
            continue
        if (
            not isinstance(update, dict)
            or set(update) != {"position", "original_sha256", "solution_sha256", "native_sha256", "result"}
            or update["original_sha256"] != row["solution_sha256"]
        ):
            raise ValueError("Expected one extraction for each completed reply")
        attempts.append({**row, **{k: v for k, v in update.items() if k != "original_sha256"}})
    secondary = summarize(tasks, plan, dict(plan_sha256=raw["plan_sha256"], attempts=attempts))
    return {
        "raw": primary,
        "publisher_extraction": secondary,
        "transitions": _transitions(plan["schedule"], raw["attempts"], attempts),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("prepare", help="Download and verify the five pinned assets")
    setup.add_argument("--with-extractor", action="store_true", help="Include the two pinned parser wheels")
    parse = commands.add_parser("extract", help="Apply EvalPlus preprocessing in a separate container")
    parse.add_argument("--runtime", required=True, type=Path)
    parse.add_argument("--output", required=True, type=Path)
    parse.add_argument("--entries", required=True, type=Path)
    parse.add_argument("--sha256", required=True)
    commands.add_parser("schedule", help="Recompute the public assignment order")
    run = commands.add_parser("grade", help="Execute one submitted module in the qualified local Docker runtime")
    run.add_argument("--runtime", required=True, type=Path)
    run.add_argument("--output", required=True, type=Path)
    run.add_argument("--task", required=True)
    mode = run.add_mutually_exclusive_group(required=True)
    mode.add_argument("--solution", type=Path)
    mode.add_argument("--reference-control", action="store_true")
    run.add_argument("--sha256")
    report = commands.add_parser("summarize", help="Recompute published results from paired attempts")
    report.add_argument("--plan", type=Path, required=True)
    report.add_argument("--observations", type=Path, required=True)
    report.add_argument("--extracted", type=Path, help="Also report publisher preprocessing for the same replies")
    report.add_argument(
        "--verify-requests",
        action="store_true",
        help="Rebuild every request from Git history and the prepared Karpathy baseline",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            prepare(args.assets, with_extractor=args.with_extractor)
            result: Any = {"verified": len(DATASETS) + len(WHEELS) + (len(PARSERS) if args.with_extractor else 0)}
        elif args.command == "extract":
            entries = strict_json(read_pin(checked_path(args.entries), args.sha256))
            result = extract(args.assets, args.runtime, args.output, entries)
        elif args.command == "grade":
            if (args.solution is None) != (args.sha256 is None):
                parser.error("--sha256 is required exactly when submitting a solution")
            solution = None if args.reference_control else read_pin(checked_path(args.solution), args.sha256)
            result = grade(args.assets, args.runtime, args.output, args.task, solution)
        elif args.command == "schedule":
            result = schedule(problems(args.assets))
        else:
            tasks = problems(args.assets)
            plan = strict_json(args.plan.read_bytes())
            report = strict_json(args.observations.read_bytes())
            if args.extracted:
                result = compare_extraction(tasks, plan, report, strict_json(args.extracted.read_bytes()))
            else:
                result = summarize(tasks, plan, report)
            if args.verify_requests:
                verify_requests(tasks, plan, historical_guide(plan))
                result["verified_requests"] = len(plan["schedule"])
    except (*REPORT_ERRORS, RuntimeError, subprocess.SubprocessError):
        print(json.dumps({"ok": False, "error": "Invalid or unavailable EvalPlus inputs or execution"}))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
