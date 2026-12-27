"""Freeze a paired IFEval development subset and replay the original strict scorer offline."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from importlib import import_module
from importlib.metadata import version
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

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "benchmarks/agent-effectiveness/development/muse-ifeval-v1/deliver-to-spec/SKILL.md"
SOURCE = "b58316bfe718ba898b4a6f332624186b17140061"
FRAME = "67ffeee0fcb87c317c5b08a2de85557b4a7e96ada6178aa645b4954fe4b53d49"
MODULES = {
    "evaluation_lib.py": "35decc06000718487f44d7deafa6d3f48a8ec0886281edf40162c0265b7d248c",
    "instructions.py": "60e086f5342a03ce8e18b64bbcccf86308f523c08aa826707a562150a52f3edf",
    "instructions_registry.py": "ec92d72c264f6d906978613085db262356174300370a3fffe6fefd5969ce9cfc",
    "instructions_util.py": "a73797261eee5bf447e279d82a2b700b1bdd3cb1193412dbab1270a85832bc6b",
}
COUNT = 12
ELIGIBLE = 40


@dataclass(frozen=True)
class Cohort:
    """Keep guide assignment and task ranges inseparable for study replay."""

    start: int
    stop: int
    guide: Path


PILOT = Cohort(0, COUNT, GUIDE)
FOLLOWUP = Cohort(
    COUNT, ELIGIBLE, ROOT / "benchmarks/agent-effectiveness/development/muse-ifeval-v2/budgeted-writing/SKILL.md"
)
COHORTS = {"pilot": PILOT, "followup": FOLLOWUP}
PUNKT = {
    "abbrev_types.txt": "92a3e070f43d9b4c5534758ca40ad7343b04e7e29bfe0c2eb658a39445a4f779",
    "collocations.tab": "8e2da1225e4dd2cc9dba261ee231ccb134859e21b46006e7f472c5ee269af0cf",
    "ortho_context.tab": "4bbcca25ed3d3f06c02402abf8419b9f033b8adc06e7b482eca4e45f81a5dc4c",
    "sent_starters.txt": "f3f8535483e1dba487241b764945168123bca3209a9645e59acd1225dc76edac",
}
PACKAGES = {"absl-py": "2.5.1", "langdetect": "1.0.9", "nltk": "3.10.4", "immutabledict": "4.3.1"}


def select(assets: Path, cohort: Cohort = PILOT) -> list[dict[str, Any]]:
    """Freeze three-constraint prompts without probabilistic language identification."""
    raw = pinned(assets / "input_data.jsonl", FRAME)
    rows = [strict_json(line) for line in raw.splitlines()]
    eligible = [
        row
        for row in rows
        if len(row["instruction_id_list"]) == 3
        and not any(k.startswith(("change_case:english", "language:")) for k in row["instruction_id_list"])
    ]
    if len(rows) != 541 or len(eligible) != ELIGIBLE or len({r["key"] for r in eligible}) != ELIGIBLE:
        raise ValueError("Unexpected frame")
    ordered = sorted(eligible, key=lambda x: sha256(f"parallel-constraints-v1/{x['key']}".encode()))
    return ordered[cohort.start : cohort.stop]


def campaign(
    rows: list[dict[str, Any]], guide: bytes, model: str, cohort: Cohort = PILOT
) -> tuple[dict[str, Any], list[bytes]]:
    settings = options(model)
    count = cohort.stop - cohort.start
    if not guide.strip() or len({x["key"] for x in rows}) != count or len(rows) != count:
        raise ValueError("Invalid sample")
    requests = []
    schedule = []
    for i, row in enumerate(rows):
        if len(row["instruction_id_list"]) != 3 or not row["prompt"].strip():
            raise ValueError("Unexpected constraint count or empty prompt")
        for arm in ARMS if i % 2 == 0 else ARMS[::-1]:
            prefix = guide.decode() + "\n\n" if arm == "collection" else ""
            raw = encode({**settings, "messages": [{"role": "user", "content": prefix + row["prompt"]}]})
            requests.append(raw)
            schedule.append(
                {"position": len(requests), "key": row["key"], "condition": arm, "request_sha256": sha256(raw)}
            )
    return {
        "schema_version": 1,
        "scope": "public_development",
        "dataset": FRAME,
        "source": SOURCE,
        "modules": MODULES,
        "options": settings,
        "guide_sha256": sha256(guide),
        "skill": cohort.guide.parent.name,
        "available_tools": [],
        "primary": "strict_prompt",
        "secondary": "strict_instruction",
        "schedule": schedule,
    }, requests


def strict(scorer: Any, row: dict[str, Any], text: str) -> list[bool]:
    """The verifier always receives the original input, including for the treatment."""
    example = scorer.InputExample(**row)
    result = scorer.test_instruction_following_strict(example, {example.prompt: text})
    bits = result.follow_instruction_list
    if (
        len(bits) != len(example.instruction_id_list)
        or any(type(v) is not bool for v in bits)
        or result.follow_all_instructions is not all(bits)
    ):
        raise ValueError("Invalid native grade")
    return list(bits)


def qualify(scorer: Any) -> None:
    row = {
        "key": 0,
        "instruction_id_list": ["keywords:existence", "length_constraints:number_sentences"],
        "prompt": "Write at least two sentences including the word coast.",
        "kwargs": [{"keywords": ["coast"]}, {"num_sentences": 2, "relation": "at least"}],
    }
    for text, expected in [
        ("The coast is clear. We can sail.", [True, True]),
        ("The coast is clear.", [True, False]),
        ("The wind is calm. We can sail.", [False, True]),
        ("", [False, False]),
    ]:
        if strict(scorer, row, text) != expected:
            raise ValueError("Strict scorer control failed")


def summarize(grades: list[list[bool]], plan: dict[str, Any]) -> dict[str, Any]:
    """Pair whole prompts. Individual constraints on the same prompt are correlated."""
    prompts: dict[int, Pair] = {}
    counts: Counter[str] = Counter()
    for slot, bits in zip(plan["schedule"], grades, strict=True):
        arm = slot["condition"]
        if len(bits) != 3 or any(type(b) is not bool for b in bits):
            raise ValueError("Expected three instruction grades")
        prompts.setdefault(slot["key"], {})[arm] = {"strict": all(bits)}
        counts[arm] += sum(bits)
    n = 3 * len(prompts)
    return {
        "strict_prompt": compare(list(prompts.values()), "strict"),
        "strict_instruction": {
            "counts": dict(counts),
            "assigned_per_condition": n,
            "percent": {a: round(100 * counts[a] / n, 2) for a in ARMS},
            "delta_pp": round(100 * (counts["collection"] - counts["default"]) / n, 2),
        },
    }


def run(args: argparse.Namespace, scorer: Any) -> dict[str, Any]:
    qualify(scorer)
    cohort = COHORTS[args.cohort]
    rows = select(args.assets, cohort)
    guide = cohort.guide.read_bytes()
    for row in rows:
        if any(strict(scorer, row, "")):
            raise ValueError("Unexpected empty response score")
    if args.action == "freeze":
        plan, requests = campaign(rows, guide, read_model(args.model_file), cohort)
        return save(plan, requests, args.directory)
    raw = pinned(args.directory / "plan.json", args.plan_sha256)
    model = strict_json(raw)["options"]["model"]
    plan, requests = campaign(rows, guide, model, cohort)
    if encode(plan) != raw:
        raise ValueError("Plan mismatch")
    grades = []
    tracking = args.action == "progress"
    replies = bound_replies(args.directory, args.responses, plan, requests, allow_missing=tracking)
    if tracking:
        return progress(plan, replies)
    for i, raw in replies.items():
        text, _ = completion(raw)
        grades.append(strict(scorer, rows[(i - 1) // 2], text.decode()))
    return {"plan_sha256": args.plan_sha256, "scope": "public_development", "grades": grades, **summarize(grades, plan)}


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--directory", required=True, type=Path)
    parser.add_argument("--tokenizers", required=True, type=Path)
    parser.add_argument("--cohort", choices=tuple(COHORTS), default="pilot", help="Fixed task range and guide")
    modes = parser.add_subparsers(dest="action", required=True)
    modes.add_parser("freeze").add_argument("--model-file", type=Path, required=True)
    for mode in ("summarize", "progress"):
        replay = modes.add_parser(mode)
        replay.add_argument("--responses", required=True, type=Path)
        replay.add_argument("--plan-sha256", required=True)
    return parser


@contextmanager
def publisher(assets: Path, tokenizers: Path) -> Iterator[Any]:
    """Load verified IFEval code and tokenizer tables only inside a fresh process."""
    name = "instruction_following_eval"
    if any(k == name or k.startswith(name + ".") for k in sys.modules):
        raise ValueError("Publisher already loaded")
    if any(version(package_name) != expected for package_name, expected in PACKAGES.items()):
        raise ValueError("Unexpected scorer environment")
    with tempfile.TemporaryDirectory() as work:
        package = Path(work) / name
        package.mkdir()
        (package / "__init__.py").write_bytes(b"")
        for file, digest in MODULES.items():
            (package / file).write_bytes(pinned(assets / file, digest))
        relative = Path("tokenizers/punkt_tab/english")
        tokenizer = Path(work) / relative
        tokenizer.mkdir(parents=True)
        for file, digest in PUNKT.items():
            (tokenizer / file).write_bytes(pinned(tokenizers / relative / file, digest))
        nltk = import_module("nltk")
        original = nltk.data.path[:]
        nltk.data.path[:] = [work]
        sys.path.insert(0, work)
        try:
            scorer = import_module(name + ".evaluation_lib")
            if not scorer.__file__ or Path(scorer.__file__) != package / "evaluation_lib.py":
                raise ValueError("Unexpected scorer")
            yield scorer
        finally:
            sys.path.remove(work)
            nltk.data.path[:] = original
            for key in list(sys.modules):
                if key == name or key.startswith(name + "."):
                    del sys.modules[key]


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        with publisher(args.assets, args.tokenizers) as scorer:
            result = run(args, scorer)
    except (*REPORT_ERRORS, RuntimeError, AttributeError, AssertionError):
        print(json.dumps({"ok": False, "error": "IFEval control or replay failed"}))
        return 1
    print(json.dumps({"ok": True, **result}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
