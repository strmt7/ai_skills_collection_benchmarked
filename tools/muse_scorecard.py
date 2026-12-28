"""Recompute the two-arm Muse development chart and tables from anonymous public measurements."""

from __future__ import annotations

import argparse
import csv
import io
import json
from collections import Counter
from itertools import pairwise
from pathlib import Path
from typing import Any

import muse_aime as aime
import muse_evalplus as coding
import muse_ifeval as writing
from _muse_pair import ARMS, MAX_TOKENS, Pair, compare, encode, paired_status, sha256
from _paired_randomization import balanced_test
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from audit_muse_isolation import EXPECTED, PLANS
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
ORDER_REPORT = OVERVIEW.with_name("muse-order.md")
AIME26_REPORT = REPORT.parent.parent / "2026-12-27/muse-aime26"
AIME_PLAN = "1a59dcb831d191900d32b97ec6fb0cf8486897dd03c517934e1fed9ec3a2eae0"
AIME26_PLAN = "41ab3218230fc72d136c597a17625cb09eb5de4bf1ea1c8aeebffb679c934457"
TRANSFER = AIME26_REPORT.parent / "muse-python-transfer"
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


def _python_diagnostics(pairs: list[Pair]) -> dict[str, Any]:
    """Distinguish failures on the original tests from failures revealed by the extended tests."""
    stages = ("base_failed", "base_only", "pass")
    raw = []
    extracted = []
    changes = {arm: dict(improved=0, worsened=0) for arm in ARMS}
    for pair in pairs:
        before = {}
        after = {}
        for arm in ARMS:
            scores = pair[arm]
            original = int(scores["raw_base"]) + int(scores["raw_plus"])
            processed = int(scores["base"]) + int(scores["primary"])
            before[arm] = stages[original], scores["truncated"]
            after[arm] = stages[processed], scores["truncated"]
            changes[arm]["improved"] += int(processed > original)
            changes[arm]["worsened"] += int(processed < original)
        raw.append(before)
        extracted.append(after)
    return dict(raw=paired_status(raw), extracted=paired_status(extracted), extraction_changes=changes)


def by_order(rows: list[tuple[str, bool]]) -> dict[str, dict[str, Any]]:
    """Compare within scheduled order without treating the two subsets as repeated tasks.

    Parameters
    ----------
    rows : list
        Condition and primary outcome in assignment order, with adjacent partners.

    Returns
    -------
    dict
        Paired scores for each first condition. Wins always favor the guide.

    Raises
    ------
    ValueError
        If pairs are incomplete, outcomes are nonbinary or the schedule is unbalanced.
    """
    groups: dict[str, list[Pair]] = {arm: [] for arm in ARMS}
    for left, right in zip(rows[::2], rows[1::2], strict=True):
        if (left[0], right[0]) not in (ARMS, ARMS[::-1]) or type(left[1]) is not bool or type(right[1]) is not bool:
            raise ValueError("Expected one binary grade per condition")
        groups[left[0]].append({arm: {"passed": value} for arm, value in (left, right)})
    if not rows or len(groups["default"]) != len(groups["collection"]):
        raise ValueError("Expected a complete balanced schedule")
    return {arm: compare(pairs, "passed") for arm, pairs in groups.items()}


def measure(raw: bytes, *, python_only: bool = False) -> dict[str, Any]:
    """Accept only a complete paired export. Pending work belongs in the private progress report."""
    rows = csv.reader(io.StringIO(raw.decode()), strict=True)
    if next(rows, []) != HEADER.split(","):
        raise ValueError("Unknown schema")
    families = FAMILIES[:2] if python_only else FAMILIES
    groups: dict[str, dict[int, Pair]] = {f: {} for f in families}
    usage = {
        f: {arm: dict(truncated=0, prompt_tokens=0, generated_tokens=0, elapsed_ms=0) for arm in ARMS} for f in families
    }
    ordered: dict[str, list[tuple[str, bool]]] = {name: [] for name in families}
    assigned = (slot for slot in schedule() if slot[0] in groups)
    for values, (name, i, arm) in zip(rows, assigned, strict=True):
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
        scores["truncated"] = bool(number(values[7], 0, 1))
        ordered[name].append((arm, scores["primary"]))
        groups[name].setdefault(i, {})[arm] = scores
        counts = usage[name][arm]
        counts["truncated"] += int(scores["truncated"])
        counts["prompt_tokens"] += number(values[8], 1, 524288)
        counts["generated_tokens"] += number(values[9], 0, MAX_TOKENS)
        counts["elapsed_ms"] += number(values[10], 0, 900000)
    result: dict[str, Any] = {}
    for family, by_id in groups.items():
        pairs = list(by_id.values())
        metrics = ("primary",) if family in NAMES else ("primary", "base", "raw_plus", "raw_base")
        result[family] = {"arms": usage[family], "metrics": {k: compare(pairs, k) for k in metrics}}
        result[family]["by_first_condition"] = by_order(ordered[family])
        if family not in NAMES:
            result[family]["diagnostics"] = _python_diagnostics(pairs)
    return result


def flags(values: Any, size: int) -> list[bool]:
    if not isinstance(values, list) or len(values) != size or any(type(v) is not bool for v in values):
        raise ValueError("Expected one Boolean per assignment")
    return values


def reviewed_grades(path: Path, plan_hash: str, order: list[str]) -> dict[str, Any]:
    """Aggregates alone cannot detect a reordering that preserves win and loss counts."""
    raw = path.read_bytes()
    review = strict_json(path.with_name("review.json").read_bytes())
    if (
        not isinstance(review, dict)
        or review.get("plan_sha256") != plan_hash
        or review.get("public_grades_sha256") != sha256(raw)
    ):
        raise ValueError("Unreviewed assignment or grade order")
    data: dict[str, Any] = strict_json(raw)
    if not isinstance(data, dict) or data.get("plan_sha256") != plan_hash or data.get("scope") != "public_development":
        raise ValueError("Unexpected study")
    if plan_hash == AIME26_PLAN:
        digest = data.get("records_sha256")
        if (
            not isinstance(digest, str)
            or len(digest) != 64
            or any(c not in "0123456789abcdef" for c in digest)
            or digest != review.get("records_sha256")
        ):
            raise ValueError("Unbound run records")
    grades = data.get("grades_in_assignment_order")
    usage = data.get("usage")
    if not isinstance(grades, list) or len(grades) != len(order):
        raise ValueError("Incomplete assignments")
    if not isinstance(usage, dict) or set(usage) != set(ARMS):
        raise ValueError("Unexpected usage conditions")
    # The original pilot retained aggregate truncations only.
    truncated = None if plan_hash == WRITING[0][3] else flags(data.get("truncated_in_assignment_order"), len(order))
    for arm in ARMS:
        n = order.count(arm)
        counts = usage[arm]
        limits = {
            "truncated": (0, n),
            "prompt_tokens": (n, n * 524288),
            "generated_tokens": (0, n * MAX_TOKENS),
            "elapsed_ms": (0, n * 900000),
        }
        if not isinstance(counts, dict) or counts.keys() != limits.keys():
            raise ValueError("Unexpected resource totals")
        for key, (low, high) in limits.items():
            if type(counts[key]) is not int or not low <= counts[key] <= high:
                raise ValueError("Invalid resource totals")
        if truncated is not None:
            count = sum(flag for a, flag in zip(order, truncated, strict=True) if a == arm)
            if count != counts["truncated"]:
                raise ValueError("Inconsistent truncations")
    return data


def writing_report(path: Path, cohort: writing.Cohort, plan_hash: str) -> dict[str, Any]:
    """Recover the publisher's strict prompt and instruction counts in alternating order."""
    order = [arm for i in range(cohort.stop - cohort.start) for arm in (ARMS if i % 2 == 0 else ARMS[::-1])]
    data = reviewed_grades(path, plan_hash, order)
    if data["native_source"] != writing.SOURCE or data["guide_sha256"] != sha256(cohort.guide.read_bytes()):
        raise ValueError("Unexpected writing study")
    assignments = [{"key": i // 2, "condition": arm} for i, arm in enumerate(order)]
    grades = data["grades_in_assignment_order"]
    result = writing.summarize(grades, {"schedule": assignments})
    if any(encode(data[key]) != encode(value) for key, value in result.items()):
        raise ValueError("Inconsistent writing results")
    return {
        "arms": data["usage"],
        "metrics": {"primary": result["strict_prompt"], "instruction": result["strict_instruction"]},
        "by_first_condition": by_order([(arm, all(bits)) for arm, bits in zip(order, grades, strict=True)]),
    }


def original_studies() -> dict[str, Any]:
    """Include the secondary metrics and resource counts in the reviewed CSV binding."""
    raw = (REPORT / "measurements.csv").read_bytes()
    review = strict_json((REPORT / "review.json").read_bytes())
    if review["public_measurements_sha256"] != sha256(raw):
        raise ValueError("Unreviewed comparison")
    return measure(raw)


def math_report(path: Path, *, study: str = "aime25") -> dict[str, Any]:
    """Recover every match from file order, preserving a miss even if the answer was truncated."""
    _, revision, _ = aime.sources(study)
    randomized = study == "aime26"
    guided_first = [i in aime.GUIDED_FIRST if randomized else bool(i % 2) for i in range(aime.SIZE)]
    order = [arm for lead in guided_first for arm in (ARMS[::-1] if lead else ARMS)]
    data = reviewed_grades(path, AIME26_PLAN if randomized else AIME_PLAN, order)
    if (
        data.get("native_source") != aime.HARNESS
        or data.get("dataset_revision") != revision
        or data.get("guide_sha256") != aime.GUIDE
        or sha256(aime.SKILL.read_bytes()) != aime.GUIDE
    ):
        raise ValueError("Unexpected math study")
    grades = flags(data["grades_in_assignment_order"], len(order))
    columns = {"primary": grades}
    delivery = data.get("delivery")
    if randomized:
        if encode(data.get("guided_first_rows")) != encode(list(aime.GUIDED_FIRST)) or not isinstance(delivery, dict):
            raise ValueError("Unexpected math assignment or delivery")
        columns["format"] = flags(delivery.get("format_compliant"), len(order))
        columns["literal"] = flags(delivery.get("literal_correct"), len(order))
    elif any(key in data for key in ("guided_first_rows", "randomization", "delivery")):
        raise ValueError("Unexpected randomized fields")
    pairs: list[Pair] = [{} for _ in range(aime.SIZE)]
    for i, arm in enumerate(order):
        scores = {key: values[i] for key, values in columns.items()}
        # Literal comparison strips more outer whitespace than the native scorer.
        if randomized and (
            (scores["literal"] and not scores["format"])
            or (scores["format"] and scores["primary"] and not scores["literal"])
        ):
            raise ValueError("Inconsistent delivery grades")
        pairs[i // 2][arm] = scores
    metrics = {key: compare(pairs, key) for key in columns}
    if encode(metrics["primary"]) != encode(data.get("exact_match")):
        raise ValueError("Inconsistent match counts")
    result: dict[str, Any] = {
        "arms": data["usage"],
        "metrics": metrics,
        "by_first_condition": by_order(list(zip(order, grades, strict=True))),
    }
    if randomized:
        test = balanced_test(list(zip(grades[::2], grades[1::2], strict=True)), guided_first)
        expected = {
            "format_compliant": columns["format"],
            "literal_correct": columns["literal"],
            "format": metrics["format"],
            "literal": metrics["literal"],
        }
        if encode(test) != encode(data.get("randomization")) or encode(expected) != encode(delivery):
            raise ValueError("Inconsistent randomization or delivery results")
        result["randomization"] = test
    return result


def all_studies() -> dict[str, Any]:
    """Retain separate denominators and reconstruct the four possible outcomes for each task family."""
    data = original_studies()
    for name, folder, cohort, digest in WRITING:
        data[name] = writing_report(REPORT.parent / folder / "grades.json", cohort, digest)
    data["AIME 2025"] = math_report(REPORT.parent / "muse-aime" / "grades.json")
    data["AIME 2026"] = math_report(AIME26_REPORT / "grades.json", study="aime26")
    return with_outcomes(data)


def with_outcomes(data: dict[str, Any]) -> dict[str, Any]:
    """Recover mutually exclusive paired counts, preserving the original denominators."""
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
    return data


def transfer_study() -> dict[str, Any]:
    """Reconcile each anonymous Python pair with both native result columns and the audited study."""
    review = strict_json((TRANSFER / "review.json").read_bytes())
    raw = (TRANSFER / "measurements.csv").read_bytes()
    check = (TRANSFER / "isolation.json").read_bytes()
    audit = strict_json(check)
    controls = strict_json((TRANSFER / "controls.json").read_bytes())
    if (
        review["public_measurements_sha256"] != sha256(raw)
        or review["isolation_sha256"] != sha256(check)
        or audit["study"] != "python-transfer"
        or audit["requests"] != 48
        or audit["plan_sha256"] != PLANS["python-transfer"]
        or controls["plan_sha256"] != audit["plan_sha256"]
        or audit["messages_sha256"] != EXPECTED["python-transfer"]
        or controls["messages_sha256"] != audit["messages_sha256"]
        or audit["server_reset_verified"] is not False
        or audit["records_sha256"] != review["records_sha256"]
    ):
        raise ValueError("Unbound transfer records")
    data = measure(raw, python_only=True)
    datasets = {}
    for family, key in zip(FAMILIES[:2], ("HumanEval", "Mbpp"), strict=True):
        metrics = data[family]["metrics"]
        datasets[key] = {
            "arms": {
                arm: {
                    "assigned": coding.COHORT_SIZE,
                    "measured": coding.COHORT_SIZE,
                    **{k: v for k, v in values.items() if k != "elapsed_ms"},
                }
                for arm, values in data[family]["arms"].items()
            },
            "metrics": {
                "extracted": metrics["primary"],
                "extracted_base": metrics["base"],
                "raw": metrics["raw_plus"],
                "raw_base": metrics["raw_base"],
            },
        }
    result: dict[str, Any] = {
        "scope": coding.TRANSFER_SCOPE,
        "model": "Muse",
        "plan_sha256": audit["plan_sha256"],
        "complete": True,
        "datasets": datasets,
    }
    result["advance_to_larger_development_study"] = coding.advances(result)
    if encode(result) != encode(strict_json((TRANSFER / "summary.json").read_bytes())):
        raise ValueError("Transfer scores differ from measured pairs")
    return with_outcomes(data)


# Counts, left to right. Preserve the historical chart for the original six families.
OUTCOME_COLUMNS = (
    ("both_pass", "Both", "pass", "#edf1f4"),
    ("skill_only", "Skill", "only", "#d7f3eb"),
    ("baseline_only", "Baseline", "only", "#ffe4cc"),
    ("both_fail", "Both", "fail", "#edf1f4"),
)


LIBRARY = REPORT.parent.parent / "2026-12-28/muse-library-results"
LIBRARY_GROUPS = ("NumPy or pandas", "Other libraries")


def library_study() -> dict[str, Any]:
    """Reconstruct paired library results from the anonymous schedule. Never grade generated code here."""
    import muse_bigcodebench as library

    review = strict_json((LIBRARY / "review.json").read_bytes())
    raw = (LIBRARY / "measurements.json").read_bytes()
    if sha256(raw) != review["artifacts"]["measurements.json"]:
        raise ValueError("Unbound library measurements")
    record = strict_json(raw)
    audit = record["isolation"]
    if (
        record["controls_sha256"] != library.CONTROLS_SHA256
        or record["receipts_sha256"] != review["receipts_sha256"]
        or audit["records_sha256"] != review["records_sha256"]
        or audit["study"] != library.STUDY
        or audit["plan_sha256"] != PLANS[library.STUDY]
        or audit["messages_sha256"] != EXPECTED[library.STUDY]
        or audit["server_reset_verified"] is not False
        or type(audit["requests"]) is not int
        or audit["requests"] != 4 * library.bench.PER_GROUP
    ):
        raise ValueError("Unbound library study")
    rows = record["measurements"]
    if not isinstance(rows, list) or len(rows) != audit["requests"]:
        raise ValueError("Incomplete library comparison")
    limits = {"prompt_tokens": 524288, "generated_tokens": MAX_TOKENS, "elapsed_ms": 900000}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"condition", "status", "finish_reason", *limits}:
            raise ValueError("Unexpected library fields")
        for field, end in limits.items():
            value = row[field]
            if type(value) is not int or not 1 <= value <= end:
                raise ValueError("Invalid resource measurement")
    summary = library.summarize(rows)
    deltas: Counter[str] = Counter()
    orders: list[list[tuple[str, bool]]] = [[] for _ in LIBRARY_GROUPS]
    for i, (left, right) in enumerate(zip(rows[::2], rows[1::2], strict=True)):
        orders[i % len(orders)].extend((row["condition"], row["status"] == "pass") for row in (left, right))
        lengths = {row["condition"]: row["prompt_tokens"] for row in (left, right)}
        deltas[str(lengths["collection"] - lengths["default"])] += 1
    if encode(deltas) != encode(audit["paired_prompt_token_deltas"]):
        raise ValueError("Unexpected paired prompt lengths")
    for arm in ARMS:
        counts = audit["cached_tokens_histogram"][arm]
        switches = audit["after_other_condition"][arm]
        transitions = sum(right["condition"] == arm != left["condition"] for left, right in pairwise(rows))
        if (
            not isinstance(counts, dict)
            or not isinstance(switches, dict)
            or any(type(n) is not int or n <= 0 for n in (*counts.values(), *switches.values()))
            or sum(counts.values()) != len(rows) // 2
            or sum(switches.values()) != transitions
            or any(n > counts.get(key, 0) for key, n in switches.items())
        ):
            raise ValueError("Unreconciled cache counts")
    if encode(summary) != encode(record["summary"]):
        raise ValueError("Library results disagree with matched rows")
    data = {}
    for index, (key, name) in enumerate(zip(library.bench.GROUPS, LIBRARY_GROUPS, strict=True)):
        group = summary["groups"][key]
        for arm in ARMS:
            group["usage"][arm]["elapsed_ms"] = sum(
                row["elapsed_ms"] for n, row in enumerate(rows) if n // 2 % 2 == index and row["condition"] == arm
            )
        data[name] = dict(
            arms=group["usage"],
            metrics={"primary": group["primary"]},
            diagnostics=group["paired_status"],
            by_first_condition=by_order(orders[index]),
        )
    return with_outcomes(data)


def order_report() -> dict[str, Any]:
    """Keep distinct cohorts separate and reconcile all order counts with their primary scores."""
    report = all_studies()
    report.update({f"{name} · transfer": row for name, row in transfer_study().items()})
    report.update(library_study())
    for item in report.values():
        score = item["metrics"]["primary"]
        split = item["by_first_condition"]
        for key in ("measured_pairs", "wins", "losses", "ties", "unresolved", *ARMS):
            if sum(split[arm][key] for arm in ARMS) != score[key]:
                raise ValueError("Order totals disagree with the original comparison")
    return report


def order_table(report: dict[str, Any]) -> bytes:
    """Render the paired denominators and both directions of change, even for ties."""
    lines = [
        "# Muse results by request order",
        "",
        "These [development comparisons](muse-benchmarks.md) group each pair by the",
        "condition scheduled first. Read across a row to compare both answers on",
        "the same tasks. The two tables use **different tasks** within each study.",
        "A difference between tables cannot isolate an effect of request order.",
        "",
        "A win means only the guided answer passed. A loss means only the",
        "unguided answer passed. The change is in percentage points. A zero",
        "change can include both wins and losses.",
    ]
    for first, title in zip(ARMS, ("Without skills first", "With skill first"), strict=True):
        lines.extend(
            [
                "",
                f"## {title}",
                "",
                "| Study | Without skills | With skill | Change | Wins | Losses | Ties |",
                "|---|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for name, entry in report.items():
            score = entry["by_first_condition"][first]
            rates = [f"{score[a]}/{score['measured_pairs']} ({score['percent'][a]:.2f}%)" for a in ARMS]
            delta = f"{score['delta_pp']:+.2f}" if score["delta_pp"] else "0.00"
            lines.append(
                f"| {name} | {rates[0]} | {rates[1]} | {delta} | {score['wins']} | {score['losses']} | {score['ties']} |"
            )
    lines.extend(
        [
            "",
            "The transfer rows use the installed Python guide. The last two rows",
            "use that guide on BigCodeBench Complete. The interrupted repeat is",
            "excluded. AIME uses exact match and formatting can affect the result.",
            "The IFEval rows score whole prompts. Keep studies separate.",
            "",
            "Recheck the [source measurements](skill-effectiveness.md) and this table",
            "with `python tools/muse_scorecard.py --order --check --json`.",
        ]
    )
    return ("\n".join(lines) + "\n").encode()


def outcome_cells(counts: dict[str, int] | None = None, y: int = 0) -> list[str]:
    cells = ['<g text-anchor="middle" font-weight="600">']
    for i, (key, first, last, fill) in enumerate(OUTCOME_COLUMNS):
        x = 832 + i * 80
        if counts is None:
            cells.append(f'<text x="{x}" y="48">{first}</text>')
            cells.append(f'<text x="{x}" y="66">{last}</text>')
        else:
            color = fill if counts[key] else "#f7f9fa"
            cells.append(f'<rect x="{x - 34}" y="{y}" width="68" height="39" rx="4" fill="{color}"/>')
            cells.append(f'<text x="{x}" y="{y + 25}">{counts[key]}</text>')
    return [*cells, "</g>"]


def chart(report: dict[str, Any]) -> bytes:
    """Fixed 0–100 scale and labels for both conditions. No embedded scripts or external assets."""
    height = 108 + 65 * len(report)
    has_aime = "AIME 2025" in report
    counts = all("outcomes" in item for item in report.values())
    transfer = counts and tuple(report) == FAMILIES[:2]
    canvas = 1140 if counts else 840
    subtitle = "Pass rate on matched tasks" if counts else "Share correct on matched tasks"
    footer = (
        "AIME uses exact match. Formatting may explain the AIME 2025 increase. One reply per condition."
        if has_aime
        else "One answer per condition · Separate task sets · No overall index"
    )
    label = "Muse · installed Python guide" if transfer else "Muse · public development sample"
    if tuple(report) == LIBRARY_GROUPS:
        label = "Muse · BigCodeBench development sample"
        rates = []
        for arm, title in zip(ARMS, ("unguided first", "guided first"), strict=True):
            scores = [item["by_first_condition"][arm] for item in report.values()]
            changed = sum(row["wins"] + row["losses"] for row in scores)
            total = sum(row["measured_pairs"] for row in scores)
            rates.append(f"{changed}/{total} {title}")
        footer = "Complete prompts · Original modules · No calibration · Verdicts differed in " + " and ".join(rates)
    if transfer:
        footer = "Publisher extraction · Base and additional tests required · Development sample"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas}" height="{height}" '
        f'viewBox="0 0 {canvas} {height}" role="img">',
        "<title>Muse performance by task, with and without guidance</title>",
        f'<rect width="{canvas}" height="{height}" fill="#ffffff"/>',
        '<g font-family="system-ui, sans-serif" fill="#152d45" font-size="15">',
        f'<text x="22" y="33" font-size="21" font-weight="bold">{label}</text>',
        f'<text x="22" y="59">{subtitle}</text>',
        '<rect x="464" y="46" width="14" height="14" fill="#405886"/>',
        '<text x="486" y="59">Without skills</text>',
        '<rect x="636" y="46" width="14" height="14" fill="#007868"/>',
        '<text x="658" y="59">With skill</text>',
    ]
    if counts:
        out.append('<text x="952" y="24" text-anchor="middle" font-weight="bold">Task counts</text>')
        out.extend(outcome_cells())
    for i, (name, entry) in enumerate(report.items()):
        row = entry["metrics"]["primary"]
        y = 82 + i * 65
        out.append(f'<text x="22" y="{y + 19}" font-weight="600">{name}</text>')
        detail = f"{row['measured_pairs']} pairs"
        if counts:
            out.extend(outcome_cells(entry["outcomes"], y))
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
    parser.add_argument("--check", action="store_true", help="Verify the committed report without rewriting it")
    parser.add_argument("--json", action="store_true", help="Include every metric and token count")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--order", action="store_true", help="Compare primary results by first request in each pair")
    selection.add_argument("--library-functions", action="store_true", help="Verify the BigCodeBench comparison")
    selection.add_argument("--all-studies", action="store_true", help="Build the original direct guidance chart")
    selection.add_argument(
        "--python-transfer", action="store_true", help="Verify the separate installed Python comparison"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.order:
            data, target = order_report(), ORDER_REPORT
        elif args.library_functions:
            data, target = library_study(), LIBRARY / "comparison.svg"
        elif args.python_transfer:
            data, target = transfer_study(), TRANSFER / "comparison.svg"
        elif args.all_studies:
            data, target = all_studies(), OVERVIEW
        else:
            data, target = original_studies(), REPORT / "comparison.svg"
        payload = order_table(data) if args.order else chart(data)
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
