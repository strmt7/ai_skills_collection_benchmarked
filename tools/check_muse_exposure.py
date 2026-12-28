"""Reproduce development task exclusions from pinned publisher inputs. Offline only."""

from __future__ import annotations

import argparse
import json
from importlib import import_module
from pathlib import Path

import _bigcodebench as libraries
import muse_aime as math
import muse_ifeval as writing
import muse_reasoning as reasoning
from _confirmation import development_tasks, reserved_ids
from _evalplus_pilot import problems
from _muse_pair import encode, pinned, sha256
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from select_testeval_tasks import PILOT, followup_selection

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data/muse_development_content.json"
PARQUET = "92abca7cb527b41a9f66d03a26ce441ff7319e3a49f985998fd56be4bb9b08b2"
TESTEVAL_FRAME = "31ff416dc78929b0ad65426c89cec6ae7db4a38e3a02d36b19e5af025c587f46"
SKILLSBENCH = "f96d2d4f1332d6bb55d699e654f05a81334db8015b875af44f6f473565b8a390"


def historical_programs(path: Path) -> list[tuple[str, str]]:
    """Include the original grader control and both TestEval samples, regardless of subject."""
    allocation = followup_selection(pinned(PILOT / "frame.json", TESTEVAL_FRAME))
    records = allocation["previous_exposures"] + allocation["selected"]
    ids = {row["task_num"] for row in records}
    raw = pinned(path, allocation["publisher"]["dataset_sha256"])
    programs = []
    for line in raw.splitlines():
        task = strict_json(line)
        number = task["task_num"]
        if type(number) is not int:
            raise ValueError("Invalid TestEval task number")
        if number in ids:
            programs.append((str(number), task["python_solution"]))
    if len(programs) != len(records) or {key for key, _ in programs} != {str(n) for n in ids}:
        raise ValueError("TestEval inputs differ from the historical selection")
    return programs


def issue_statements(path: Path, ids: list[str]) -> list[tuple[str, str]]:
    """Project only the development IDs and original issue statements from the pinned split."""
    reader = import_module("pyarrow").BufferReader
    table = import_module("pyarrow.parquet").read_table(
        reader(pinned(path, PARQUET)),
        columns=["instance_id", "problem_statement"],
        filters=[("instance_id", "in", ids)],
        use_threads=False,
    )
    return [(row["instance_id"], row["problem_statement"]) for row in table.to_pylist()]


def collect(args: argparse.Namespace) -> dict[str, dict[str, str]]:
    """Use raw decoded task fields, without study wrappers, answers, extraction or model context."""
    reserved = development_tasks()
    groups: dict[str, dict[str, str]] = {}

    def add(origin: str, key: str, content: str) -> None:
        target = groups.setdefault(origin, {})
        if key in target or key not in reserved[origin] or not isinstance(content, str) or not content.strip():
            raise ValueError("Invalid task identity or content")
        target[key] = sha256(content.encode())

    for task, prompt in libraries.prompts(args.bigcodebench).items():
        add("bigcodebench", task, prompt)
    for followup in (False, True):
        for key, problem in problems(args.evalplus, followup=followup).items():
            add(key.split("/")[0].lower(), key, problem["prompt"])
    for group in reasoning.select(args.reasoning):
        for key, text, _ in group:
            add("gsm8k" if key.startswith("test.jsonl/") else "bbh", key, text)
    for cohort in (writing.PILOT, writing.FOLLOWUP):
        for row in writing.select(args.ifeval, cohort):
            add("ifeval", str(row["key"]), row["prompt"])
    for name in ("aime25", "aime26"):
        dataset, _, files = math.sources(name)
        for row in math.frame(pinned(getattr(args, name) / dataset, files[dataset])):
            add("aime", f"20{name[-2:]}/{row['id']}", row["problem"])
    for key, statement in issue_statements(args.parquet, reserved["swe-bench"]):
        add("swe-bench", key, statement)
    for key, program in historical_programs(args.testeval):
        add("testeval", key, program)
    add("skillsbench", "dialogue-parser", pinned(args.skillsbench, SKILLSBENCH).decode("utf-8"))
    if set(groups) != set(reserved) or any(set(keys) != set(groups[k]) for k, keys in reserved.items()):
        raise ValueError("Incomplete task inventory")
    return {origin: {key: groups[origin][key] for key in ids} for origin, ids in reserved.items()}


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    for name in (
        "evalplus",
        "reasoning",
        "ifeval",
        "aime25",
        "aime26",
        "parquet",
        "testeval",
        "skillsbench",
        "bigcodebench",
    ):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--json", action="store_true")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Verify all current publisher task hashes")
    mode.add_argument("--output", type=Path, help="New candidate inventory for review")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        groups = collect(args)
        identities = reserved_ids(groups)
        body = (json.dumps(groups, indent=2, ensure_ascii=False) + "\n").encode()
        if args.check:
            if REGISTRY.read_bytes() != body:
                raise ValueError("Task content drift")
        else:
            with args.output.open("xb") as stream:
                stream.write(body)
    except REPORT_ERRORS:
        print('{"ok":false}' if args.json else "Missing or inconsistent development inputs.")
        return 1
    counts = {name: len(items) for name, items in groups.items()}
    result = {
        "ok": True,
        "counts": counts,
        "tasks": sum(counts.values()),
        "reserved_ids": len(identities),
        "sha256": sha256(body),
    }
    print(
        encode(result).decode()
        if args.json
        else f"Checked {result['tasks']} development task fingerprints and {len(identities)} reserved IDs."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
