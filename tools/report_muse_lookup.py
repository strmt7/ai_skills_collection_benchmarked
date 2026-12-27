"""Recompute the before-lookup comparison and optionally match both private grading runs."""

from __future__ import annotations

import argparse
import tarfile
from collections import Counter
from pathlib import Path
from typing import Any

import _muse_lookup_evidence as evidence
import muse_lookup as lookup
import report_muse_installed as paired
from _muse_pair import ARMS, encode, sha256
from _trial_report_cli import REPORT_ERRORS, ReportParser
from report_muse_navigation import count, digest, statuses

PLANS = "162f4a9eb31c26a415747fb1cc417a1892c466fd619bf6ca5d1311ea63536c20"
ROUTE = "1161f428e45ac7c26dac5f6f2c366dcbad88b27891cca7477c048796e79a2f64"
DIRECTORY = lookup.publisher.ROOT / "artifacts/research/2026-12-27/muse-lookup"
STEPS = ("lookup_reply", "draft_request", "draft_reply", "review_request", "review_reply", "submission")
PRIVATE = ("sessions", "controls", "grades", "repeat", "package", "installed", "model_file", "parquet")


def check_partial(outcome: dict[str, Any], inputs: dict[str, Any]) -> None:
    """An incomplete result has no admissible grade, even when a parser returned a verdict."""
    if not outcome["submitted"] or outcome["native"] is not None:
        if "partial" in outcome:
            raise ValueError("Unexpected partial record")
        return
    gap = outcome["partial"]
    size = inputs["fail_to_pass"] + inputs["pass_to_pass"]
    if count(gap["executed"], size) != size or "fix_cases" in outcome or "preservation_cases" in outcome:
        raise ValueError("Unexpected partial execution")
    code = count(gap["test_exit"], 255)
    if "invalid_lines" in gap:
        digest(gap["invalid_lines_sha256"])
        if (
            not code
            or type(gap["invalid_lines"]) is not int
            or gap["invalid_lines"] < 1
            or set(gap) != {"test_exit", "executed", "invalid_lines", "invalid_lines_sha256"}
        ):
            raise ValueError("Inconsistent non-UTF-8 evidence")
        return
    missing = count(gap["missing_fixes"], inputs["fail_to_pass"]) + count(
        gap["missing_preservation"], inputs["pass_to_pass"]
    )
    parsed = count(gap["parsed"], size)
    statuses(gap["statuses"], parsed)
    digest(gap["case_status_sha256"])
    if not missing or not parsed or missing + parsed != size or type(gap["publisher_resolved"]) is not bool:
        raise ValueError("Inconsistent parser inventory")


def check_edits(labels: dict[str, str], result: dict[str, Any]) -> None:
    draft = result["draft"]
    for stage, reason in (
        ("draft", "applicable" if draft["applicable"] else draft["reason"]),
        ("final", "applicable" if result["submitted"] else result["reason"]),
    ):
        valid = {"invalid_text" if reason == "oversize" else reason}
        if reason == "unseen_or_unchanged":
            valid = {"absent_path", "absent_source_text", "empty_search", "identical_replacement", "outside_excerpt"}
        if labels[stage] not in valid:
            raise ValueError("Inconsistent editor diagnosis")
    if result["kept"] and labels["draft"] != labels["final"]:
        raise ValueError("Changed diagnosis for unchanged draft")


def check_steps(row: dict[str, Any]) -> None:
    same = row["same"]
    if set(same) != set(STEPS) or any(type(value) is not bool for value in same.values()):
        raise ValueError("Missing equality observation")
    left, right = (row["results"][arm] for arm in ARMS)
    if same["lookup_reply"] and (not same["draft_request"] or left["navigation"] != right["navigation"]):
        raise ValueError("Same lookup yielded different context")
    if (
        same["draft_request"]
        and same["draft_reply"]
        and (not same["review_request"] or left["draft"] != right["draft"])
    ):
        raise ValueError("Same draft yielded different feedback")
    if same["review_reply"] and (
        left["kept"] != right["kept"] or same["submission"] != (same["draft_reply"] if left["kept"] else True)
    ):
        raise ValueError("Same review applied inconsistently")
    if left["kept"] and right["kept"] and same["submission"] != same["draft_reply"]:
        raise ValueError("Kept replies differ from drafts")
    if same["draft_request"] and same["submission"]:
        for key in ("submitted", "reason", "patch_sha256"):
            if left.get(key) != right.get(key):
                raise ValueError("Same submission yielded different edits")


def summarize(data: dict[str, Any]) -> dict[str, Any]:
    protocol, assignments, cases = lookup.cohort(PLANS)
    binding = {key: data[key] for key in ("route", "offers")}
    if sha256(encode(binding)) != ROUTE:
        raise ValueError("Different lookup or procedure")
    result = paired.summarize_pairs(data, protocol, assignments, cases, PLANS)
    same = Counter(dict.fromkeys(STEPS, 0))
    totals = result["diagnostics"]
    for key, row in data["issues"].items():
        if row["results"]["collection"]["selection"] != "delivered":
            raise ValueError("Missing automatic delivery")
        check_steps(row)
        same.update(row["same"])
        for arm in ARMS:
            outcome = row["results"][arm]
            check_partial(outcome, cases[key]["inputs"])
            check_edits(row["edit_checks"][arm], outcome)
            totals[arm].update(outcome["navigation"])
    return {**result, "same": same}


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare the public report with the recomputed summary")
    parser.add_argument("--json", action="store_true")
    group = parser.add_argument_group("Optional private replay. Supply all paths together.")
    group.add_argument("--captured", action="store_true", help="Require two independent ungraded capture directories")
    for name in PRIVATE:
        group.add_argument("--" + name.replace("_", "-"), type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    paths = {name: getattr(args, name) for name in PRIVATE if getattr(args, name) is not None}
    try:
        data = evidence.read(DIRECTORY / "observations.json")
        summary = summarize(data)
        if paths or args.captured:
            if len(paths) != len(PRIVATE):
                raise ValueError("Incomplete replay inputs")
            evidence.require(evidence.collect(PLANS, captured=args.captured, **paths), data)
        if args.check:
            evidence.require(evidence.read(DIRECTORY / "summary.json"), summary)
    except (*REPORT_ERRORS, RuntimeError, AttributeError, tarfile.TarError):
        print('{"ok":false}' if args.json else "Missing or inconsistent lookup evidence.")
        return 1
    print(encode({"ok": True, "private_replay": bool(paths), **summary} if args.json else summary["outcomes"]).decode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
