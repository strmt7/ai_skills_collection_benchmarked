"""Replay the connection between the Muse development chart, maintained packages and task search."""

from __future__ import annotations

import argparse
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import muse_scorecard as cards
import package_skills as packages
import verify_muse_inputs as inputs
from _installed_search import TaskBatch
from _muse_pair import encode, sha256
from _package_ranking import Document, _tokens
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json

ROOT = Path(__file__).resolve().parents[1]
REVISION = "2ac255f302dc0977c214b973a32de4c018abb4c2"
REPORT = ROOT / "artifacts/research/2026-12-27/muse-delivery/delivery.json"


def rank_checks(documents: Sequence[Document], queries: tuple[str, ...], identity: str) -> dict[str, Any]:
    """Measure recovery of the study's catalog ID. This is not a relevance label."""
    if not queries or not any(doc.identifier == identity for doc in documents):
        raise ValueError("Missing query population or assigned ID")
    # Keep both groups in one batch so the same document collection is used in each comparison.
    reduced = tuple(" ".join(term for term in _tokens(q) if not term.isdecimal()) for q in queries)
    ranks = TaskBatch(documents, queries + reduced).rank(varied=False)
    size = len(queries)
    original, modified = ranks[:size], ranks[size:]
    if not all(original):
        raise ValueError("Expected matches for every original query")
    positions = [keys.index(identity) + 1 if identity in keys else None for keys in original]
    return {
        "queries": size,
        "assigned_id_positions": positions,
        "first": positions.count(1),
        "first_five": sum(p is not None and p <= 5 for p in positions),
        "first_changes_without_decimal_terms": sum(
            before[:1] != after[:1] for before, after in zip(original, modified, strict=True)
        ),
    }


def populations(queries: tuple[str, ...]) -> dict[str, Any]:
    """Load each variant from one historical Git revision with the product's source checks."""
    names = packages.CATALOG, packages.SOURCE_LOCK, packages.MIRROR_AUDIT, packages.OVERLAY_MANIFEST
    metadata = {name: raw for name, _, _, raw in packages.snapshot(ROOT, REVISION, *names)}
    rows = packages.selected_rows(ROOT, REVISION, None, metadata=metadata)
    manifest = strict_json(metadata[packages.OVERLAY_MANIFEST])
    portable = packages._select_maintained(ROOT, REVISION, rows, portable_subset=True, manifest=manifest)
    result: dict[str, Any] = {"manifest_entries": len(manifest["skills"])}
    for maintained in (False, True):
        records = list(packages._task_documents(ROOT, REVISION, rows, portable, maintained))
        docs = [doc for doc, _ in records]
        result["maintained" if maintained else "original"] = {
            "entries": len(records),
            "distinct_files": len({oid for _, oid in records}),
            "distinct_names_casefolded": len({doc.name.casefold() for doc in docs}),
            "python_requests": rank_checks(docs, queries, inputs.coding.SKILL),
        }
        if maintained:
            result["portable_bodies"] = {sha256(doc.instructions.encode()) for doc in docs}
    return result


def replay(assets: Path) -> dict[str, Any]:
    tasks, guide = inputs.inputs("python", assets)
    if inputs.fingerprint(tasks, guide) != inputs.EXPECTED["python"]:
        raise ValueError("Unexpected Python requests")
    index = populations(tuple(prompt for prompt, _ in tasks))
    bodies = index.pop("portable_bodies")
    families = {name: guide for name in cards.FAMILIES[:2]}
    families.update(dict.fromkeys(cards.FAMILIES[2:], inputs.reasoning.SKILL.read_bytes()))
    families.update({name: cohort.guide.read_bytes() for name, _, cohort, _ in cards.WRITING})
    families.update(dict.fromkeys(("AIME 2025", "AIME 2026"), inputs.math.SKILL.read_bytes()))
    chart = cards.all_studies()
    if chart.keys() != families.keys():
        raise ValueError("Unclassified chart family")
    studies = {}
    for family, body in families.items():
        scores = chart[family]["metrics"]["primary"]
        studies[family] = {
            "body_sha256": sha256(body),
            "portable_body_match": sha256(body) in bodies,
            **{
                name: scores[name]
                for name in ("measured_pairs", "default", "collection", "wins", "losses", "unresolved")
            },
        }
    return {
        "scope": "public_development",
        "catalog_revision": REVISION,
        "model_invocations": 0,
        "search": index,
        "chart": studies,
        "paired_tasks": sum(r["measured_pairs"] for r in studies.values()),
        "matched_body_pairs": sum(r["measured_pairs"] for r in studies.values() if r["portable_body_match"]),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path, help="Pinned EvalPlus archives for the Python pilot")
    parser.add_argument("--check", action="store_true", help="Require agreement with the published observations")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = replay(args.assets)
        if args.check and encode(report) != encode(strict_json(REPORT.read_bytes())):
            raise ValueError("Delivery report drift")
    except (*REPORT_ERRORS, RuntimeError, subprocess.SubprocessError):
        print('{"ok": false}' if args.json else "Could not verify the pinned inputs, catalog or delivery report.")
        return 1
    if args.json:
        print(encode({"ok": True, **report}).decode())
    else:
        print(
            f"Portable guide body matches in {report['matched_body_pairs']} of {report['paired_tasks']} charted pairs."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
