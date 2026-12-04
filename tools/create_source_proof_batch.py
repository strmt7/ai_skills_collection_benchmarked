#!/usr/bin/env python3
"""Record source provenance checks for a category-spread skill batch."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

import sys

sys.path.insert(0, str(ROOT / "tools"))

import build_catalog
import check_benchmark_artifact
from _bootstrap_paths import checked_path
from _lib_b import determinism as _det
from _trial_protocol import relative_path

ARCHIVED_BATCH = "2026-04-17-first-source-proofs"


def load_json(path: Path) -> Any:
    """Read a UTF-8 JSON input.

    Parameters
    ----------
    path : Path
        Location of the JSON document.

    Returns
    -------
    Any
        Decoded JSON value.
    """
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    """Write repeatable UTF-8 JSON with sorted keys and a final newline.

    Parameters
    ----------
    path : Path
        Output path whose directories are created when necessary.
    data : Any
        JSON-serializable value to write.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def git_sha(ref: str = "HEAD") -> str:
    """Resolve a Git reference in the collection checkout.

    Parameters
    ----------
    ref : str
        Git revision expression. The default resolves HEAD.

    Returns
    -------
    str
        Resolved object name without the command's trailing newline.
    """
    return subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", ref], text=True).strip()


def select_category_spread(catalog: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    """Select the first catalog entry in each category, up to the limit.

    Parameters
    ----------
    catalog : list[dict]
        Entries in their existing catalog order.
    limit : int
        Maximum number of selected entries. Zero selects an empty list.

    Returns
    -------
    list[dict]
        Selected entries in catalog order.

    Raises
    ------
    ValueError
        If the limit is negative.
    """
    if limit < 0:
        raise ValueError("the skill limit must be non-negative")
    selected: list[dict[str, Any]] = []
    seen_categories: set[str] = set()
    for entry in catalog:
        if len(selected) >= limit:
            break
        if entry["category"] in seen_categories:
            continue
        selected.append(entry)
        seen_categories.add(entry["category"])
    return selected


def sha256_text(text: str) -> str:
    """Hash the UTF-8 representation of a string.

    Parameters
    ----------
    text : str
        Exact text to hash.

    Returns
    -------
    str
        Lowercase SHA-256 hexadecimal digest.
    """
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def first_matching_line(lines: list[str], prefixes: tuple[str, ...]) -> str:
    """Describe the first source line with a recognized prefix.

    Parameters
    ----------
    lines : list[str]
        Source lines in their original order.
    prefixes : tuple[str, ...]
        Lowercase prefixes matched after trimming each line.

    Returns
    -------
    str
        One-based line label. A missing match uses the original line 1 fallback.
    """
    for index, line in enumerate(lines, 1):
        if line.strip().lower().startswith(prefixes):
            return f"line {index}"
    return "line 1"


def proof_for(entry: dict[str, Any], skill_text: str) -> dict[str, Any]:
    """Extract provenance, activation and workflow observations from skill text.

    Parameters
    ----------
    entry : dict
        Catalog entry with its paths, source revision and resource flags.
    skill_text : str
        Exact mirrored instructions with frontmatter.

    Returns
    -------
    dict
        Source observations and evidence citations for the result.
    """
    meta, body = build_catalog.parse_frontmatter(skill_text)
    headings = build_catalog.headings(body)
    activation = entry["description"].rstrip(".")
    required_context = [
        f"Read the mirrored SKILL.md at {entry['mirrored_path']}/SKILL.md.",
        f"Use source provenance {entry['source_repo']} {entry['source_path']} at {entry['commit_sha']}.",
    ]
    resources = entry.get("resources") or {}
    if any(resources.values()):
        enabled = ", ".join(key for key, value in sorted(resources.items()) if value)
        required_context.append(f"Load bundled resources on demand: {enabled}.")
    safe_boundaries = [
        "Follow repository-level AGENTS.md and use one AI session only.",
        "Do not claim a runtime benchmark pass without a validated artifact.",
        "Do not use or emit real credentials; keep provider-shaped examples neutralized.",
    ]
    workflow_steps = [
        "Confirm the user task matches the skill description or source path.",
        "Read the local SKILL.md mirror and only then load referenced resources if needed.",
        "Execute the smallest task-specific workflow that produces objective evidence.",
        "Record commands, files read, outputs, metrics, and citations before making claims.",
    ]
    lines = skill_text.splitlines()
    evidence = [
        {
            "source_path": entry["source_path"],
            "line_or_section": first_matching_line(lines, ("name:",)),
            "claim": f"Skill identity is {meta.get('name') or entry['name']}.",
        },
        {
            "source_path": entry["source_path"],
            "line_or_section": first_matching_line(lines, ("description:",)),
            "claim": activation,
        },
    ]
    if headings:
        evidence.append(
            {
                "source_path": entry["source_path"],
                "line_or_section": f"section {headings[0]}",
                "claim": f"Observed workflow section: {headings[0]}.",
            }
        )
    return {
        "activation_conditions": [activation],
        "required_context": required_context,
        "safe_boundaries": safe_boundaries,
        "workflow_steps": workflow_steps,
        "proof_evidence": evidence,
        "observed_headings": headings,
    }


def build_result(entry: dict[str, Any], scenario: dict[str, Any], skill_text: str) -> dict[str, Any]:
    """Construct a source-proof result from the chosen entry and scenario.

    Parameters
    ----------
    entry : dict
        Catalog entry supplying source identity and checksums.
    scenario : dict
        Existing benchmark scenario with its declared ID.
    skill_text : str
        Exact mirrored instructions with frontmatter.

    Returns
    -------
    dict
        Deterministic result payload with source observations and identity.
    """
    proof = proof_for(entry, skill_text)
    return proof | {
        "skill_id": entry["id"],
        "scenario_id": scenario["id"],
        "source_repo": entry["source_repo"],
        "source_path": entry["source_path"],
        "source_commit": entry["commit_sha"],
        "skill_file_sha256": entry["skill_file_sha256"],
    }


def build_transcript(
    *, batch_name: str, timestamp_utc: str, catalog_commit: str, entry: dict[str, Any], skill_text: str
) -> str:
    """Render the text transcript for a source-proof artifact.

    Parameters
    ----------
    batch_name : str
        Recorded source-proof batch name.
    timestamp_utc : str
        Resolved UTC timestamp for the run.
    catalog_commit : str
        Catalog revision recorded by the run.
    entry : dict
        Selected catalog entry with source provenance.
    skill_text : str
        Exact mirrored instructions for the line count.

    Returns
    -------
    str
        Deterministic transcript ending with a newline.
    """
    return "\n".join(
        [
            f"batch: {batch_name}",
            f"timestamp_utc: {timestamp_utc}",
            "runner: tools/create_source_proof_batch.py",
            f"catalog_commit: {catalog_commit}",
            f"skill_id: {entry['id']}",
            f"scenario_id: {scenario_id_for(entry)}",
            f"read: {entry['mirrored_path']}/SKILL.md",
            f"source: {entry['immutable_source_url']}",
            f"skill_file_sha256: {entry['skill_file_sha256']}",
            f"line_count: {skill_text.count(chr(10)) + 1}",
            "checks:",
            "- parsed SKILL.md frontmatter/body",
            "- produced source-grounded proof JSON",
            "- recorded source path citations",
            "- validated artifact with tools/check_benchmark_artifact.py",
            "",
        ]
    )


def scenario_id_for(entry: dict[str, Any]) -> str:
    """Derive the conventional source-proof scenario ID.

    Parameters
    ----------
    entry : dict
        Catalog entry containing the skill ID.

    Returns
    -------
    str
        Scenario ID prefixed with skill-proof-.
    """
    return f"skill-proof-{entry['id']}"


def build_artifact(
    *,
    batch_name: str,
    catalog_commit: str,
    entry: dict[str, Any],
    scenario: dict[str, Any],
    timestamp_utc: str,
    result: dict[str, Any],
    skill_text: str,
) -> dict[str, Any]:
    """Construct repeatable source-proof artifact metadata.

    Parameters
    ----------
    batch_name : str
        Recorded batch name.
    catalog_commit : str
        Catalog revision recorded by the run.
    entry : dict
        Selected catalog entry and pinned source identity.
    scenario : dict
        Scenario with the evaluator path and objective checks.
    timestamp_utc : str
        Resolved UTC timestamp recorded by the run.
    result : dict
        Source-proof payload returned by build_result.
    skill_text : str
        Exact mirrored instructions for source metrics.

    Returns
    -------
    dict
        Artifact manifest with the original provenance classification and metrics.
    """
    proof = {
        "observed_headings": result["observed_headings"],
        "proof_evidence": result["proof_evidence"],
        "activation_conditions": result["activation_conditions"],
        "workflow_steps": result["workflow_steps"],
    }
    return {
        "artifact_version": "1.0",
        "artifact_kind": "provenance_check",
        "skill_id": entry["id"],
        "scenario_id": scenario["id"],
        "catalog_commit": catalog_commit,
        "source_commit": entry["commit_sha"],
        "source_repo": entry["source_repo"],
        "source_path": entry["source_path"],
        "runner": {
            "timestamp_utc": timestamp_utc,
            "tool": "tools/create_source_proof_batch.py",
            "model_or_runtime": "local-deterministic-source-proof-runner",
            "batch_name": batch_name,
        },
        "scenario_requirements": {
            "visual_or_browser": False,
            "context_memory": False,
            "token_efficiency_claim": False,
        },
        "input_snapshot": {
            "kind": "source-skill-repository",
            "identifier": entry["immutable_source_url"],
            "is_real": True,
            "source_commit": entry["commit_sha"],
            "mirrored_path": entry["mirrored_path"],
            "skill_file_sha256": entry["skill_file_sha256"],
        },
        "execution": {
            "fresh_session": True,
            "commands_or_transcript_path": "transcript.txt",
        },
        "outputs": {
            "path": "result.json",
            "schema": scenario["evaluator_path"],
            "result_sha256": sha256_text(json.dumps(result, sort_keys=True)),
        },
        "metrics": {
            "source_line_count": skill_text.count("\n") + 1,
            "observed_heading_count": len(proof["observed_headings"]),
            "proof_evidence_count": len(proof["proof_evidence"]),
            "activation_condition_count": len(proof["activation_conditions"]),
            "workflow_step_count": len(proof["workflow_steps"]),
        },
        "independence": {
            "task_defined_outside_skill": False,
            "evaluator_defined_outside_skill": True,
            "expected_result_defined_outside_skill": False,
            "uses_exact_skill_content_for_expected_result": True,
            "skill_content_usage": (
                "source text used only for provenance and activation extraction; this artifact is "
                "not a counted runtime benchmark pass"
            ),
        },
        "evidence": {
            "artifact_paths": ["result.json", "transcript.txt"],
            "citations_or_paths": [entry["source_path"], f"{entry['mirrored_path']}/SKILL.md", "AGENTS.md"],
        },
        "objective_checks": scenario["objective_checks"],
    }


def write_artifact(
    *,
    batch_dir: Path,
    batch_name: str,
    catalog_commit: str,
    entry: dict[str, Any],
    scenario: dict[str, Any],
    timestamp_utc: str,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Write and validate a source-proof result, transcript and artifact.

    Parameters
    ----------
    batch_dir : Path
        Batch directory inside the collection checkout.
    batch_name : str
        Recorded batch name.
    catalog_commit : str
        Catalog revision recorded by the run.
    entry : dict
        Selected catalog entry pointing to the mirrored skill.
    scenario : dict
        Scenario for the artifact and its validation.
    timestamp_utc : str
        Resolved UTC timestamp recorded by the run.
    dry_run : bool
        Return prospective paths and a dry-run verdict without writing.

    Returns
    -------
    dict
        Skill and scenario identifiers, artifact path and validation result.
    """
    run_dir = batch_dir / entry["id"] / scenario["id"]
    skill_path = ROOT / entry["mirrored_path"] / "SKILL.md"
    skill_text = skill_path.read_text(encoding="utf-8")
    result = build_result(entry, scenario, skill_text)
    transcript = build_transcript(
        batch_name=batch_name,
        timestamp_utc=timestamp_utc,
        catalog_commit=catalog_commit,
        entry=entry,
        skill_text=skill_text,
    )
    artifact = build_artifact(
        batch_name=batch_name,
        catalog_commit=catalog_commit,
        entry=entry,
        scenario=scenario,
        timestamp_utc=timestamp_utc,
        result=result,
        skill_text=skill_text,
    )
    artifact_rel = (run_dir / "artifact.json").relative_to(ROOT).as_posix()
    if dry_run:
        return {
            "skill_id": entry["id"],
            "scenario_id": scenario["id"],
            "artifact_path": artifact_rel,
            "validation": {"verdict": "dry_run", "errors": []},
        }
    run_dir.mkdir(parents=True, exist_ok=True)
    write_json(run_dir / "result.json", result)
    (run_dir / "transcript.txt").write_text(transcript, encoding="utf-8")
    write_json(run_dir / "artifact.json", artifact)
    validation = check_benchmark_artifact.validate_artifact(run_dir / "artifact.json")
    return {
        "skill_id": entry["id"],
        "scenario_id": scenario["id"],
        "artifact_path": artifact_rel,
        "validation": validation,
    }


def build_parser() -> argparse.ArgumentParser:
    """Declare the public source-proof command arguments.

    Returns
    -------
    argparse.ArgumentParser
        Parser for source-proof previews and new output batches.
    """
    parser = argparse.ArgumentParser(
        description="Record source provenance checks for a category-spread skill batch.",
    )
    parser.add_argument(
        "--batch-name",
        default=ARCHIVED_BATCH,
        help="Output batch directory name. Preview the archived batch with --dry-run.",
    )
    parser.add_argument("--limit", type=int, default=10, help="Maximum number of skills to include.")
    parser.add_argument(
        "--catalog-commit", default=None, help="Override the recorded catalog commit (defaults to HEAD)."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Compute would-be outputs but write nothing. Combined with --json, prints the plan.",
    )
    parser.add_argument(
        "--json",
        dest="emit_json",
        action="store_true",
        help="Emit a machine-readable JSON summary on stdout instead of the default line.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Preview a source-proof batch or write it to a named directory.

    Parameters
    ----------
    argv : list[str] or None
        Arguments excluding the program name. None reads the process arguments.

    Returns
    -------
    int
        Zero for a complete batch or preview, and one for incomplete artifacts.

    Raises
    ------
    SystemExit
        Argparse exit for help or invalid arguments.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.limit < 0:
        parser.error("--limit must be non-negative")
    try:
        name = relative_path(args.batch_name)
        if "/" in name:
            raise ValueError("expected one portable directory name")
        batch_dir = checked_path(ROOT, f"artifacts/benchmark-runs/{name}")
    except ValueError as error:
        parser.error(f"invalid --batch-name ({error})")
    if not args.dry_run and name.casefold() == ARCHIVED_BATCH:
        parser.error("the archived batch can only be previewed with --dry-run. Name a new batch with --batch-name")

    catalog = load_json(ROOT / "data" / "skills_catalog.json")
    scenarios = {item["id"]: item for item in load_json(ROOT / "data" / "benchmark_scenarios.json")}
    # Determinism precedence:
    #   1. SOURCE_DATE_EPOCH env (https://reproducible-builds.org/docs/source-date-epoch/)
    #   2. Existing manifest's generated_at_utc (idempotent regeneration)
    #   3. Latest commit time of the catalog (input-anchored fallback)
    existing_manifest = batch_dir / "manifest.json"
    catalog_commit = args.catalog_commit or _det.resolve_catalog_commit(
        root=ROOT,
        existing_manifest_value=_det.existing_field(existing_manifest, "catalog_commit"),
    )
    timestamp = _det.resolve_timestamp(
        existing_manifest_value=_det.existing_field(existing_manifest, "generated_at_utc"),
        fallback_epoch=lambda: _det.git_latest_commit_epoch_for(ROOT, [ROOT / "data" / "skills_catalog.json"]),
    )
    selected = select_category_spread(catalog, args.limit)
    results: list[dict[str, Any]] = []
    for entry in selected:
        scenario_id = scenario_id_for(entry)
        results.append(
            write_artifact(
                batch_dir=batch_dir,
                batch_name=args.batch_name,
                catalog_commit=catalog_commit,
                entry=entry,
                scenario=scenarios[scenario_id],
                timestamp_utc=timestamp,
                dry_run=args.dry_run,
            )
        )
    manifest = {
        "batch_name": args.batch_name,
        "catalog_commit": catalog_commit,
        "generated_at_utc": timestamp,
        "selection_policy": f"first {len(selected)} distinct categories in catalog order",
        "artifact_count": len(results),
        "artifacts": results,
    }
    if not args.dry_run:
        write_json(batch_dir / "manifest.json", manifest)
    incomplete = [item for item in results if item["validation"]["verdict"] not in ("artifact_complete", "dry_run")]
    if args.emit_json:
        print(
            json.dumps(
                {
                    "dry_run": args.dry_run,
                    "batch_name": args.batch_name,
                    "catalog_commit": catalog_commit,
                    "generated_at_utc": timestamp,
                    "artifact_count": len(results),
                    "incomplete_count": len(incomplete),
                    "incomplete": incomplete,
                },
                indent=2,
                sort_keys=True,
            )
        )
    else:
        verb = "Would write" if args.dry_run else "Wrote"
        print(f"{verb} {len(results)} source-proof artifacts to {batch_dir.relative_to(ROOT)}")
        if incomplete:
            print(json.dumps(incomplete, indent=2, sort_keys=True))
    return 1 if incomplete else 0


if __name__ == "__main__":
    raise SystemExit(main())
