"""Freeze and replay the paired Muse math and deduction development sample. Offline only."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from _muse_pair import ARMS, Pair, compare, completion, encode, options, read_model, save, sha256
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

SKILL = (
    Path(__file__).resolve().parents[1]
    / "benchmarks/agent-effectiveness/development/muse-reasoning-v1/check-a-derived-answer/SKILL.md"
)
DATA = {
    "test.jsonl": "3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14",
    "logical_deduction_seven_objects.json": "2896c7e3482eea318dd37bcc370d24ec3cc91e8374c1784287b5dbd38a529e33",
    "multistep_arithmetic_two.json": "c9d5a6433c9b78256422a15c78463949c8bec8d85607aa28b52d7234ad4a8595",
    "tracking_shuffled_objects_seven_objects.json": "b59fd05b850c37cf57cb514ae1e6975c00b1638ade2291722056b2af3c54084d",
}
NAMES = ("GSM8K", "BBH deduction", "BBH arithmetic", "BBH object tracking")
PROMPTS = (
    "End your response with #### followed by a space and the numeric answer.",
    "Return only the letter of the correct option enclosed in parentheses.",
    "Return only the final integer.",
    "Return only the letter of the correct option enclosed in parentheses.",
)
SAMPLE = 4


def pinned(path: Path, expected: str) -> bytes:
    with checked_path(path).open("rb") as stream:
        raw = stream.read(8 * 1024**2 + 1)
    if len(raw) > 8 * 1024**2 or sha256(raw) != expected:
        raise ValueError("Unbound input")
    return raw


def numeric(answer: str) -> str | None:
    """GSM8K publisher extraction rule. Only the first marked number counts."""
    match = re.search(r"#### (-?[0-9.,]+)", answer)
    return match[1].replace(",", "") if match else None


def correct(suite: str, text: str, target: str) -> bool:
    if suite == "GSM8K":
        gold = numeric(target)
        if gold is None:
            raise ValueError("Missing numeric reference")
        return numeric(text) == gold
    if suite not in NAMES:
        raise ValueError("Unknown task family")
    return text.strip() == target


def select(assets: Path) -> list[list[tuple[str, str, str]]]:
    """Rank public row numbers by digest, independently of prompts, answers and the skill."""
    selected = []
    for name in DATA:
        raw = pinned(assets / name, DATA[name])
        gsm = name == "test.jsonl"
        rows = [strict_json(line) for line in raw.splitlines()] if gsm else strict_json(raw)["examples"]
        if len(rows) != (1319 if gsm else 250):
            raise ValueError("Unexpected frame")
        ids = sorted(range(len(rows)), key=lambda i: sha256(f"derived-answer-v1/{name}/{i}".encode()))[:SAMPLE]
        selected.append(
            [
                (f"{name}/{i}", rows[i]["question" if gsm else "input"], rows[i]["answer" if gsm else "target"])
                for i in ids
            ]
        )
    return selected


def campaign(
    groups: list[list[tuple[str, str, str]]], guide: bytes, model: str
) -> tuple[dict[str, Any], list[bytes], dict[str, str]]:
    """One user message per call. Private references never enter requests or assignment records."""
    settings = options(model)
    if len(groups) != len(NAMES) or any(len(group) != SAMPLE for group in groups) or not guide.strip():
        raise ValueError("Invalid cohort or guide")
    answers: dict[str, str] = {}
    schedule = []
    requests = []
    for i in range(SAMPLE):
        for j, group in enumerate(groups):
            task, prompt, answer = group[i]
            if task in answers or not prompt.strip() or not answer.strip():
                raise ValueError("Invalid task")
            answers[task] = answer
            for arm in ARMS if (i + j) % 2 == 0 else ARMS[::-1]:
                prefix = guide.decode() + "\n\n" if arm == "collection" else ""
                body = prefix + PROMPTS[j] + "\n\n" + prompt
                raw = encode({**settings, "messages": [{"role": "user", "content": body}]})
                requests.append(raw)
                schedule.append(
                    {
                        "position": len(requests),
                        "task_id": task,
                        "suite": NAMES[j],
                        "condition": arm,
                        "request_sha256": sha256(raw),
                    }
                )
    return (
        {
            "schema_version": 1,
            "scope": "public_development",
            "datasets": DATA,
            "skill": SKILL.parent.name,
            "guide_sha256": sha256(guide),
            "options": settings,
            "primary": "gsm8k_first_marked_number_bbh_exact_trimmed",
            "available_tools": [],
            "schedule": schedule,
        },
        requests,
        answers,
    )


def summarize(plan: dict[str, Any], answers: dict[str, str], replies: dict[int, bytes]) -> dict[str, Any]:
    """Keep unknown answers unresolved and wrong-format answers incorrect."""
    scores: dict[str, dict[str, Pair]] = {name: {} for name in NAMES}
    costs = {
        name: {arm: Counter(assigned=0, measured=0, truncated=0, prompt_tokens=0, generated_tokens=0) for arm in ARMS}
        for name in NAMES
    }
    seen: set[str] = set()
    for slot in plan["schedule"]:
        task, arm, n, name = (slot[key] for key in ("task_id", "condition", "position", "suite"))
        pair = scores[name].setdefault(task, {})
        counts = costs[name][arm]
        counts["assigned"] += 1
        if n not in replies:
            continue
        text, metadata = completion(replies[n])
        if metadata["transcript_sha256"] in seen or metadata["model"] != plan["options"]["model"]:
            raise ValueError("Unexpected or reused response")
        seen.add(metadata["transcript_sha256"])
        pair[arm] = {"exact": correct(name, text.decode(), answers[task])}
        counts["measured"] += 1
        counts["truncated"] += metadata["finish_reason"] == "length"
        for key in ("prompt_tokens", "generated_tokens"):
            counts[key] += metadata[key]
    if len(seen) != len(replies):
        raise ValueError("Unassigned response")
    return {
        "scope": plan["scope"],
        "model": "Muse",
        "plan_sha256": sha256(encode(plan)),
        "complete": len(seen) == len(plan["schedule"]),
        "datasets": {
            name: {"arms": costs[name], "metrics": {"exact": compare(list(scores[name].values()), "exact")}}
            for name in NAMES
        },
    }


def replay(args: argparse.Namespace) -> dict[str, Any]:
    """Reconstruct assignment and score directly from the frozen request and unedited response bytes."""
    directory = checked_path(args.directory)
    raw = pinned(directory / "plan.json", args.plan_sha256)
    recorded = strict_json(raw)
    plan, requests, answers = campaign(select(args.assets), SKILL.read_bytes(), recorded["options"]["model"])
    if encode(plan) != raw:
        raise ValueError("Different plan or candidate")
    replies = {}
    for n, body in enumerate(requests, 1):
        pinned(directory / f"{n:03d}.request.json", sha256(body))
        item = args.responses / f"{n:03d}.meta.json"
        if not item.exists():
            continue
        with checked_path(item).open("rb") as stream:
            raw_meta = stream.read(8193)
        if len(raw_meta) > 8192:
            raise ValueError("Excessive metadata")
        meta = strict_json(raw_meta)
        if (
            type(meta["position"]) is not int
            or meta["position"] != n
            or meta["plan_sha256"] != args.plan_sha256
            or meta["request_sha256"] != sha256(body)
            or meta["resolved"] != plan["options"]["model"]
        ):
            raise ValueError("Response belongs to another request")
        replies[n] = pinned(args.responses / f"{n:03d}.response.json", meta["response_sha256"])
    return summarize(plan, answers, replies)


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--directory", required=True, type=Path)
    modes = parser.add_subparsers(dest="action", required=True)
    modes.add_parser("freeze").add_argument("--model-file", type=Path, required=True)
    output = modes.add_parser("summarize")
    output.add_argument("--plan-sha256", required=True)
    output.add_argument("--responses", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.action == "freeze":
            plan, requests, _ = campaign(select(args.assets), SKILL.read_bytes(), read_model(args.model_file))
            result = save(plan, requests, args.directory)
        else:
            result = replay(args)
    except (*REPORT_ERRORS, RuntimeError, AttributeError):
        print(json.dumps({"ok": False, "error": f"Muse reasoning {args.action} failed"}))
        return 1
    print(json.dumps({"ok": True, **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
