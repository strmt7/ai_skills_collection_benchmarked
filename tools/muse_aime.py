"""Freeze and replay paired Muse studies on the complete math-ai 2025 and MathArena 2026 AIME splits."""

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
from _paired_randomization import balanced_test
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
AIME26_DATASET = "d61f486805306e6e6b5913504c07763a99e1b112"
AIME26_SHA256 = "16af8ab3685579570b803b34eafe165ebe964335d67be07e78590f9e054bd4cb"
FORMAT = "Return only the final integer in ASCII digits with no leading zeros, explanation or markup."
# One uniform draw of 15 zero-based positions without replacement, frozen before inference.
GUIDED_FIRST = (0, 3, 5, 6, 8, 9, 10, 14, 18, 19, 20, 21, 22, 23, 24)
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


def sources(study: str) -> tuple[str, str, dict[str, str]]:
    if study == "aime25":
        return "test.jsonl", DATASET, FILES
    if study == "aime26":
        return (
            "aime2026.jsonl",
            AIME26_DATASET,
            {
                "aime2026.jsonl": AIME26_SHA256,
                "aime25.yaml": FILES["aime25.yaml"],
                "utils.py": FILES["utils.py"],
            },
        )
    raise ValueError("Unknown study")


def assignments(study: str, tasks: list[str]) -> list[tuple[str, bool]]:
    """Keep the original prompt and order for 2025. Only 2026 uses balanced randomization."""
    if len(tasks) != SIZE:
        raise ValueError("Unexpected task count")
    if study == "aime25":
        return [(task, bool(i % 2)) for i, task in enumerate(tasks)]
    marker = "\nAnswer:"
    if study != "aime26" or not all(task.endswith(marker) for task in tasks):
        raise ValueError("Unexpected delivery template")
    return [(task.removesuffix(marker) + "\n" + FORMAT + marker, i in GUIDED_FIRST) for i, task in enumerate(tasks)]


def campaign(
    tasks: list[str], guide: bytes, model: str, *, study: str = "aime25"
) -> tuple[dict[str, Any], list[bytes]]:
    if sha256(guide) != GUIDE:
        raise ValueError("Unexpected guide")
    settings = options(model)
    _, revision, files = sources(study)
    schedule = []
    requests = []
    for i, (prompt, guided_first) in enumerate(assignments(study, tasks)):
        for arm in ARMS[::-1] if guided_first else ARMS:
            body = guide.decode() + "\n\n" + prompt if arm == "collection" else prompt
            request = encode({**settings, "messages": [{"role": "user", "content": body}]})
            requests.append(request)
            schedule.append({"position": len(requests), "row": i, "condition": arm, "request_sha256": sha256(request)})
    return {
        "schema_version": 1,
        "scope": "public_development",
        "task": study,
        "dataset_revision": revision,
        "harness_revision": HARNESS,
        "files": files,
        **({"format_instruction": FORMAT, "guided_first_rows": list(GUIDED_FIRST)} if study == "aime26" else {}),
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
    compliant = []
    literal = []
    for slot in plan["schedule"]:
        arm, i = slot["condition"], slot["row"]
        text, meta = completion(replies[slot["position"]])
        answer = text.decode()
        passed = grade(score, rows[i], answer)
        pairs[i][arm] = {"exact": passed}
        grades.append(passed)
        if plan["task"] == "aime26":
            compliant.append(re.fullmatch(r"0|[1-9][0-9]*", answer.strip()) is not None)
            literal.append(answer.strip() == str(rows[i]["answer"]))
            pairs[i][arm].update(format=compliant[-1], literal=literal[-1])
        for k in ("prompt_tokens", "generated_tokens"):
            usage[arm][k] += meta[k]
        usage[arm]["truncated"] += meta["finish_reason"] == "length"
    result: dict[str, Any] = {
        "plan_sha256": sha256(encode(plan)),
        "grades_in_assignment_order": grades,
        "exact_match": compare(pairs, "exact"),
        "usage": usage,
    }
    if plan["task"] == "aime26":
        result["randomization"] = balanced_test(
            list(zip(grades[::2], grades[1::2], strict=True)),
            [slot["condition"] == "collection" for slot in plan["schedule"][::2]],
        )
        result["delivery"] = {
            "format_compliant": compliant,
            "literal_correct": literal,
            "format": compare(pairs, "format"),
            "literal": compare(pairs, "literal"),
        }
    return result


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
    dataset, _, files = sources(args.study)
    assets = {k: pinned(args.assets / k, v) for k, v in files.items()}
    rows = frame(assets[dataset])
    tasks = prompts(assets["aime25.yaml"], rows)
    guide = pinned(SKILL, GUIDE)
    score = publisher(assets["utils.py"])
    for row in rows:
        if not grade(score, row, str(row["answer"])) or grade(score, row, ""):
            raise ValueError("Scorer control failed")
    if args.action == "freeze":
        plan, requests = campaign(tasks, guide, read_model(args.model_file), study=args.study)
        return save(plan, requests, args.directory)
    raw = pinned(args.directory / "plan.json", args.plan_sha256)
    plan, requests = campaign(tasks, guide, strict_json(raw)["options"]["model"], study=args.study)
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
    parser.add_argument("--study", choices=("aime25", "aime26"), default="aime25")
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
