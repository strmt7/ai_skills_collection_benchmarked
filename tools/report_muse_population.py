"""Count original publisher tasks remaining after exact exclusions. Offline only, no enrollment."""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Iterable, Iterator
from importlib import import_module
from pathlib import Path
from typing import Any

import _bigcodebench as libraries
import _evalplus_pilot as coding
import muse_ifeval as writing
import muse_reasoning as reasoning
from _confirmation import ENROLLMENT_INPUTS, development_content, publisher_digest, reserved_ids, validate_population
from _muse_pair import encode, pinned, sha256
from _publisher_overlap import OverlapIndex
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

Row = tuple[str, str, str]
EXPECTED = {"humaneval": 164, "mbpp": 378, "gsm8k": 1319, "bbh": 750, "ifeval": 541, "bigcodebench": 1140}


def library_rows(path: Path) -> Iterator[Row]:
    """Project just the identifier and original Complete prompt from the verified Parquet bytes."""
    source = import_module("pyarrow").BufferReader(pinned(path, libraries.DATASET_SHA256))
    table = import_module("pyarrow.parquet").read_table(
        source, columns=["task_id", "complete_prompt"], use_threads=False
    )
    for row in table.to_pylist():
        yield "bigcodebench", row["task_id"], row["complete_prompt"]


def _rows(args: argparse.Namespace) -> Iterator[Row]:
    for name in coding.DATASETS:
        family = name.removesuffix("Plus.jsonl.gz").lower()
        for row in coding.publisher_rows(args.evalplus, name):
            yield family, row["task_id"], row["prompt"]
    for name, digest in reasoning.DATA.items():
        raw = pinned(args.reasoning / name, digest)
        if name == "test.jsonl":
            for index, line in enumerate(raw.splitlines()):
                yield "gsm8k", f"{name}/{index}", strict_json(line)["question"]
        else:
            for index, row in enumerate(strict_json(raw)["examples"]):
                yield "bbh", f"{name}/{index}", row["input"]
    for line in pinned(args.ifeval / "input_data.jsonl", writing.FRAME).splitlines():
        row = strict_json(line)
        if type(row["key"]) is not int:
            raise ValueError("Invalid IFEval key")
        yield "ifeval", str(row["key"]), row["prompt"]
    yield from library_rows(args.bigcodebench)


def population(args: argparse.Namespace) -> Iterator[Row]:
    counts: Counter[str] = Counter()
    for family, key, prompt in _rows(args):
        counts[family] += 1
        yield family, key, prompt
    if counts != EXPECTED:
        raise ValueError("Incomplete publisher population")


def sources() -> dict[str, str]:
    """Use one pinned source per family. BBH spans three files, bound by their canonical digest map."""
    bbh = {key: value for key, value in reasoning.DATA.items() if key != "test.jsonl"}
    return {
        "bigcodebench": libraries.DATASET_SHA256,
        "gsm8k": reasoning.DATA["test.jsonl"],
        "bbh": sha256(encode(bbh)),
        "ifeval": writing.FRAME,
        **{name.removesuffix("Plus.jsonl.gz").lower(): digest for name, digest in coding.DATASETS.items()},
    }


def check_drafts(
    manifests: Iterable[object], remaining: dict[str, tuple[str, str]], overlap: OverlapIndex | None
) -> dict[str, int]:
    """Validate all proposed comparisons together, before enrollment or inference."""
    pins = sources()
    plans: set[str] = set()
    seen: set[str] = set()
    for index, study in enumerate(manifests, 1):
        if not isinstance(study, dict) or set(study) != {"benchmark", "pairs", *ENROLLMENT_INPUTS}:
            raise ValueError("Expected an unscored manifest")
        validate_population(study)
        family = study["benchmark"]
        plan = study["plan_sha256"]
        if plan in plans or study["source_sha256"] != pins.get(family):
            raise ValueError("Repeated plan or wrong publisher source")
        plans.add(plan)
        for position, pair in enumerate(study["pairs"], 1):
            if set(pair) != {"publisher_id_sha256", "task_sha256"}:
                raise ValueError("Expected an unscored pair")
            content = pair["task_sha256"]
            if remaining.get(pair["publisher_id_sha256"]) != (family, content) or content in seen:
                raise ValueError("Unmatched or repeated publisher input")
            seen.add(content)
            if overlap is not None:
                overlap.draft(index, position, pair["publisher_id_sha256"])
    return {"manifests": len(plans), "pairs": len(seen)}


def exact_inventory(
    rows: Iterable[Row], overlap: OverlapIndex | None
) -> tuple[dict[str, Any], dict[str, tuple[str, str]]]:
    """Return public counts and a separate private ID map after global exposure exclusions."""
    known = development_content()
    reserved = reserved_ids(known)
    excluded = {digest for group in known.values() for digest in group.values()}
    observed: set[str] = set()
    candidates: dict[str, tuple[str, str]] = {}
    families: dict[str, dict[str, int]] = {}
    for family, key, prompt in rows:
        identity = publisher_digest(family, key)
        if identity in observed or not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Invalid or repeated publisher task")
        observed.add(identity)
        if overlap is not None:
            overlap.add(identity, prompt)
        content = sha256(prompt.encode())
        original = known.get(family, {}).get(key)
        if original is not None and original != content:
            raise ValueError("Development content differs from publisher")
        counts = families.setdefault(
            family, dict(rows=0, reserved_id=0, reserved_content_only=0, repeated_content=0, unshared_rows=0)
        )
        counts["rows"] += 1
        if identity in reserved:
            counts["reserved_id"] += 1
            excluded.add(content)
        else:
            candidates[identity] = family, content
    if not families or any(
        publisher_digest(family, key) not in observed for family in families for key in known.get(family, {})
    ):
        raise ValueError("Missing development IDs in publisher population")

    # A reserved row may supply a previously unknown digest after a copy in another family.
    remaining: dict[str, tuple[str, str]] = {}
    for identity, (family, content) in candidates.items():
        if content in excluded:
            families[family]["reserved_content_only"] += 1
        else:
            remaining[identity] = family, content
    frequencies = Counter(content for _, content in remaining.values())
    for family, content in remaining.values():
        bucket = "unshared_rows" if frequencies[content] == 1 else "repeated_content"
        families[family][bucket] += 1
    result: dict[str, Any] = {
        "scope": "publisher_inventory_only",
        "source_sha256": sources(),
        "families": families,
        "rows": len(observed),
        "available_distinct_upper_bound": len(frequencies),
        "unshared_rows": sum(n == 1 for n in frequencies.values()),
    }
    return result, remaining


def summarize(rows: Iterable[Row], manifests: Iterable[object] = (), *, review_overlap: bool = False) -> dict[str, Any]:
    """Count ID exclusions first, then match exact content against every development family."""
    overlap = OverlapIndex() if review_overlap else None
    result, remaining = exact_inventory(rows, overlap)
    result["preflight"] = check_drafts(manifests, remaining, overlap)
    if overlap is not None:
        result["overlap"] = overlap.report(remaining.keys())
    return result


def read_draft(path: Path) -> object:
    """Bound each private draft before parsing. Never return file paths or manifest contents in errors."""
    path = checked_path(path)
    if not path.is_file():
        raise ValueError("Expected a manifest file")
    limit = 2 * 1024**2
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Draft exceeds 2 MiB")
    return strict_json(raw)


def add_publisher_inputs(parser: argparse.ArgumentParser) -> None:
    """Require the same complete publisher sources for inventory and sampling."""
    for name in ("evalplus", "reasoning", "ifeval"):
        parser.add_argument("--" + name, type=Path, required=True, metavar="DIR")
    parser.add_argument("--bigcodebench", type=Path, required=True, metavar="PARQUET")


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__, allow_abbrev=False)
    add_publisher_inputs(parser)
    parser.add_argument(
        "--manifest",
        type=Path,
        action="append",
        default=[],
        help="Unscored draft. Repeat for all plans in the proposed batch.",
    )
    parser.add_argument(
        "--review-overlap",
        action="store_true",
        help="Flag similar prompts for manual review. Add --json for one-based draft positions.",
    )
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        drafts = (read_draft(path) for path in args.manifest)
        result = summarize(population(args), drafts, review_overlap=args.review_overlap)
    except REPORT_ERRORS:
        print(
            '{"ok":false}'
            if args.json
            else "Check publisher inputs, development exclusions, draft manifests and PyArrow."
        )
        return 1
    if args.json:
        print(encode({"ok": True, **result}).decode())
    else:
        print(
            f"At most {result['available_distinct_upper_bound']} distinct inputs from {result['rows']} rows after exact exclusions."
        )
        checked = result["preflight"]
        if checked["manifests"]:
            print(f"Checked {checked['pairs']} proposed pairs across {checked['manifests']} draft manifests.")
        if args.review_overlap:
            review = result["overlap"]
            print(
                f"Overlap review found {review['linked_pairs']} linked pairs and {review['too_short']} too short "
                f"to screen. Review {len(review['draft_review'])} draft positions with --json."
            )
        print("No grading or confirmation credit. Related tasks still need review.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
