"""Reproduce the two-order Muse comparison from anonymous, chronological EvalPlus observations."""

from __future__ import annotations

import argparse
import csv
import io
import json
from collections import Counter
from copy import deepcopy
from pathlib import Path
from typing import Any

import muse_evalplus_order as order
from _muse_pair import ARMS, MAX_TOKENS, Pair, encode, pinned, sha256
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from muse_scorecard import FAMILIES, number, schedule

STUDY = order.REHEARSAL.parent.parent / "python-order-controller/review.json"
RESULTS = order.REHEARSAL.parent.parent / "python-order-results"
# Pin the pre-collection records independently of the result files.
ORIGINAL_CONTROLLER = "689be1270a7e72a43dcfbc87373a0162de5822e68530b58a17a321625a0c4a01"
REVISED_CONTROLLER = "24bca2c9d68ba26a8aaa1b6be1ab3ea3eb0059ab07af73eb842fe24077f79095"
REVISED_STUDY = STUDY.parent.parent / "revised-python-controller/review.json"
REVISED_RESULTS = RESULTS.parent / "revised-python-results"
SCREENED_STUDY = STUDY.parents[2] / "2026-12-29/screened-python/review.json"
SCREENED_RESULTS = SCREENED_STUDY.parent.parent / "screened-python-results"
SCREENED_CONTROLLER = "5a8f256de1d67b23ae9d48a4e10d7f2b2bd39a7d783567466c9c75717c3a71c6"
SCREENED_EVIDENCE = "09e0732a0fecf77655e93e0825581f61ab695ca1f38eec15bc7f0c4387c21107"
HEADER = "block,slot,source_position,extracted,extracted_base,raw,raw_base,truncated,prompt_tokens,generated_tokens,elapsed_ms"
DATASETS = dict(zip(FAMILIES[:2], ("HumanEval", "Mbpp"), strict=True))
Groups = dict[str, list[tuple[Pair, Pair]]]


def calculate(raw: bytes) -> tuple[Groups, dict[str, Any]]:
    """Assign the two repeated answers per condition to the same original task."""
    layout = strict_json(pinned(order.REHEARSAL, order.REHEARSAL_SHA256))["rehearsal"]["blocks"]
    slots = schedule()[:48]
    stream = csv.reader(io.StringIO(raw.decode("utf8")), strict=True)
    if next(stream, []) != HEADER.split(","):
        raise ValueError("Unexpected columns")
    expected = (
        (block, i, n) for block, positions in zip(order.BLOCKS, layout, strict=True) for i, n in enumerate(positions, 1)
    )
    usage = {
        family: {arm: Counter(prompt_tokens=0, generated_tokens=0, truncated=0) for arm in ARMS} for family in DATASETS
    }
    elapsed = {name: Counter({arm: 0 for arm in ARMS}) for name in DATASETS.values()}
    seen: dict[tuple[str, int], tuple[Pair, Pair]] = {}
    for row, (block, i, n) in zip(stream, expected, strict=True):
        if len(row) != 11 or row[:3] != [block, str(i), str(n)]:
            raise ValueError("Unexpected request assignment")
        family, task, arm = slots[n - 1]
        periods = seen.setdefault((family, task), ({}, {}))
        pair = periods[(i - 1) // 8]
        if arm in pair:
            raise ValueError("Duplicate observation")
        ex, base, raw_plus, raw_base, cut = [bool(number(val, 0, 1)) for val in row[3:8]]
        if (ex and not base) or (raw_plus and not raw_base):
            raise ValueError("Extended pass requires base pass")
        pair[arm] = dict(extracted=ex, extracted_base=base, raw=raw_plus, raw_base=raw_base)
        counts = usage[family][arm]
        counts["truncated"] += cut
        counts["prompt_tokens"] += number(row[8], 1, 524288)
        counts["generated_tokens"] += number(row[9], 0, MAX_TOKENS)
        elapsed[DATASETS[family]][arm] += number(row[10], 0, 900000)
    tasks = {family: [seen[family, n] for n in range(1, 13)] for family in DATASETS}
    result = {
        DATASETS[family]: dict(usage=usage[family], metrics={name: order.analyze(rows, name) for name in order.METRICS})
        for family, rows in tasks.items()
    }
    return tasks, {"datasets": result, "elapsed_ms": elapsed}


def task_sensitivity(tasks: list[tuple[Pair, Pair]], metric: str) -> dict[str, Any]:
    """Describe repeatability and the range of means after removing one whole task at a time."""
    if len(tasks) < 2:
        raise ValueError("Sensitivity requires at least two distinct tasks")
    labels = {-2: "lost_twice", -1: "lost_once", 0: "tied_twice", 1: "won_once", 2: "won_twice"}
    directions = dict.fromkeys((*labels.values(), "reversed"), 0)
    net = []
    for periods in tasks:
        first, second = (int(pair["collection"][metric]) - int(pair["default"][metric]) for pair in periods)
        delta = first + second
        net.append(delta)
        label = "reversed" if first * second == -1 else labels[delta]
        directions[label] += 1

    total = sum(net)
    attempts = 2 * len(tasks)
    rates = {arm: sum(pair[arm][metric] for task in tasks for pair in task) for arm in ARMS}
    return {
        "directions": directions,
        "rates_pct": {arm: round(100 * count / attempts, 2) for arm, count in rates.items()},
        "mean_delta_pp": round(100 * total / attempts, 2),
        "leave_one_task_out_pp": [
            round(100 * (total - omitted) / (attempts - 2), 2) for omitted in (max(net), min(net))
        ],
    }


def chart(rows: Groups, *, revised: bool = False) -> bytes:
    """Align the same task across orders. Shape and color both identify outcomes."""
    label = "Revised Python guide" if revised else "Installed Python guide"
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1060 470" role="img" aria-labelledby="title desc">',
        '<title id="title">Muse with and without the installed Python guide</title>',
        '<desc id="desc">Each column represents one development task, repeated in both request orders. A plus is a guide win, a minus a loss, a filled dot two passes and an empty dot two failures.</desc>',
        '<rect width="1060" height="470" fill="#ffffff"/>',
        '<g font-family="Segoe UI, Arial, sans-serif" fill="#152942" font-size="16">',
        '<text x="30" y="40" font-weight="700" font-size="25">Which tasks pass in both request orders?</text>',
        f'<text x="30" y="69" fill="#465a70">Muse  /  {label}  /  24 development tasks  /  Base and extended tests after extraction</text>',
    ]
    for j, (label, rows_for_family) in enumerate(rows.items()):
        y = 114 + j * 151
        out.append(f'<text x="30" y="{y}" font-weight="700" font-size="20">{label}</text>')
        for n in range(12):
            out.append(
                f'<text x="{264 + n * 34}" y="{y}" text-anchor="middle" fill="#516479" font-size="14">{n + 1}</text>'
            )
        for x, t in ((749, "Without guide"), (884, "With guide"), (994, "Change")):
            out.append(f'<text x="{x}" y="{y}" text-anchor="middle" font-weight="600">{t}</text>')
        for k, arm in enumerate(ARMS):
            center = y + 35 + k * 43
            title = ("Without guide first", "With guide first")[k]
            out.extend(
                [
                    f'<rect x="21" y="{center - 19}" width="1018" height="38" rx="6" fill="#f3f6fa"/>',
                    f'<text x="30" y="{center + 5}">{title}</text>',
                ]
            )
            counts = Counter({a: 0 for a in ARMS})
            for n, periods in enumerate(rows_for_family):
                (pair,) = [p for p in periods if next(iter(p)) == arm]
                a, b = (pair[key]["extracted"] for key in ARMS)
                counts["default"] += a
                counts["collection"] += b
                out.append(marker(264 + n * 34, center, a, b))
            for x, key in zip((749, 884), ARMS, strict=True):
                out.append(
                    f'<text x="{x}" y="{center + 5}" text-anchor="middle">{counts[key]}/12 ({100 * counts[key] / 12:.1f}%)</text>'
                )
            delta = counts["collection"] - counts["default"]
            gain = f"{delta * 100 / 12:+.1f}" if delta else "0.0"
            out.append(f'<text x="994" y="{center + 5}" text-anchor="middle" font-weight="600">{gain} pp</text>')
    for x, label, a, b in (
        (41, "Guide win", False, True),
        (214, "Guide loss", True, False),
        (385, "Both passed", True, True),
        (590, "Both failed", False, False),
    ):
        out.extend([marker(x, 400, a, b), f'<text x="{x + 20}" y="405">{label}</text>'])
    out.extend(
        [
            '<text x="30" y="447" fill="#465a70">Each column within a dataset is one task. The two rows reuse those tasks. Changes are in percentage points.</text>',
            "</g>",
            "</svg>",
        ]
    )
    return ("\n".join(out) + "\n").encode()


def marker(x: int, y: int, baseline: bool, guided: bool) -> str:
    if baseline == guided:
        fill = "#445978" if baseline else "white"
        return f'<circle cx="{x}" cy="{y}" r="7" fill="{fill}" stroke="#445978" stroke-width="2"/>'
    color = "#006c5f" if guided else "#b54220"
    path = "M-5 0h10 M0 -5v10" if guided else "M-5 0h10"
    return (
        f'<g transform="translate({x} {y})"><rect x="-11" y="-11" width="22" height="22" rx="5" fill="{color}"/>'
        f'<path d="{path}" stroke="white" stroke-width="3" stroke-linecap="round"/></g>'
    )


def verify_study(path: Path, review: dict[str, Any], *, revised: bool) -> None:
    """Bind the schedule, protocol and deployment inputs to one published study."""
    expected = REVISED_CONTROLLER if revised else ORIGINAL_CONTROLLER
    if review["controller_sha256"] != expected:
        raise ValueError("Unexpected study controller")
    controller = strict_json(pinned(path, expected))
    original = strict_json(pinned(STUDY, ORIGINAL_CONTROLLER)) if revised else controller
    if original["rehearsal_sha256"] != order.REHEARSAL_SHA256 or original["protocol_sha256"] != order.PROTOCOL_SHA256:
        raise ValueError("Unexpected shared layout or protocol")
    pinned(order.PROTOCOL, order.PROTOCOL_SHA256)
    if revised:
        pinned(order.REVISED_PROTOCOL, order.REVISED_PROTOCOL_SHA256)
    plans = controller["block_plans" if revised else "block_plan_sha256"]
    if (
        tuple(plans) != order.BLOCKS
        or sha256(encode(plans)) != controller["study_sha256"]
        or review["study_sha256"] != controller["study_sha256"]
    ):
        raise ValueError("Unexpected block plans")


def native_isolation(record: dict[str, Any]) -> dict[str, Any]:
    """Recover the numeric histogram keys used when hashing the pre-grade audit.

    JSON object keys decode as strings. Sorting them as text can put 1000
    before 200 and change the digest of a valid native run.
    """
    result = deepcopy(record)
    blocks = result["blocks"]
    if not isinstance(blocks, dict) or set(blocks) != set(order.BLOCKS):
        raise ValueError("Unexpected isolation blocks")
    for block in blocks.values():
        counts = block["cached_tokens_histogram"]
        if set(counts) != set(ARMS):
            raise ValueError("Unexpected cache conditions")
        for arm in ARMS:
            buckets = counts[arm]
            if (
                not isinstance(buckets, dict)
                or any(type(n) is not int or n <= 0 for n in buckets.values())
                or sum(buckets.values()) != 8
            ):
                raise ValueError("Incomplete cache histogram")
            counts[arm] = {number(key, 0, 524288): n for key, n in buckets.items()}
    return result


def _study(args: argparse.Namespace) -> tuple[Path, dict[str, Any], str]:
    """Resolve each sample to its own preparation record before reading measurements."""
    if args.screened:
        controller = strict_json(pinned(SCREENED_STUDY, SCREENED_CONTROLLER))
        evidence = strict_json(pinned(SCREENED_RESULTS / "evidence.json", SCREENED_EVIDENCE))
        plans = evidence["block_plans"]
        if (
            evidence["controller_sha256"] != SCREENED_CONTROLLER
            or tuple(plans) != order.BLOCKS
            or sha256(encode(plans)) != controller["study_sha256"]
            or evidence["study_sha256"] != controller["study_sha256"]
            or sha256(encode(native_isolation(evidence["isolation"]))) != evidence["records_sha256"]
        ):
            raise ValueError("Inconsistent screened study")
        pinned(order.PROTOCOL, order.PROTOCOL_SHA256)
        return SCREENED_RESULTS, evidence, "python_screened_development"

    folder = REVISED_RESULTS if args.revised else RESULTS
    review = strict_json((folder / "review.json").read_bytes())
    verify_study(REVISED_STUDY if args.revised else STUDY, review, revised=args.revised)
    return folder, review, "python_revised_development" if args.revised else "python_order_development"


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    study = parser.add_mutually_exclusive_group()
    study.add_argument("--revised", action="store_true", help="Select the revised guide on its separate tasks")
    study.add_argument("--screened", action="store_true", help="Select the later screened transfer sample")
    parser.add_argument("--check", action="store_true", help="Verify the committed chart without rewriting it")
    parser.add_argument("--json", action="store_true", help="Print all four matched comparisons and usage")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        folder, review, experiment = _study(args)
        scope = dict(model_invocations=102, development_tasks=24, confirmation_tasks=0)
        if encode({k: review[k] for k in scope}) != encode(scope):
            raise ValueError("Unexpected study size")
        audit = dict(
            study_sha256=review["study_sha256"],
            scope=experiment,
            confirmation_tasks=0,
            isolation=native_isolation(review["isolation"]),
        )
        index = dict(audit_sha256=sha256(encode(audit)), blocks=review["receipt_indexes"])
        if (
            audit["isolation"]["server_reset_verified"] is not False
            or set(review["receipt_indexes"]) != set(order.BLOCKS)
            or sha256(encode(index)) != review["grades_sha256"]
        ):
            raise ValueError("Inconsistent grade index")
        raw = pinned(folder / "measurements.csv", review["artifacts"]["measurements.csv"])
        groups, result = calculate(raw)
        if review["summary_sha256"] != sha256(encode(result)) or review["datasets_sha256"] != sha256(
            encode(result["datasets"])
        ):
            raise ValueError("Unbound comparison")
        image = chart(groups, revised=args.revised or args.screened)
        if sha256(image) != review["artifacts"]["comparison.svg"]:
            raise ValueError("Chart does not match the reviewed bytes")
        # Keep post-study diagnostics separate from the frozen summary and its digest.
        if args.json:
            result["task_sensitivity"] = {
                DATASETS[family]: {metric: task_sensitivity(rows, metric) for metric in order.METRICS}
                for family, rows in groups.items()
            }
        target = folder / "comparison.svg"
        if args.check:
            if target.read_bytes() != image:
                raise ValueError("Stale chart")
        else:
            target.write_bytes(image)
    except (*REPORT_ERRORS, csv.Error):
        print('{"ok":false}')
        return 1
    print(
        json.dumps(
            {"ok": True, **scope, **({"study_sha256": review["study_sha256"], **result} if args.json else {})}, indent=2
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
