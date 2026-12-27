"""Recompute a single preregistered Muse repair comparison from public development records."""

from __future__ import annotations

import argparse
import re
from collections import Counter
from typing import Any

import muse_navigation as study
import muse_transfer
from _muse_pair import ARMS, Pair, compare, encode, pinned, sha256
from _swebench_editor import CONTEXT_BYTES
from _swebench_navigation import MAX_QUERIES
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json

DIRECTORY = study.publisher.ROOT / "artifacts/research/2026-12-27/muse-navigation"
PLANS_SHA256 = "145059db3425c2d945e72982107ec71f2e6b7787cb7d4acd2de55cb90ac72153"
TRANSFER_SHA256 = "643a84042e860a86248f876599008b8c8c24f954c11d210bc94c8f94be80f69e"


def digest(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("Invalid digest")
    return value


def count(value: int, maximum: int) -> int:
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError("Invalid count")
    return value


def statuses(values: dict[str, int], size: int) -> Counter[str]:
    if not isinstance(values, dict) or not set(values) <= {"PASSED", "FAILED", "SKIPPED", "ERROR"}:
        raise ValueError("Unexpected case status")
    if sum(count(n, size) for n in values.values()) != size:
        raise ValueError("Incomplete test group")
    return Counter(values)


def score(row: dict[str, Any], inputs: dict[str, Any], totals: Counter[str]) -> bool | None:
    """Preserve both the native verdict and any regressions. Rejected edits have no native grade."""
    if row["submitted"] is False:
        if (
            row["native"] is not None
            or not row["reason"]
            or {"patch_sha256", "edited_files", "fix_cases", "preservation_cases"}.intersection(row)
        ):
            raise ValueError("Invalid rejection")
        totals["no_submission"] += 1
        return False
    if row["submitted"] is not True:
        raise ValueError("Missing delivery status")
    digest(row["patch_sha256"])
    if not count(row["edited_files"], row["navigation"]["shown_files"]):
        raise ValueError("Missing edited files")
    totals["submitted"] += 1
    native = row["native"]
    if native is None:
        if row["reason"] != "incomplete_grader_record":
            raise ValueError("Missing reason for absent grade")
        totals["unresolved"] += 1
        return None
    digest(native["case_status_sha256"])
    before_failed = inputs["fail_to_pass"]
    before_passed = inputs["pass_to_pass"]
    fixes = statuses(row["fix_cases"], before_failed)
    existing = statuses(row["preservation_cases"], before_passed)
    if (
        type(native["resolved"]) is not bool
        or count(native["executed"], before_failed + before_passed) != before_failed + before_passed
        or count(native["extra_cases"], 0)
        or count(native["extra_nonpasses"], 0)
        or encode(fixes + existing) != encode(native["statuses"])
        or (native["resolved"] and (fixes["PASSED"] != before_failed or existing["FAILED"] or existing["ERROR"]))
        or (not native["resolved"] and fixes["PASSED"] + existing["PASSED"] == native["executed"])
    ):
        raise ValueError("Inconsistent native verdict")
    totals["native_verdicts"] += 1
    totals["previously_passing"] += before_passed
    totals["regressions"] += existing["FAILED"] + existing["ERROR"]
    totals["skipped"] += fixes["SKIPPED"] + existing["SKIPPED"]
    totals["nonzero_test_exit"] += bool(count(native["test_exit"], 255))
    return native["resolved"]


def assignments(transfer: bool) -> tuple[dict[str, Any], dict[str, Any]]:
    if transfer:
        protocol, cases = muse_transfer.cohort(TRANSFER_SHA256)
        return {key: slot for key, slot in protocol["assignments"].items() if slot is not None}, cases
    plans = strict_json(pinned(study.MANIFEST, PLANS_SHA256))
    controls = strict_json(pinned(study.publisher.NAVIGATION_REPORT, study.REPORT_SHA256))["cases"]
    if tuple(plans) != study.publisher.NAVIGATION_CASES:
        raise ValueError("Unexpected navigation population")
    return {key: {"first": ARMS[i % 2], "plan_sha256": value} for i, (key, value) in enumerate(plans.items())}, controls


def summarize(rows: dict[str, Any], *, transfer: bool = False) -> dict[str, Any]:
    slots, controls = assignments(transfer)
    if tuple(rows) != tuple(slots):
        raise ValueError("Expected the complete frozen cohort in order")
    totals = {
        arm: Counter(
            submitted=0,
            no_submission=0,
            unresolved=0,
            native_verdicts=0,
            previously_passing=0,
            regressions=0,
            skipped=0,
            nonzero_test_exit=0,
            matched_queries=0,
            reference_files_shown=0,
        )
        for arm in ARMS
    }
    reference = Counter(mentioned=0, available=0, lexical=0)
    regions = Counter(hunks=0, lexical=0, default=0, collection=0)
    seen: set[str] = set()
    pairs: list[Pair] = []
    for task, data in rows.items():
        run = digest(data["records_sha256"])
        if (
            run in seen
            or data["plan_sha256"] != slots[task]["plan_sha256"]
            or data["first"] != slots[task]["first"]
            or set(data["results"]) != set(ARMS)
            or controls[task]["observed"]["holds"]
        ):
            raise ValueError("Inconsistent plan or records")
        seen.add(run)
        inputs = controls[task]["inputs"]
        mentioned = data["reference"]["mentioned"]
        if type(mentioned) is not int or mentioned != inputs["multiple_file_headers"]:
            raise ValueError("Reference inventory drift")
        available = count(data["reference"]["available"], mentioned)
        reference["mentioned"] += mentioned
        reference["available"] += available
        reference["lexical"] += count(data["reference"]["lexical"], available)
        covered = data["regions"]
        hunks = covered["hunks"]
        if type(hunks) is not int or hunks < 1:
            raise ValueError("Missing reference regions")
        for field in regions:
            regions[field] += count(covered[field], hunks)
        pair: Pair = {}
        for arm, info in data["results"].items():
            stats = info["navigation"]
            recognized = count(stats["recognized"], min(count(stats["requested"], 65536), MAX_QUERIES))
            matched = count(stats["matched"], recognized)
            totals[arm]["matched_queries"] += matched
            shown = count(stats["shown_files"], controls[task]["source_count"])
            if not shown or not count(stats["shown_bytes"], CONTEXT_BYTES):
                raise ValueError("Missing source preview")
            windows = count(stats["requested_windows"], 3 * matched)
            if bool(matched) != bool(windows):
                raise ValueError("Inconsistent lookup results")
            totals[arm]["reference_files_shown"] += count(info["reference_files_shown"], min(available, shown))
            verdict = score(info, inputs, totals[arm])
            if verdict is not None:
                pair[arm] = {"solved": verdict}
        pairs.append(pair)
    comparison = compare(pairs, "solved")
    comparison["both"] = comparison["default"] - comparison["losses"]
    comparison["neither"] = comparison["ties"] - comparison["both"]
    return {
        "scope": "public_development",
        **({"environments": len(controls), "held": len(controls) - len(rows)} if transfer else {}),
        "assigned": len(rows),
        "primary": "submitted_and_publisher_resolved",
        "outcomes": comparison,
        "diagnostics": totals,
        "reference_files": reference,
        "complete_context_regions": regions,
        "observations_sha256": sha256(encode(rows)),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--study", choices=("navigation", "transfer"), default="navigation")
    parser.add_argument("--check", action="store_true", help="Compare with the published summary")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    transfer = args.study == "transfer"
    directory = DIRECTORY.with_name("muse-transfer") if transfer else DIRECTORY
    try:
        result = summarize(strict_json((directory / "observations.json").read_bytes()), transfer=transfer)
        if args.check and encode(result) != encode(strict_json((directory / "summary.json").read_bytes())):
            raise ValueError("Summary drift")
    except REPORT_ERRORS:
        print('{"ok": false}' if args.json else "Missing or inconsistent development results.")
        return 1
    if args.json:
        print(encode({"ok": True, **result}).decode())
    else:
        print(encode(result["outcomes"]).decode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
