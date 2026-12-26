"""Recompute the two-arm Muse development chart and tables from anonymous public measurements."""

from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path
from typing import Any

from _muse_pair import ARMS, MAX_TOKENS, Pair, compare
from _trial_report_cli import REPORT_ERRORS, ReportParser
from muse_reasoning import NAMES, SAMPLE

REPORT = Path(__file__).resolve().parents[1] / "artifacts/research/2026-12-26/muse-pairs"
FAMILIES = ("HumanEval+", "MBPP+", *NAMES)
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


def chart(report: dict[str, Any]) -> bytes:
    """Fixed 0–100 scale and labels for both conditions. No embedded scripts or external assets."""
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="498" viewBox="0 0 840 498" role="img">',
        "<title>Muse performance by task, with and without guidance</title>",
        '<rect width="840" height="498" fill="#ffffff"/>',
        '<g font-family="system-ui, sans-serif" fill="#152d45" font-size="15">',
        '<text x="22" y="33" font-size="21" font-weight="bold">Muse · public development sample</text>',
        '<text x="22" y="59">Share correct on matched tasks</text>',
        '<rect x="464" y="46" width="14" height="14" fill="#405886"/>',
        '<text x="486" y="59">Without skills</text>',
        '<rect x="636" y="46" width="14" height="14" fill="#007868"/>',
        '<text x="658" y="59">With skill</text>',
    ]
    for i, name in enumerate(FAMILIES):
        row = report[name]["metrics"]["primary"]
        y = 82 + i * 65
        out.append(f'<text x="22" y="{y + 19}" font-weight="600">{name}</text>')
        out.append(f'<text x="22" y="{y + 38}" fill="#536679">{row["measured_pairs"]} pairs</text>')
        for arm, color in zip(ARMS, ("#405886", "#007868"), strict=True):
            count = row[arm]
            width = 485 * count / row["measured_pairs"]
            out.append(f'<rect x="210" y="{y}" width="485" height="17" rx="3" fill="#edf1f4"/>')
            out.append(f'<rect x="210" y="{y}" width="{width:.2f}" height="17" rx="3" fill="{color}"/>')
            out.append(f'<text x="709" y="{y + 14}">{row["percent"][arm]:.2f}%</text>')
            y += 22
    out.extend(
        [
            '<text x="22" y="484">One answer per condition · Separate task sets · No overall index</text>',
            "</g>",
            "</svg>",
        ]
    )
    return ("\n".join(out) + "\n").encode()


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify the committed chart without rewriting it")
    parser.add_argument("--json", action="store_true", help="Include every metric and token count")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    target = REPORT / "comparison.svg"
    try:
        data = measure((REPORT / "measurements.csv").read_bytes())
        payload = chart(data)
        if args.check:
            if target.read_bytes() != payload:
                raise ValueError("Chart drift")
        else:
            target.write_bytes(payload)
    except (*REPORT_ERRORS, csv.Error):
        print(json.dumps({"ok": False, "error": "Invalid measurements or stale chart"}))
        return 1
    print(
        json.dumps({"ok": True, "pairs": len(schedule()) // 2, **({"families": data} if args.json else {})}, indent=2)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
