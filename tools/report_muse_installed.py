"""Verify the paired installed-skill development results. No prompts, transcripts or network required."""

from __future__ import annotations

import argparse
from collections import Counter
from typing import Any

import muse_installed as study
from _muse_installed import MAX_SYMBOLS
from _muse_pair import ARMS, MAX_TOKENS, Pair, compare, encode, sha256
from _swebench_editor import CONTEXT_BYTES
from _swebench_navigation import MAX_QUERIES
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from report_muse_navigation import count, digest, score

PLANS = "e6d667d3dee053bed9e32a1fae5ebb804584866a3eafc332f5c1fbff35151b1b"
OFFERS = "bd7360167ca2458b20b7eac229d2a8da21cb46e7ecf05bb965945226103e9bcc"
DIRECTORY = study.publisher.ROOT / "artifacts/research/2026-12-27/muse-installed"
REJECTIONS = {"format", "empty", "invalid_text", "unseen_or_unchanged", "ambiguous", "overlap", "unchanged"}


def delivery(arm: str, row: dict[str, Any], offers: list[dict[str, str]], totals: Counter[str], files: int) -> None:
    """Keep nonactivation in the assigned denominator and distinguish delivery from behavior."""
    choice = row["selection"]
    selected = row["delivered"]
    if arm == "default":
        if choice != "unavailable" or selected is not None:
            raise ValueError("Unexpected baseline access")
    elif choice == "delivered":
        if selected not in offers:
            raise ValueError("Unregistered guide")
        totals[selected["name"]] += 1
    elif choice not in ("omitted", "invalid") or selected is not None:
        raise ValueError("Unexpected selection")
    totals[choice] += 1
    nav = row["navigation"]
    recognized = count(nav["recognized"], min(MAX_QUERIES, count(nav["requested"], 65536)))
    matched = count(nav["matched"], recognized)
    if bool(count(nav["requested_windows"], 3 * matched)) != bool(matched):
        raise ValueError("Unexpected source lookup")
    if not count(nav["shown_files"], files) or not count(nav["shown_bytes"], CONTEXT_BYTES):
        raise ValueError("Missing source context")
    draft = row["draft"]
    kept = row["kept"]
    if type(kept) is not bool or type(draft["applicable"]) is not bool:
        raise ValueError("Missing draft status")
    if draft["applicable"]:
        if set(draft) != {"applicable", "searched", "unmatched"}:
            raise ValueError("Unexpected draft evidence")
        searched = count(draft["searched"], MAX_SYMBOLS)
        totals["names_searched"] += searched
        totals["names_without_hits"] += count(draft["unmatched"], searched)
        totals["applicable_drafts"] += 1
    elif set(draft) != {"applicable", "reason"} or draft["reason"] not in REJECTIONS | {"oversize"}:
        raise ValueError("Invalid draft rejection")
    if row["submitted"] is False and row["reason"] not in REJECTIONS:
        raise ValueError("Unexpected final rejection")
    if kept:
        totals["kept"] += 1
        if row["submitted"] != draft["applicable"] or (
            not row["submitted"]
            and row["reason"] != ("invalid_text" if draft["reason"] == "oversize" else draft["reason"])
        ):
            raise ValueError("Kept edit changed")
    if row["submitted"] and not draft["applicable"]:
        totals["recovered_submissions"] += 1
    if not row["submitted"] and draft["applicable"]:
        totals["lost_submissions"] += 1


def common_edits(rows: dict[str, Any]) -> dict[str, Any]:
    """Describe the same tested issues on both sides. Selection depends on edits, so this cannot estimate uplift."""
    counts = {arm: Counter(fixes=0, regressions=0, skipped_existing=0) for arm in ARMS}
    issues = repairs = existing = 0
    for row in rows.values():
        results = row["results"]
        if any(result["native"] is None for result in results.values()):
            continue
        issues += 1
        # score() has validated both sets against the same publisher test counts.
        repairs += sum(results["default"]["fix_cases"].values())
        existing += sum(results["default"]["preservation_cases"].values())
        for arm, result in results.items():
            previous = Counter(result["preservation_cases"])
            counts[arm]["fixes"] += result["fix_cases"].get("PASSED", 0)
            counts[arm]["regressions"] += previous["FAILED"] + previous["ERROR"]
            counts[arm]["skipped_existing"] += previous["SKIPPED"]
    return {"issues": issues, "required_fixes": repairs, "previously_passing": existing, "by_arm": counts}


def summarize(data: dict[str, Any]) -> dict[str, Any]:
    protocol, assignments, cases = study.cohort(PLANS)
    if sha256(encode(data["offers"])) != OFFERS:
        raise ValueError("Changed cohort or installed guides")
    return summarize_pairs(data, protocol, assignments, cases, PLANS)


def summarize_pairs(
    data: dict[str, Any],
    protocol: dict[str, Any],
    assignments: dict[str, Any],
    cases: dict[str, Any],
    plan_digest: str,
) -> dict[str, Any]:
    """Apply the same scoring, assignment and attrition rules after each study verifies its own route."""
    rows, offers = data["issues"], data["offers"]
    if list(rows) != list(protocol["plans"]):
        raise ValueError("Missing or reordered issues")
    seen = set()
    pairs: list[Pair] = []
    totals = {
        arm: Counter(
            submitted=0,
            no_submission=0,
            regressions=0,
            kept=0,
            applicable_drafts=0,
            unresolved=0,
            recovered_submissions=0,
            lost_submissions=0,
            truncated=0,
            cached_requests=0,
        )
        for arm in ARMS
    }
    for task, row in rows.items():
        key = digest(row["records_sha256"])
        first = assignments[task]["first"]
        if (
            key in seen
            or row["plan_sha256"] != protocol["plans"][task]
            or first != row["first"]
            or set(row["results"]) != set(ARMS)
            or row["server_reset_verified"] is not False
        ):
            raise ValueError("Invalid assignment or isolation record")
        seen.add(key)
        count(row["readiness_cached_tokens"], 524288)
        order = ARMS if first == "default" else ARMS[::-1]
        pair: Pair = {}
        if len(row["usage"]) != len(ARMS) * len(study.STAGES):
            raise ValueError("Missing step")
        for i, usage in enumerate(row["usage"]):
            counters = totals[order[i // len(study.STAGES)]]
            tokens = count(usage["prompt_tokens"], 524288)
            if tokens == 0 or type(usage["truncated"]) is not bool:
                raise ValueError("Invalid completion")
            counters["truncated"] += usage["truncated"]
            counters["cached_requests"] += bool(count(usage["cached_tokens"], tokens))
            counters["prompt_tokens"] += tokens
            counters["generated_tokens"] += count(usage["generated_tokens"], MAX_TOKENS)
        for arm, result in row["results"].items():
            delivery(arm, result, offers, totals[arm], cases[task]["source_count"])
            verdict = score(result, cases[task]["inputs"], totals[arm])
            if verdict is not None:
                pair[arm] = {"solved": verdict}
        pairs.append(pair)
    return {
        "scope": "exposed_development_replay",
        "primary": "submitted_and_publisher_resolved",
        "plans_sha256": plan_digest,
        "observations_sha256": sha256(encode(data)),
        "population": len(cases),
        "held": len(cases) - len(rows),
        "assigned": len(rows),
        "outcomes": compare(pairs, "solved"),
        "diagnostics": totals,
        "both_grades_available": common_edits(rows),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare the recomputed report to the published result")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        summary = summarize(strict_json((DIRECTORY / "observations.json").read_bytes()))
        if args.check and encode(summary) != encode(strict_json((DIRECTORY / "summary.json").read_bytes())):
            raise ValueError("Summary drift")
    except REPORT_ERRORS:
        print('{"ok":false}' if args.json else "Missing or inconsistent installed skill results.")
        return 1
    print(encode({"ok": True, **summary} if args.json else summary["outcomes"]).decode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
