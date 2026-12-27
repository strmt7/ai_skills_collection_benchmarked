"""Inspect the pinned SWE-Gate task inventory and a proposed project-disjoint split offline."""

from __future__ import annotations

import argparse
import io
import json
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from _confirmation import ROOT, _exposure
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json

REVISION = "5f303b30dd53af3499d05558cfd82eda641be22b"
ARCHIVE_SHA256 = "3fb311ccb85fc46c86bce3f3ad45f8b1bacf8a7d97c33c2f1e8a1512b3b04d90"
RECORD = ROOT / "artifacts/research/2026-12-27/swe-gate/inventory.json"


@dataclass(frozen=True)
class Task:
    repository: str
    revision: str
    issue: str
    constraint: str
    mutation: str


def load(archive: Path) -> tuple[dict[str, Task], dict[str, Any]]:
    """Check assignments without unpacking or running the publisher's programs."""
    with archive.open("rb") as stream:
        raw = stream.read(40 * 1024**2 + 1)
    if sha256(raw).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Unverified SWE-Gate archive")
    prefix = f"SWE-Gate-{REVISION}/data/"
    tasks = {}
    recipes: Counter[str] = Counter()
    missing = set()
    with ZipFile(io.BytesIO(raw)) as release:
        info = strict_json(release.read(prefix + "dataset_info.json"))
        bases = strict_json(release.read(prefix + "docker_contexts/base_manifest.json"))["bases"]
        snapshots = {base["base_key"]: base for base in bases}
        rows = strict_json(release.read(prefix + "dataset/swe_if_instances.json"))
        members = set(release.namelist())
        for row in rows:
            key = row["instance_id"]
            build = row["docker_build"]
            base = snapshots[build["base_key"]]
            if key in tasks or key not in base["instances"] or base["repo_id"] != row["repo_id"]:
                raise ValueError("Ambiguous task or checkout")
            recipes[build["status"]] += 1
            directory = f"{prefix}instances/{key}/swe_if/"
            if directory + "validation_matrix.json" not in members:
                missing.add(key)
            issue, constraint, mutation = (
                sha256(release.read(directory + name)).hexdigest()
                for name in ("issue.md", "constraint.md", "mutant.patch")
            )
            tasks[key] = Task(row["repo_id"], base["repo_commit"], issue, constraint, mutation)
    if (
        len(tasks) != info["instance_count"]
        or len(snapshots) != info["base_context_count"]
        or missing != {entry["instance_id"] for entry in info["missing_optional_files"]}
    ):
        raise ValueError("Incomplete publication inventory")
    return tasks, {"base_contexts": len(snapshots), "publisher_build_status": recipes, "missing_matrices": len(missing)}


def describe(tasks: dict[str, Task], excluded: set[str]) -> dict[str, int]:
    """Report separate counts. Different constraints can legitimately reuse the same defect."""
    rows = list(tasks.values())
    return {
        "assignments": len(rows),
        "repositories": len({r.repository for r in rows}),
        "checkouts": len({(r.repository, r.revision) for r in rows}),
        "issue_texts": len({r.issue for r in rows}),
        "constraint_texts": len({r.constraint for r in rows}),
        "issue_constraint_pairs": len({(r.issue, r.constraint) for r in rows}),
        "mutations": len({r.mutation for r in rows}),
        "distinct_checkout_and_inputs": len(set(rows)),
        "known_development_issue_matches": sum(r.issue in excluded for r in rows),
    }


def check_split(tasks: dict[str, Task], plan: dict[str, Any], excluded: set[str]) -> dict[str, Any]:
    """Reject project reuse, previously exposed statements and repeated confirmation defects."""
    if not isinstance(plan, dict) or set(plan) != {"development", "confirmation"}:
        raise ValueError("Expected two groups")

    def select(keys: list[str]) -> dict[str, Task]:
        if not isinstance(keys, list) or not keys or len(set(keys)) != len(keys):
            raise ValueError("Missing or repeated assignments")
        return {key: tasks[key] for key in keys}

    development = select(plan["development"])
    confirmation = select(plan["confirmation"])
    overlap = {
        field: len(
            {getattr(t, field) for t in development.values()} & {getattr(t, field) for t in confirmation.values()}
        )
        for field in ("repository", "issue", "constraint", "mutation")
    }
    counts = describe(confirmation, excluded)
    disjoint = (
        not any(overlap.values())
        and not counts["known_development_issue_matches"]
        and counts["assignments"] == counts["issue_texts"] == counts["mutations"]
    )
    return {
        "disjoint": disjoint,
        "shared": overlap,
        "development": describe(development, excluded),
        "confirmation": counts,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path, help="Pinned publisher source ZIP")
    parser.add_argument("--split", type=Path, help="Private JSON lists of development and confirmation instance IDs")
    parser.add_argument("--check", action="store_true", help="Compare with the published inventory")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        tasks, metadata = load(args.archive)
        _, excluded = _exposure()
        result = {
            "scope": "task_inventory_only",
            "model_invocations": 0,
            "revision": REVISION,
            "archive_sha256": ARCHIVE_SHA256,
            **metadata,
            **describe(tasks, excluded),
        }
        if args.check and json.dumps(strict_json(RECORD.read_bytes()), sort_keys=True) != json.dumps(
            result, sort_keys=True
        ):
            raise ValueError("Inventory differs")
        ok = True
        if args.split is not None:
            with args.split.open("rb") as stream:
                raw = stream.read(128 * 1024 + 1)
            if len(raw) > 128 * 1024:
                raise ValueError("Excessive split")
            split = check_split(tasks, strict_json(raw), excluded)
            ok = split["disjoint"]
            result["split"] = split
    except REPORT_ERRORS:
        print('{"ok":false}' if args.json else "Could not verify the archive, inventory or split.")
        return 2
    if args.json:
        print(json.dumps({"ok": ok, **result}, sort_keys=True))
    else:
        print(f"{len(tasks)} assignments. Inventory only. " + ("Checks passed." if ok else "Split overlaps."))
    return int(not ok)


if __name__ == "__main__":
    raise SystemExit(main())
