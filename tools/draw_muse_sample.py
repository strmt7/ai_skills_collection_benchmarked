"""Reproduce an outcome-blind publisher draw. Local planning only, without inference or enrollment."""

from __future__ import annotations

import argparse
import os
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import report_muse_population as audit
from _confirmation import publisher_digest, publisher_reservations
from _muse_pair import ARMS, encode, pinned, sha256
from _publisher_overlap import MIN_PERCENT, MIN_WINDOWS, WIDTH, OverlapIndex
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _windows_appcontainer import checked_path

Pool = dict[str, dict[str, str]]
METHOD = "muse-publisher-draw-v1"


def sampling_frame(rows: Iterable[audit.Row], withhold: object) -> tuple[dict[str, Any], Pool]:
    """Screen the full population before applying any suite quotas or manual holds."""
    overlap = OverlapIndex()
    inventory, remaining = audit.exact_inventory(rows, overlap)
    frequencies = Counter(content for _, content in remaining.values())
    flagged = overlap.flagged()
    eligible = {key: pair for key, pair in remaining.items() if frequencies[pair[1]] == 1 and key not in flagged}
    # Bind the same effective holds as older plans that supplied the reservations explicitly.
    automatic = {
        publisher_digest(family, key)
        for family, tasks in publisher_reservations().items()
        if family in inventory["families"]
        for key in tasks
    }
    if (
        not isinstance(withhold, list)
        or any(not isinstance(key, str) or (key not in eligible and key not in automatic) for key in withhold)
        or len(set(withhold)) != len(withhold)
    ):
        raise ValueError("Expected distinct additional holds from the screened population")
    pools: Pool = {family: {} for family in inventory["families"]}
    holds = automatic.union(withhold)
    for key in eligible.keys() - holds:
        family, digest = eligible[key]
        pools[family][key] = digest
    binding = {
        "method": METHOD,
        "sources": inventory["source_sha256"],
        "screen": [unicodedata.unidata_version, WIDTH, MIN_WINDOWS, MIN_PERCENT],
        "withhold": sorted(holds),
        "eligible": pools,
    }
    return {
        "scope": "publisher_draw_only",
        "frame_sha256": sha256(encode(binding)),
        "unicode_version": unicodedata.unidata_version,
        "unshared_rows": inventory["unshared_rows"],
        "held_for_review": inventory["unshared_rows"] - len(eligible),
        "publisher_reservations": len(automatic),
        "additional_holds": len(holds) - len(automatic),
        "available": {family: len(pool) for family, pool in pools.items()},
    }, pools


def _study(family: str, pool: dict[str, str], size: int, seed: str) -> dict[str, Any]:
    """Use separate permutations for sampling and first-condition allocation within a suite."""
    if type(size) is not int or not 1 <= size <= len(pool):
        raise ValueError("Unsupported sample size")

    def rank(purpose: str, key: str) -> str:
        return sha256(encode([METHOD, seed, family, purpose, key]))

    selected = sorted(pool, key=lambda key: (rank("sample", key), key))[:size]
    # Give the extra lead in an odd-sized suite to a separately drawn arm.
    extra = int(rank("extra", ""), 16) % 2 if size % 2 else 0
    leads = sorted(selected, key=lambda key: (rank("lead", key), key))
    guided = set(leads[: size // 2 + extra])
    return {
        "benchmark": family,
        "source_sha256": audit.sources()[family],
        "pairs": [{"publisher_id_sha256": key, "task_sha256": pool[key]} for key in selected],
        "first": [ARMS[int(key in guided)] for key in selected],
    }


def draw(plan: object, frame: dict[str, Any], pools: Pool) -> dict[str, Any]:
    """Require a fixed frame, explicit seed and positive per-suite counts, without replacements."""
    if (
        not isinstance(plan, dict)
        or set(plan) != {"schema_version", "frame_sha256", "seed_sha256", "counts"}
        or type(plan["schema_version"]) is not int
        or plan["schema_version"] != 1
        or plan["frame_sha256"] != frame["frame_sha256"]
        or not isinstance(plan["seed_sha256"], str)
        or re.fullmatch("[0-9a-f]{64}", plan["seed_sha256"]) is None
        or not isinstance(plan["counts"], dict)
        or not plan["counts"]
        or not plan["counts"].keys() <= pools.keys()
    ):
        raise ValueError("Invalid draw plan or changed sampling frame")
    return {
        "method": METHOD,
        "draw_plan_sha256": sha256(encode(plan)),
        "studies": [
            _study(family, pools[family], count, plan["seed_sha256"])
            for family, count in sorted(plan["counts"].items())
        ],
    }


def check_batch(
    studies: list[dict[str, Any]], draw_sha256: str, paths: list[Path]
) -> tuple[str, dict[str, dict[str, Any]]]:
    """Bind the complete, ordered task lists to ordinary unscored enrollment drafts."""
    if len(paths) != len(studies):
        raise ValueError("Expected one draft per sampled family")
    expected = {study["benchmark"]: study["pairs"] for study in studies}
    selected = {
        pair["publisher_id_sha256"]: (family, pair["task_sha256"])
        for family, pairs in expected.items()
        for pair in pairs
    }
    drafts = []
    for path in paths:
        draft = audit.read_draft(path)
        if not isinstance(draft, dict):
            raise ValueError("Expected an unscored manifest")
        drafts.append(draft)
    audit.check_drafts(drafts, selected, None)
    if len({draft["subject_sha256"] for draft in drafts}) != 1:
        raise ValueError("Different subjects in a single draw")
    by_family = {draft["benchmark"]: draft for draft in drafts}
    if {family: draft["pairs"] for family, draft in by_family.items()} != expected:
        raise ValueError("Draft membership or order changed")
    return sha256(encode({"draw_sha256": draw_sha256, "manifests": by_family})), by_family


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__, allow_abbrev=False)
    audit.add_publisher_inputs(parser)
    parser.add_argument(
        "--withhold", type=Path, help="Private JSON list of additional publisher ID digests to exclude."
    )
    parser.add_argument("--plan", type=Path, help="Frozen draw plan. Omit for frame counts and digest only.")
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--bigcodebench-holds",
        type=Path,
        help="Before sampling, write combined holds for the bounded BigCodeBench runtime",
    )
    action.add_argument("--output", type=Path, help="Write a new private draw outside the checkout.")
    action.add_argument("--check", type=Path, help="Recompute and verify an existing private draw byte for byte.")
    parser.add_argument("--manifest", type=Path, action="append", default=[], help="Check all drafts with --check.")
    parser.add_argument("--expect-batch", help="Require a previously recorded digest of the draw and all drafts.")
    parser.add_argument("--json", action="store_true")
    return parser


def _run(args: argparse.Namespace) -> dict[str, Any]:
    if bool(args.plan) != bool(args.output or args.check) or (args.manifest and not args.check):
        raise ValueError("Use plan with output or check. Drafts require check.")
    if args.expect_batch is not None and not args.manifest:
        raise ValueError("A batch digest requires every draft")
    withheld = audit.read_draft(args.withhold) if args.withhold else []
    if not isinstance(withheld, list):
        raise ValueError("Expected a list of additional holds")
    report, pools = sampling_frame(audit.population(args), withheld)
    if args.bigcodebench_holds:
        from _publisher_bigcodebench import candidates

        allowed = candidates(args.bigcodebench)
        extra = pools["bigcodebench"].keys() - allowed.keys()
        combined = sorted([*withheld, *extra])
        raw = encode(combined)
        _save_private(args.bigcodebench_holds, raw)
        return dict(scope="bigcodebench_holds", bigcodebench_additional_holds=len(extra), holds_sha256=sha256(raw))
    if not args.plan:
        return report
    sample = draw(audit.read_draft(args.plan), report, pools)
    raw = encode(sample)
    report["draw_sha256"] = sha256(raw)
    report["draw_plan_sha256"] = sample["draw_plan_sha256"]
    report["selected"] = {study["benchmark"]: len(study["pairs"]) for study in sample["studies"]}
    if args.check:
        pinned(args.check, report["draw_sha256"])
        if args.manifest:
            batch, _ = check_batch(sample["studies"], report["draw_sha256"], args.manifest)
            if args.expect_batch is not None and batch != args.expect_batch:
                raise ValueError("Different draft batch")
            report["draft_batch_sha256"] = batch
    else:
        _save_private(args.output, raw)
    return report


def _save_private(path: Path, raw: bytes) -> None:
    path = checked_path(path)
    if path.is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("Private draw belongs outside the checkout")
    with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
        stream.write(raw)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = _run(args)
    except REPORT_ERRORS:
        print('{"ok":false}' if args.json else "Check sources, holds, draw plan, output path and draft batch.")
        return 1
    if args.json:
        print(encode({"ok": True, **report}).decode())
    else:
        if "holds_sha256" in report:
            print(f"Holds {report['holds_sha256']}. Recompute the frame with --withhold before drawing.")
            return 0
        print(f"Sampling frame {report['frame_sha256']}")
        for family, count in sorted(report["available"].items()):
            print(f"{family} {count} available")
        if "draw_sha256" in report:
            print(f"Draw {report['draw_sha256']}")
        if "draft_batch_sha256" in report:
            print(f"Draft batch {report['draft_batch_sha256']}")
        print("Planning only. No enrollment, independent-task count or score.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
