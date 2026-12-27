"""Check shared task identities across SWE-bench, SWT-Bench and TDD-Bench Verified."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from importlib import import_module
from pathlib import Path
from typing import Any

from _confirmation import ROOT, publisher_digest
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json

DIRECTORY = ROOT / "artifacts/research/2026-12-27/swe-task-overlap"
SOURCES = "56c0847db95ca51eb34c9d76f1c6910523dcf2cbaa174bdaedb42a76d257ed61"
Snapshot = tuple[str, str]
Inventory = dict[str, Snapshot]


def inventory(rows: list[dict[str, str]]) -> Inventory:
    result = {}
    for row in rows:
        key, repo, commit = row["instance_id"], row["repo"], row["base_commit"]
        if not repo or key in result or not re.fullmatch("[0-9a-f]{40}", commit):
            raise ValueError("Invalid or duplicate task")
        result[key] = (repo, commit)
    if not result:
        raise ValueError("Empty split")
    return result


def compare(groups: dict[str, Inventory]) -> dict[str, Any]:
    """Fail on conflicting attributions. Never multiply one issue by the number of views of it."""
    all_tasks: Inventory = {}
    for split in groups.values():
        for key, snapshot in split.items():
            if all_tasks.setdefault(key, snapshot) != snapshot:
                raise ValueError("Inconsistent base for a shared ID")
    identities = sorted(publisher_digest("swe-bench", key) for key in all_tasks)
    return {
        "scope": "public_metadata_only",
        "model_invocations": 0,
        "rows": sum(map(len, groups.values())),
        "distinct_ids": len(identities),
        "distinct_snapshots": len(set(all_tasks.values())),
        "distinct_repositories": len({repo for repo, _ in all_tasks.values()}),
        "ids_sha256": hashlib.sha256("\n".join(identities).encode()).hexdigest(),
        "order": list(groups),
        "intersections": [[len(left.keys() & right.keys()) for right in groups.values()] for left in groups.values()],
    }


def reproduce(directory: Path) -> dict[str, Any]:
    manifest = (DIRECTORY / "sources.json").read_bytes()
    if hashlib.sha256(manifest).hexdigest() != SOURCES:
        raise ValueError("Unexpected manifest")
    lock = strict_json(manifest)

    def read(name: str) -> bytes:
        entry = lock[name]
        with (directory / name).open("rb") as stream:
            raw = stream.read(entry["bytes"] + 1)
        if len(raw) != entry["bytes"] or hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError("Incorrect source")
        return raw

    parquet = import_module("pyarrow.parquet")
    buffer = import_module("pyarrow").BufferReader
    groups: dict[str, Inventory] = {}
    for name in lock:
        if name.endswith(".parquet"):
            table = parquet.read_table(
                buffer(read(name)), columns=["instance_id", "repo", "base_commit"], use_threads=False
            )
            groups[name.removesuffix(".parquet")] = inventory(table.to_pylist())
    # Reproduce the publisher's membership filter without running its code.
    read("dataset_preparation.py")
    parent = groups.pop("tdd-parent")
    if parent != groups["verified"]:
        raise ValueError("Verified metadata differs across versions")
    allowed = [line.strip() for line in read("id_list.txt").decode("ascii").splitlines()]
    if not allowed or len(set(allowed)) != len(allowed) or not set(allowed) <= parent.keys():
        raise ValueError("Unknown or repeated TDD task")
    groups["tdd-verified"] = {key: parent[key] for key in allowed}
    return compare(groups)


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True, help="Local snapshots named in sources.json")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = reproduce(args.inputs)
        if args.check and report != strict_json((DIRECTORY / "overlap.json").read_bytes()):
            raise ValueError("Recorded results differ")
    except REPORT_ERRORS:
        print('{"ok": false}' if args.json else "Could not verify the benchmark inventory.")
        return 1
    if args.json:
        print(json.dumps({"ok": True, **report}))
    else:
        print(f"{report['rows']} rows, {report['distinct_ids']} distinct issue IDs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
