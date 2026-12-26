"""Freeze and replay the entire EleutherAI aime25 test split for a paired local Muse study."""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import tempfile
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

from _muse_pair import (
    ARMS,
    Pair,
    bound_replies,
    compare,
    completion,
    encode,
    options,
    pinned,
    progress,
    read_model,
    save,
    sha256,
)
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from muse_reasoning import SKILL

DATASET = "563bb8404243c5f09de6ec262f2db674fe5bce9b"
HARNESS = "65a25f43a712bceced763bcb2a1e31e16936253f"
FILES = {
    "test.jsonl": "b4e273c02d3e7fe1b74b59eae768fc8230bfb0f79539890cb56f4361caac0331",
    "aime25.yaml": "7c0fda485c9f5f8bc52027d6f3100b7359457f4025f5838b21289848c689b988",
    "utils.py": "e5072ebf08479745698bec6cfa103faa4f3ac5764db09bcbe760953227f9082b",
}
GUIDE = "691ac03b4605be4045f2776045ce4abe855b7b4aa0e2d33940cd3436b68e4f33"
SIZE = 30
Score = Callable[[dict[str, Any], list[str]], dict[str, int]]


def publisher(source: bytes) -> Score:
    """Load only the reviewed, digest-pinned scorer, never the asset directory or a model client."""
    if sha256(source) != FILES["utils.py"] or not __debug__:
        raise ValueError("Unexpected scorer or disabled assertions")
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "utils.py"
        path.write_bytes(source)
        spec = importlib.util.spec_from_file_location("_aime25_scorer", path)
        if spec is None or spec.loader is None:
            raise ImportError("Cannot load scorer")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        score: Score = module.process_results
    return score


def frame(raw: bytes) -> list[dict[str, Any]]:
    rows = [strict_json(line) for line in raw.splitlines()]
    if (
        len(rows) != SIZE
        or len({r["id"] for r in rows}) != SIZE
        or len({r["problem"] for r in rows}) != SIZE
        or any(not r["problem"].strip() or type(r["answer"]) is not int for r in rows)
    ):
        raise ValueError("Unexpected test split")
    return rows


def prompts(config: bytes, rows: list[dict[str, Any]]) -> list[str]:
    """The pinned YAML declares a single JSON-quoted template with a literal placeholder."""
    (template,) = [
        json.loads(line.split(": ", 1)[1]) for line in config.decode().splitlines() if line.startswith("doc_to_text: ")
    ]
    if template.count("{{problem}}") != 1:
        raise ValueError("Unexpected prompt template")
    return [template.replace("{{problem}}", r["problem"]) for r in rows]


def campaign(tasks: list[str], guide: bytes, model: str) -> tuple[dict[str, Any], list[bytes]]:
    if len(tasks) != SIZE or sha256(guide) != GUIDE:
        raise ValueError("Unexpected split or guide")
    settings = options(model)
    schedule = []
    requests = []
    for i, prompt in enumerate(tasks):
        for arm in ARMS if i % 2 == 0 else ARMS[::-1]:
            body = guide.decode() + "\n\n" + prompt if arm == "collection" else prompt
            request = encode({**settings, "messages": [{"role": "user", "content": body}]})
            requests.append(request)
            schedule.append({"position": len(requests), "row": i, "condition": arm, "request_sha256": sha256(request)})
    return {
        "schema_version": 1,
        "scope": "public_development",
        "task": "aime25",
        "dataset_revision": DATASET,
        "harness_revision": HARNESS,
        "files": FILES,
        "guide_sha256": GUIDE,
        "skill": SKILL.parent.name,
        "options": settings,
        "primary": "exact_match",
        "available_tools": [],
        "schedule": schedule,
    }, requests


def grade(score: Score, row: dict[str, Any], text: str) -> bool:
    result = score(row, [text])["exact_match"]
    if type(result) is not int or result not in (0, 1):
        raise ValueError("Invalid native grade")
    return bool(result)


def summarize(
    rows: list[dict[str, Any]], plan: dict[str, Any], replies: dict[int, bytes], score: Score
) -> dict[str, Any]:
    """One response per assignment. Keep every truncation and grade only the delivered text."""
    pairs: list[Pair] = [{} for _ in rows]
    usage = {a: Counter(prompt_tokens=0, generated_tokens=0, truncated=0) for a in ARMS}
    grades = []
    for slot in plan["schedule"]:
        arm, i = slot["condition"], slot["row"]
        text, meta = completion(replies[slot["position"]])
        passed = grade(score, rows[i], text.decode())
        pairs[i][arm] = {"exact": passed}
        grades.append(passed)
        for k in ("prompt_tokens", "generated_tokens"):
            usage[arm][k] += meta[k]
        usage[arm]["truncated"] += meta["finish_reason"] == "length"
    return {
        "plan_sha256": sha256(encode(plan)),
        "grades_in_assignment_order": grades,
        "exact_match": compare(pairs, "exact"),
        "usage": usage,
    }


def format_checks(rows: list[dict[str, Any]], replies: dict[int, bytes], grades: list[bool]) -> dict[str, list[bool]]:
    """Post hoc diagnostics on the delivered text only. Never assign a grade from a digit match."""
    plain = []
    hits = []
    for i, passed in zip(range(2 * len(rows)), grades, strict=True):
        body, _ = completion(replies[i + 1])
        text = body.decode().strip()
        digits = re.findall("[0-9]+", text)
        plain.append(re.fullmatch("[0-9]+", text) is not None)
        hits.append(not passed and bool(digits) and digits[-1] == str(rows[i // 2]["answer"]))
    return {"ascii_digits_only": plain, "failed_last_digit_run_matches_target": hits}


def run(args: argparse.Namespace) -> dict[str, Any]:
    assets = {k: pinned(args.assets / k, v) for k, v in FILES.items()}
    rows = frame(assets["test.jsonl"])
    tasks = prompts(assets["aime25.yaml"], rows)
    guide = pinned(SKILL, GUIDE)
    score = publisher(assets["utils.py"])
    for row in rows:
        if not grade(score, row, str(row["answer"])) or grade(score, row, ""):
            raise ValueError("Scorer control failed")
    if args.action == "freeze":
        plan, requests = campaign(tasks, guide, read_model(args.model_file))
        return save(plan, requests, args.directory)
    raw = pinned(args.directory / "plan.json", args.plan_sha256)
    plan, requests = campaign(tasks, guide, strict_json(raw)["options"]["model"])
    if encode(plan) != raw:
        raise ValueError("Plan mismatch")
    tracking = args.action == "progress"
    replies = bound_replies(args.directory, args.responses, plan, requests, allow_missing=tracking)
    if tracking:
        return progress(plan, replies)
    result = summarize(rows, plan, replies, score)
    if args.format_diagnostics:
        result["exploratory_format_checks"] = format_checks(rows, replies, result["grades_in_assignment_order"])
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--directory", required=True, type=Path)
    modes = parser.add_subparsers(dest="action", required=True)
    modes.add_parser("freeze").add_argument("--model-file", type=Path, required=True)
    for mode in ("summarize", "progress"):
        replay = modes.add_parser(mode)
        replay.add_argument("--responses", required=True, type=Path)
        replay.add_argument("--plan-sha256", required=True)
        if mode == "summarize":
            replay.add_argument("--format-diagnostics", action="store_true", help="Include post hoc format flags")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = run(args)
    except REPORT_ERRORS:
        print(json.dumps({"ok": False, "error": "Invalid AIME inputs or incomplete evidence"}))
        return 1
    print(json.dumps({"ok": True, **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
