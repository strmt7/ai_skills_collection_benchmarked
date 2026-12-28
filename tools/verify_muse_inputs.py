"""Verify the public user messages in each Muse assignment without private model or host information."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import _bigcodebench as libraries
import muse_aime as math
import muse_evalplus as coding
import muse_ifeval as writing
import muse_reasoning as reasoning
from _confirmation import development_tasks
from _muse_pair import ARMS, encode, pinned, sha256
from _trial_report_cli import REPORT_ERRORS, ReportParser

# Each digest covers the ordered [condition, SHA-256(user text)] rows from the frozen requests.
EXPECTED = {
    "python-revised": "9c3b71dc9f9e024f8908695a04d554bfae6985234ef19e24477e36fcebeac7c9",
    "bigcodebench-order": "3313accbae79378525a68c2d2705c07196c8043f2311e5be5c923eef794a9e84",
    "bigcodebench": "3a14812ba026fc8e8737a4fbb47302b0796265f90029503ff466138c81947ead",
    "python-transfer": "b9e9addd67fa30e9c3457042be158fed79bd836d81622e39718cbb0d2d77eb37",
    "python": "48f35f88e1111d99640ea11c16b87b5d72e6bad59b801b2b0115b6eef9e1dc83",
    "reasoning": "8c4402bc5e3936a74ffbdd657b9e7e89f68b0f237d6dae4c1544d6ec807a45ef",
    "ifeval": "c79a17d1077965669ac58a3da78b84eea21975aa31042ee074575f3e0c760fbc",
    "ifeval-followup": "c9a89f477bc58c59a540007559926718e2e4067dd4785f3065b1b58f067fcdeb",
    "aime25": "7a645e487e8df0c0a7e7082578b90a233a467614243a70789bb857c732dc9218",
    "aime26": "8317d194557c053e550cf43dd62d3f05e82e40f6f6822a637fdcf4b1e9c7be3e",
}
PYTHON_SOURCE = "9eed3a7defd688f8933a85a76fde53b3845ce9a7"


def inputs(study: str, assets: Path) -> tuple[list[tuple[str, bool]], bytes]:
    """Reconstruct messages and check the same rows against the development inventory."""
    reserved = development_tasks()
    if study in ("bigcodebench", "bigcodebench-order"):
        library_prompts = libraries.prompts(assets / libraries.DATASET)
        if list(library_prompts) != reserved["bigcodebench"]:
            raise ValueError("Unexpected library tasks")
        return [
            (coding.PREFIX + value, (i % 4 in (1, 2)) != (study == "bigcodebench-order"))
            for i, value in enumerate(library_prompts.values())
        ], coding.installed_guide()
    if study in ("python", "python-transfer", "python-revised"):
        python_cohort = {
            "python": coding.Cohort.PILOT,
            "python-transfer": coding.Cohort.TRANSFER,
            "python-revised": coding.Cohort.REVISED,
        }[study]
        guide = (
            coding.historical_guide({"source": PYTHON_SOURCE, "skill": coding.SKILL})
            if python_cohort is coding.Cohort.PILOT
            else coding.installed_guide(python_cohort)
        )
        problems = coding.problems(assets, cohort=python_cohort)
        window = python_cohort.window
        expected = [
            task for pair in zip(reserved["humaneval"][window], reserved["mbpp"][window], strict=True) for task in pair
        ]
        if list(problems) != expected:
            raise ValueError("Unexpected coding tasks")
        rows = problems.values()
        return [(coding.PREFIX + row["prompt"], i % 4 in (1, 2)) for i, row in enumerate(rows)], guide
    if study == "reasoning":
        groups = reasoning.select(assets)
        if [row[0] for row in groups[0]] != reserved["gsm8k"] or [
            row[0] for group in zip(*groups[1:], strict=True) for row in group
        ] != reserved["bbh"]:
            raise ValueError("Unexpected reasoning tasks")
        return [
            (reasoning.PROMPTS[j] + "\n\n" + group[i][1], bool((i + j) % 2))
            for i in range(reasoning.SAMPLE)
            for j, group in enumerate(groups)
        ], reasoning.SKILL.read_bytes()
    if study in ("aime25", "aime26"):
        dataset, _, files = math.sources(study)
        records = math.frame(pinned(assets / dataset, files[dataset]))
        prefix = f"20{study[-2:]}/"
        if [prefix + str(row["id"]) for row in records] != [key for key in reserved["aime"] if key.startswith(prefix)]:
            raise ValueError("Unexpected mathematics tasks")
        config = pinned(assets / "aime25.yaml", files["aime25.yaml"])
        return math.assignments(study, math.prompts(config, records)), pinned(math.SKILL, math.GUIDE)
    cohort = {"ifeval": writing.PILOT, "ifeval-followup": writing.FOLLOWUP}[study]
    selected = writing.select(assets, cohort)
    if [str(row["key"]) for row in selected] != reserved["ifeval"][cohort.start : cohort.stop]:
        raise ValueError("Unexpected instruction-following tasks")
    return [(row["prompt"], bool(i % 2)) for i, row in enumerate(selected)], cohort.guide.read_bytes()


def fingerprint(tasks: list[tuple[str, bool]], guide: bytes) -> str:
    sequence = []
    for prompt, skill_first in tasks:
        for arm in ARMS[::-1] if skill_first else ARMS:
            prefix = guide + b"\n\n" if arm == "collection" else b""
            sequence.append([arm, sha256(prefix + prompt.encode())])
    return sha256(encode(sequence))


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--study", choices=tuple(EXPECTED), required=True)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--json", action="store_true", help="Return machine-readable verification status")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        tasks, guide = inputs(args.study, args.assets)
        actual = fingerprint(tasks, guide)
        if actual != EXPECTED[args.study]:
            raise ValueError("Unexpected user messages")
    except (*REPORT_ERRORS, RuntimeError, subprocess.SubprocessError):
        print(json.dumps({"ok": False}) if args.json else "Could not verify the public task inputs.")
        return 1
    if args.json:
        print(json.dumps({"ok": True, "study": args.study, "pairs": len(tasks), "messages_sha256": actual}))
    else:
        print(f"Verified {len(tasks)} pairs for {args.study}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
