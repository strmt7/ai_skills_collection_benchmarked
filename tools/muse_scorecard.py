"""Recompute the two-arm Muse development chart and tables from anonymous public measurements."""

from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path
from typing import Any

import muse_aime as aime
import muse_ifeval as writing
from _muse_pair import ARMS, MAX_TOKENS, Pair, compare, encode, sha256
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from muse_reasoning import NAMES, SAMPLE

REPORT = Path(__file__).resolve().parents[1] / "artifacts/research/2026-12-26/muse-pairs"
FAMILIES = ("HumanEval+", "MBPP+", *NAMES)
WRITING = (
    (
        "IFEval · pilot",
        "muse-ifeval",
        writing.PILOT,
        "15a6f1fc073e891c7dc995384ba26ff4b84b2358634f2e824a73a47926d41c5c",
    ),
    (
        "IFEval · follow-up",
        "muse-ifeval-followup",
        writing.FOLLOWUP,
        "99efbf19ed0f106c179166807cd47775218b2381bdf4ce59a82956d60c138f1e",
    ),
)
OVERVIEW = writing.ROOT / "docs/muse-comparison.svg"
AIME_PLAN = "1a59dcb831d191900d32b97ec6fb0cf8486897dd03c517934e1fed9ec3a2eae0"
HEADER = "family,pair,condition,pass,base,raw_plus,raw_base,truncated,prompt_tokens,generated_tokens,elapsed_ms"


def schedule() -> list[tuple[str, int, str]]:
    """Study order, independent of the order in which the reports were graded."""
    return [
        (family, i + 1, arm)
        for group, size in ((FAMILIES[:2], 12), (NAMES, SAMPLE))
        for i in range(size)
        for j, family in enumerate(group)
        for arm in (ARMS if (i + j) % 2 == 0 else ARMS[::-1])
    ]


def number(value: str, minimum: int, maximum: int) -> int:
    if not value.isascii() or not value.isdecimal() or not minimum <= int(value) <= maximum or str(int(value)) != value:
        raise ValueError("Invalid measurement")
    return int(value)


def measure(raw: bytes) -> dict[str, Any]:
    """Accept only a complete paired export. Pending work belongs in the private progress report."""
    rows = csv.reader(io.StringIO(raw.decode()), strict=True)
    if next(rows, []) != HEADER.split(","):
        raise ValueError("Unknown schema")
    groups: dict[str, dict[int, Pair]] = {f: {} for f in FAMILIES}
    usage = {
        f: {arm: dict(truncated=0, prompt_tokens=0, generated_tokens=0, elapsed_ms=0) for arm in ARMS} for f in FAMILIES
    }
    for values, (name, i, arm) in zip(rows, schedule(), strict=True):
        if len(values) != 11 or values[:3] != [name, str(i), arm]:
            raise ValueError("Unexpected assignment")
        scores = {"primary": bool(number(values[3], 0, 1))}
        if name in NAMES:
            if any(values[4:7]):
                raise ValueError("Unexpected split")
        else:
            for k, v in zip(("base", "raw_plus", "raw_base"), values[4:7], strict=True):
                scores[k] = bool(number(v, 0, 1))
            if (scores["primary"] and not scores["base"]) or (scores["raw_plus"] and not scores["raw_base"]):
                raise ValueError("Extended pass requires base pass")
        groups[name].setdefault(i, {})[arm] = scores
        counts = usage[name][arm]
        counts["truncated"] += number(values[7], 0, 1)
        counts["prompt_tokens"] += number(values[8], 1, 524288)
        counts["generated_tokens"] += number(values[9], 0, MAX_TOKENS)
        counts["elapsed_ms"] += number(values[10], 0, 900000)
    return {
        family: {
            "arms": usage[family],
            "metrics": {k: compare(list(rows_by_id.values()), k) for k in rows_by_id[1]["default"]},
        }
        for family, rows_by_id in groups.items()
    }


def reviewed_grades(path: Path, plan_hash: str) -> dict[str, Any]:
    """Aggregates alone cannot detect a reordering that preserves win and loss counts."""
    raw = path.read_bytes()
    review = strict_json(path.with_name("review.json").read_bytes())
    if review["plan_sha256"] != plan_hash or review["public_grades_sha256"] != sha256(raw):
        raise ValueError("Unreviewed assignment or grade order")
    data: dict[str, Any] = strict_json(raw)
    if data["plan_sha256"] != plan_hash or data["scope"] != "public_development":
        raise ValueError("Unexpected study")
    # The original pilot retained aggregate truncations only.
    if plan_hash != WRITING[0][3]:
        flags = data["truncated_in_assignment_order"]
        if len(flags) != len(data["grades_in_assignment_order"]) or any(type(f) is not bool for f in flags):
            raise ValueError("Invalid truncation flags")
        for arm in ARMS:
            count = sum(f for i, f in enumerate(flags) if (i % 4 in (0, 3)) == (arm == "default"))
            if count != data["usage"][arm]["truncated"]:
                raise ValueError("Inconsistent truncations")
    return data


def writing_report(path: Path, cohort: writing.Cohort, plan_hash: str) -> dict[str, Any]:
    """Recover the publisher's strict prompt and instruction counts in alternating order."""
    data = reviewed_grades(path, plan_hash)
    if data["native_source"] != writing.SOURCE or data["guide_sha256"] != sha256(cohort.guide.read_bytes()):
        raise ValueError("Unexpected writing study")
    assignments = [
        {"key": i, "condition": arm}
        for i in range(cohort.stop - cohort.start)
        for arm in (ARMS if i % 2 == 0 else ARMS[::-1])
    ]
    grades = data["grades_in_assignment_order"]
    result = writing.summarize(grades, {"schedule": assignments})
    if any(encode(data[key]) != encode(value) for key, value in result.items()):
        raise ValueError("Inconsistent writing results")
    return {
        "arms": data["usage"],
        "metrics": {"primary": result["strict_prompt"], "instruction": result["strict_instruction"]},
    }


def original_studies() -> dict[str, Any]:
    """Include the secondary metrics and resource counts in the reviewed CSV binding."""
    raw = (REPORT / "measurements.csv").read_bytes()
    review = strict_json((REPORT / "review.json").read_bytes())
    if review["public_measurements_sha256"] != sha256(raw):
        raise ValueError("Unreviewed comparison")
    return measure(raw)


def math_report(path: Path) -> dict[str, Any]:
    """Recover every match from file order, preserving a miss even if the answer was truncated."""
    data = reviewed_grades(path, AIME_PLAN)
    if (
        data["native_source"] != aime.HARNESS
        or data["dataset_revision"] != aime.DATASET
        or data["guide_sha256"] != aime.GUIDE
        or sha256(aime.SKILL.read_bytes()) != aime.GUIDE
    ):
        raise ValueError("Unexpected math study")
    grades = data["grades_in_assignment_order"]
    pairs: list[Pair] = [{} for _ in range(aime.SIZE)]
    for i, passed in zip(range(2 * aime.SIZE), grades, strict=True):
        if type(passed) is not bool:
            raise ValueError("Invalid match grade")
        arm = "default" if i % 4 in (0, 3) else "collection"
        pairs[i // 2][arm] = {"match": passed}
    result = compare(pairs, "match")
    if encode(result) != encode(data["exact_match"]):
        raise ValueError("Inconsistent match counts")
    return {"arms": data["usage"], "metrics": {"primary": result}}


def all_studies() -> dict[str, Any]:
    """Retain separate denominators and reconstruct the four possible outcomes for each task family."""
    data = original_studies()
    for name, folder, cohort, digest in WRITING:
        data[name] = writing_report(REPORT.parent / folder / "grades.json", cohort, digest)
    data["AIME 2025"] = math_report(REPORT.parent / "muse-aime" / "grades.json")
    for entry in data.values():
        score = entry["metrics"]["primary"]
        n = score["measured_pairs"]
        if score["unresolved"] or not n:
            raise ValueError("Incomplete comparison")
        both = score["default"] - score["losses"]
        entry["outcomes"] = {
            "both_pass": both,
            "skill_only": score["wins"],
            "baseline_only": score["losses"],
            "both_fail": score["ties"] - both,
        }
        for arm in ARMS:
            usage = entry["arms"][arm]
            for key, low, high in (
                ("truncated", 0, n),
                ("prompt_tokens", n, n * 524288),
                ("generated_tokens", 0, n * MAX_TOKENS),
                ("elapsed_ms", 0, n * 900000),
            ):
                if type(usage[key]) is not int or not low <= usage[key] <= high:
                    raise ValueError("Invalid resource totals")
    return data


def chart(report: dict[str, Any]) -> bytes:
    """Fixed 0–100 scale and labels for both conditions. No embedded scripts or external assets."""
    height = 108 + 65 * len(report)
    has_aime = "AIME 2025" in report
    subtitle = "Pass rate on matched tasks" if has_aime else "Share correct on matched tasks"
    footer = (
        "AIME uses exact match. Formatting may explain the increase. One reply per condition."
        if has_aime
        else "One answer per condition · Separate task sets · No overall index"
    )
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="840" height="{height}" viewBox="0 0 840 {height}" role="img">',
        "<title>Muse performance by task, with and without guidance</title>",
        f'<rect width="840" height="{height}" fill="#ffffff"/>',
        '<g font-family="system-ui, sans-serif" fill="#152d45" font-size="15">',
        '<text x="22" y="33" font-size="21" font-weight="bold">Muse · public development sample</text>',
        f'<text x="22" y="59">{subtitle}</text>',
        '<rect x="464" y="46" width="14" height="14" fill="#405886"/>',
        '<text x="486" y="59">Without skills</text>',
        '<rect x="636" y="46" width="14" height="14" fill="#007868"/>',
        '<text x="658" y="59">With skill</text>',
    ]
    for i, (name, entry) in enumerate(report.items()):
        row = entry["metrics"]["primary"]
        y = 82 + i * 65
        out.append(f'<text x="22" y="{y + 19}" font-weight="600">{name}</text>')
        detail = f"{row['measured_pairs']} pairs"
        if "outcomes" in entry:
            detail += f" · {row['delta_pp']:+.2f} pp"
        out.append(f'<text x="22" y="{y + 38}" fill="#536679">{detail}</text>')
        for arm, color in zip(ARMS, ("#405886", "#007868"), strict=True):
            count = row[arm]
            width = 485 * count / row["measured_pairs"]
            out.append(f'<rect x="210" y="{y}" width="485" height="17" rx="3" fill="#edf1f4"/>')
            out.append(f'<rect x="210" y="{y}" width="{width:.2f}" height="17" rx="3" fill="{color}"/>')
            out.append(f'<text x="709" y="{y + 14}">{row["percent"][arm]:.2f}%</text>')
            y += 22
    out.extend(
        [
            f'<text x="22" y="{height - 14}">{footer}</text>',
            "</g>",
            "</svg>",
        ]
    )
    return ("\n".join(out) + "\n").encode()


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify the committed chart without rewriting it")
    parser.add_argument("--json", action="store_true", help="Include every metric and token count")
    parser.add_argument("--all-studies", action="store_true", help="Build the combined chart with separate task scores")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    target = OVERVIEW if args.all_studies else REPORT / "comparison.svg"
    try:
        data = all_studies() if args.all_studies else original_studies()
        payload = chart(data)
        if args.check:
            if target.read_bytes() != payload:
                raise ValueError("Chart drift")
        else:
            target.write_bytes(payload)
    except (*REPORT_ERRORS, csv.Error):
        print(json.dumps({"ok": False, "error": "Invalid measurements or stale chart"}))
        return 1
    count = sum(item["metrics"]["primary"]["measured_pairs"] for item in data.values())
    print(json.dumps({"ok": True, "pairs": count, **({"families": data} if args.json else {})}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
