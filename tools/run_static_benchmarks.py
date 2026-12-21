#!/usr/bin/env python3
"""Run offline benchmark checks that can be proven from this repository.

The tool measures static structural properties of the mirrored skill catalog
(hashes, scenario coverage, frontmatter, human catalog page existence) and
folds in every validated runtime or provenance artifact under
``artifacts/benchmark-runs/``. It writes three outputs:

* ``data/static_benchmark_results.json`` (canonical JSON)
* ``docs/benchmark-results.md`` (human report)
* ``docs/skill-quality-findings.md`` (per-skill fix-point table)

The ``--check`` subcommand re-runs the measurement in-memory and compares it
byte-for-byte against the committed files. When inputs genuinely drift (for
example because a mirrored directory hash changes upstream), ``--check``
prints a compact, sortable drift report pointing at the exact fields that
moved rather than a vague "is stale" message. Operators can then decide
whether to regenerate (`run_static_benchmarks.py`) or fix the upstream input.

The CI contract (`--check` exit codes 0/1) is preserved; progress output is
routed to stderr so stdout remains machine-consumable.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import build_catalog
import check_benchmark_artifact
import validate_catalog
from _lib_c import (
    describe_data_drift,
    describe_text_drift,
    load_json,
    log_progress,
    progress_iter,
    write_json_canonical,
    write_text,
)

DATA_PATH = ROOT / "data" / "static_benchmark_results.json"
RESULTS_DOC = ROOT / "docs" / "benchmark-results.md"
QUALITY_DOC = ROOT / "docs" / "skill-quality-findings.md"


# --------------------------------------------------------------------------- #
# artifact discovery
# --------------------------------------------------------------------------- #


def _read_artifacts(registry: check_benchmark_artifact.BenchmarkRegistry) -> tuple[list[dict[str, Any]], Counter[str]]:
    root = ROOT / "artifacts" / "benchmark-runs"
    records: list[dict[str, Any]] = []
    tracks: Counter[str] = Counter()
    errors: list[str] = []
    if root.exists() and not root.is_dir():
        raise InvalidRegistry("artifacts/benchmark-runs must be a directory")
    for artifact_path in sorted(root.rglob("artifact.json")):
        artifact, validation, track = check_benchmark_artifact.inspect_artifact(artifact_path, registry)
        relative = artifact_path.relative_to(ROOT).as_posix()
        if validation["verdict"] != "artifact_complete":
            errors.extend(f"{relative}: {error}" for error in validation["errors"])
            continue
        if artifact["artifact_kind"] == "independent_benchmark":
            if not isinstance(track, str) or not track:
                errors.append(f"{relative}: missing dataset track")
                continue
            tracks[track] += 1
        records.append(
            {
                "artifact_path": relative,
                "artifact_kind": artifact["artifact_kind"],
                "skill_id": artifact["skill_id"],
                "scenario_id": artifact["scenario_id"],
                "source_repo": artifact["source_repo"],
                "source_path": artifact["source_path"],
                "source_commit": artifact["source_commit"],
                "catalog_commit": artifact["catalog_commit"],
                "runner": artifact["runner"],
                "metrics": artifact.get("metrics", {}),
                "benchmark_verdict": artifact.get("metrics", {}).get("benchmark_verdict"),
                "score_percent": artifact.get("metrics", {}).get("score_percent"),
                "validation": validation,
            }
        )
    if errors:
        raise InvalidRegistry("\n".join(errors))
    return records, tracks


# --------------------------------------------------------------------------- #
# per-skill static checks
# --------------------------------------------------------------------------- #


def _skill_doc_path(entry: dict[str, Any]) -> Path:
    return (
        ROOT
        / "docs"
        / "catalog"
        / "skills"
        / "by-category"
        / build_catalog.slug(entry["category"])
        / build_catalog.slug(entry["subcategory"])
        / f"{entry['install_name']}.md"
    )


def _check_entry(
    entry: dict[str, Any],
    scenarios: dict[str, dict[str, Any]],
    artifacts_by_skill: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    mirror = ROOT / entry["mirrored_path"]
    skill_file = mirror / "SKILL.md"
    agent_ready = ROOT / entry["agent_ready_path"]
    skill_doc = _skill_doc_path(entry)
    agent_ready_text = agent_ready.read_text(encoding="utf-8") if agent_ready.is_file() else ""

    checks = {
        "mirror_directory_exists": mirror.is_dir(),
        "root_skill_file_exists": skill_file.is_file(),
        "no_nested_skill_files": len(list(mirror.rglob("SKILL.md"))) == 1 if mirror.exists() else False,
        "skill_file_hash_matches": skill_file.is_file()
        and build_catalog.sha256_file(skill_file) == entry["skill_file_sha256"],
        "skill_directory_hash_matches": mirror.is_dir()
        and build_catalog.sha256_tree(mirror, file_modes=entry.get("file_modes")) == entry["skill_dir_sha256"],
        "agent_ready_skill_exists": agent_ready.is_file(),
        "agent_ready_frontmatter_present": agent_ready_text.startswith("---\n"),
        "agent_ready_markdown_concise": len(agent_ready_text.splitlines()) <= 120,
        "scenario_count_ok": len(entry["benchmark_scenarios"]) >= build_catalog.MIN_SCENARIOS + 1,
        "source_proof_first": bool(entry["benchmark_scenarios"])
        and entry["benchmark_scenarios"][0] == f"skill-proof-{entry['id']}",
        "all_assigned_scenarios_exist": all(s in scenarios for s in entry["benchmark_scenarios"]),
        "human_skill_page_exists": skill_doc.is_file(),
    }
    source_artifacts = artifacts_by_skill.get(entry["id"], [])
    current_artifacts = [item for item in source_artifacts if item["source_commit"] == entry["commit_sha"]]
    historical_artifacts = [item for item in source_artifacts if item["source_commit"] != entry["commit_sha"]]
    passed = sum(1 for value in checks.values() if value)
    total = len(checks)
    failed = [name for name, value in checks.items() if not value]
    return {
        "skill_id": entry["id"],
        "name": entry["name"],
        "category": entry["category"],
        "subcategory": entry["subcategory"],
        "source_repo": entry["source_repo"],
        "source_path": entry["source_path"],
        "mirrored_path": entry["mirrored_path"],
        "agent_ready_path": entry["agent_ready_path"],
        "runtime_artifacts_recorded": len(current_artifacts),
        "runtime_artifact_paths": [item["artifact_path"] for item in current_artifacts],
        "historical_runtime_artifacts_recorded": len(historical_artifacts),
        "historical_runtime_artifact_paths": [item["artifact_path"] for item in historical_artifacts],
        "static_checks_passed": passed,
        "static_checks_total": total,
        "static_score_percent": round((passed / total) * 100, 2),
        "checks": checks,
        "failed_checks": failed,
        "quality_fix_point_count": len(entry.get("improvement_notes", [])),
        "quality_fix_points": entry.get("improvement_notes", []),
    }


# --------------------------------------------------------------------------- #
# rendering
# --------------------------------------------------------------------------- #


def _cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _evidence_kind(artifact: dict[str, Any]) -> str:
    """Identify the known deterministic readiness runner without inferring other runners' behavior."""
    runner = artifact.get("runner")
    if (
        isinstance(runner, dict)
        and runner.get("tool") == "tools/create_independent_runtime_batch.py"
        and runner.get("model_or_runtime") == "local-deterministic-runtime-readiness-runner"
    ):
        return "Package readiness"
    return "Other; inspect artifact"


def render_results(results: dict[str, Any]) -> str:
    categories = {item["category"] for item in results["skills"]}
    workflows = {scenario for category in categories for scenario in build_catalog.scenario_ids(category)}
    assigned = {track["id"]: track["assigned_scenarios"] for track in results["tracks"]}
    proofs = assigned.pop("source-skill-repository")
    readiness = [item for item in results["runtime_artifacts"] if _evidence_kind(item) == "Package readiness"]
    lines = [
        "# Benchmark Results",
        "",
        "This page reports catalog checks and recorded artifacts, not a demonstrated coding-agent advantage. "
        "The static checks measure packaging and catalog structure; their percentage is not a skill-quality score. "
        "Independent artifacts are admitted by `tools/check_benchmark_artifact.py`, but their type and "
        "actual execution must still be inspected. Source-proof artifacts are provenance checks.",
        "",
        "The deterministic package-readiness runner checks package structure and records a dataset URL or repository tree snapshot; "
        "it does not execute the assigned scenario, run SWE-bench tasks, or compare coding agents. "
        "Track names and assigned scenarios are references, not benchmark-suite scores. "
        "Evidence labels reflect recorded runner metadata, not proof of authenticity. "
        "Other artifacts are unclassified here and require inspection before making an efficacy claim.",
        "",
        "## Summary",
        "",
        f"- Skills checked: `{results['summary']['skill_count']}`",
        f"- Static packaging checks passed: `{results['summary']['static_checks_passed']}` / `{results['summary']['static_checks_total']}`",
        f"- Average packaging-check completion: `{results['summary']['average_static_score_percent']}`%",
        f"- Independent artifacts recorded: `{results['summary']['runtime_artifacts_recorded']}`",
        f"- Independent artifacts reporting a pass: `{results['summary']['runtime_artifacts_passed']}`",
        f"- Independent artifacts reporting a failure: `{results['summary']['runtime_artifacts_failed']}`",
        f"- Known deterministic package-readiness artifacts: `{len(readiness)}`",
        f"- Other independent artifacts requiring inspection: `{len(results['runtime_artifacts']) - len(readiness)}`",
        f"- Independent artifacts attached to retired skill identifiers: `{len(results['retired_skill_runtime_artifacts'])}`",
        "- Per-skill artifact counts below apply only to the current source commit; historical artifacts remain in the evidence table.",
        f"- Source-proof provenance artifacts recorded: `{results['summary']['provenance_artifacts_recorded']}`",
        "",
        "## Assigned Tracks",
        "",
        f"The catalog assigns {len(workflows)} distinct workflow templates across {len(categories)} categories. "
        f"Reusing those templates produces {sum(assigned.values()):,} skill assignments. "
        f"The {proofs:,} source proofs check provenance separately.",
        "",
        "An assignment links a skill to a possible task. The workflow schema checks the shape of the result. "
        "To measure success, freeze a specific input, run an independent grader on the complete output "
        "and compare matched attempts with and without the skill.",
        "",
        "| Track | Skill assignments | Independent artifacts |",
        "|---|---:|---:|",
    ]
    for track in results["tracks"]:
        lines.append(f"| `{track['id']}` | {track['assigned_scenarios']} | {track['runtime_artifacts_recorded']} |")
    lines.extend(
        [
            "",
            "## Skill Packaging Checks",
            "",
            "| Skill | Category | Packaging checks | Completion % | Current-source artifacts | Review prompts | Failed checks |",
            "|---|---|---:|---:|---:|---:|---|",
        ]
    )
    for item in results["skills"]:
        failed = ", ".join(item["failed_checks"]) if item["failed_checks"] else "none"
        checks = f"{item['static_checks_passed']}/{item['static_checks_total']}"
        lines.append(
            f"| `{item['skill_id']}` | {_cell(item['category'])} | {checks} | {item['static_score_percent']} | "
            f"{item['runtime_artifacts_recorded']} | {item['quality_fix_point_count']} | {_cell(failed)} |"
        )
    lines.extend(
        [
            "",
            "## Independent Artifacts",
            "",
            "| Artifact | Skill | Assigned scenario | Evidence type | Verdict | Recorded score | Runner |",
            "|---|---|---|---|---|---:|---|",
        ]
    )
    if results["runtime_artifacts"]:
        for artifact in results["runtime_artifacts"]:
            runner = artifact.get("runner")
            runner = runner if isinstance(runner, dict) else {}
            verdict = artifact.get("benchmark_verdict") or "recorded"
            score = artifact.get("score_percent")
            score_text = "n/a" if score is None else str(score)
            lines.append(
                f"| `{artifact['artifact_path']}` | `{artifact['skill_id']}` | `{artifact['scenario_id']}` | "
                f"{_evidence_kind(artifact)} | `{verdict}` | {score_text} | {_cell(runner.get('tool', 'unknown'))} |"
            )
    else:
        lines.append("| none | none | none | none | none | n/a | none |")
    lines.extend(
        [
            "",
            "## Source-Proof Provenance Artifacts",
            "",
            "| Artifact | Skill | Scenario | Runner |",
            "|---|---|---|---|",
        ]
    )
    if results["provenance_artifacts"]:
        for artifact in results["provenance_artifacts"]:
            runner = artifact.get("runner", {})
            lines.append(
                f"| `{artifact['artifact_path']}` | `{artifact['skill_id']}` | `{artifact['scenario_id']}` | "
                f"{_cell(runner.get('tool', 'unknown'))} |"
            )
    else:
        lines.append("| none | none | none | none |")
    return "\n".join(lines) + "\n"


def render_quality_findings(results: dict[str, Any]) -> str:
    lines = [
        "# Catalog Review Prompts",
        "",
        "This table lists packaging-check completion and automatically generated review prompts. "
        "The percentage does not measure skill quality, and prompts are not independently verified findings. "
        "Consult the improvement ledger and linked research for reviewed evidence.",
        "",
        "| Skill | Category | Packaging completion % | Failed checks | Review prompts |",
        "|---|---|---:|---|---|",
    ]
    for item in results["skills"]:
        failed = ", ".join(item["failed_checks"]) if item["failed_checks"] else "none"
        fix_points = "; ".join(item["quality_fix_points"]) if item["quality_fix_points"] else "none"
        lines.append(
            f"| `{item['skill_id']}` | {_cell(item['category'])} | {item['static_score_percent']} | "
            f"{_cell(failed)} | {_cell(fix_points)} |"
        )
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- #
# core run
# --------------------------------------------------------------------------- #


class InvalidRegistry(ValueError):
    """The scenario definitions or assignments differ from the catalog contract."""


def run(*, verbose: bool = False) -> dict[str, Any]:
    try:
        catalog = check_benchmark_artifact.load_json(ROOT / "data" / "skills_catalog.json")
        scenario_items = check_benchmark_artifact.load_json(ROOT / "data" / "benchmark_scenarios.json")
        assignments = check_benchmark_artifact.load_json(ROOT / "data" / "benchmark_assignments.json")
        tracks = check_benchmark_artifact.load_json(ROOT / "data" / "benchmark_tracks.json")
    except (OSError, ValueError, RecursionError) as exc:
        raise InvalidRegistry(str(exc)) from exc
    report = validate_catalog.Report()
    catalog_by_id, scenarios = validate_catalog.validate_benchmark_registry(
        report, catalog, tracks, scenario_items, assignments
    )
    if report.errors:
        raise InvalidRegistry("\n".join(report.errors))
    if verbose:
        log_progress(f"[static-benchmarks] catalog size: {len(catalog)}")
    artifacts, artifacts_by_track = _read_artifacts(
        check_benchmark_artifact.BenchmarkRegistry(catalog_by_id, scenarios)
    )
    runtime_artifacts = [row for row in artifacts if row["artifact_kind"] == "independent_benchmark"]
    provenance_artifacts = [row for row in artifacts if row["artifact_kind"] == "provenance_check"]
    if verbose:
        log_progress(
            f"[static-benchmarks] runtime artifacts: {len(runtime_artifacts)}, "
            f"provenance artifacts: {len(provenance_artifacts)}"
        )
    runtime_passed = sum(1 for a in runtime_artifacts if a.get("benchmark_verdict") == "passed")
    runtime_failed = sum(1 for a in runtime_artifacts if a.get("benchmark_verdict") == "failed")

    artifacts_by_skill: dict[str, list[dict[str, Any]]] = {}
    for artifact in runtime_artifacts:
        artifacts_by_skill.setdefault(artifact["skill_id"], []).append(artifact)

    iterator = progress_iter(catalog, label="static-checks") if verbose else catalog
    skill_results = [_check_entry(entry, scenarios, artifacts_by_skill) for entry in iterator]

    total_checks = sum(item["static_checks_total"] for item in skill_results)
    passed_checks = sum(item["static_checks_passed"] for item in skill_results)

    assigned_by_track = {track["id"]: 0 for track in tracks}
    for scenario_ids in [item["scenario_ids"] for item in assignments]:
        for scenario_id in scenario_ids:
            track_id = scenarios[scenario_id]["dataset_track_id"]
            assigned_by_track[track_id] += 1

    track_results = [
        {
            "id": track["id"],
            "title": track["title"],
            "assigned_scenarios": assigned_by_track[track["id"]],
            "runtime_artifacts_recorded": artifacts_by_track.get(track["id"], 0),
        }
        for track in tracks
    ]
    return {
        "benchmark_result_version": 1,
        "generated_on": build_catalog.BUILD_DATE,
        "summary": {
            "skill_count": len(skill_results),
            "static_checks_passed": passed_checks,
            "static_checks_total": total_checks,
            "average_static_score_percent": round(
                sum(item["static_score_percent"] for item in skill_results) / len(skill_results), 2
            ),
            "runtime_artifacts_recorded": len(runtime_artifacts),
            "runtime_artifacts_passed": runtime_passed,
            "runtime_artifacts_failed": runtime_failed,
            "provenance_artifacts_recorded": len(provenance_artifacts),
            "quality_fix_points": sum(item["quality_fix_point_count"] for item in skill_results),
        },
        "tracks": track_results,
        "runtime_artifacts": runtime_artifacts,
        "retired_skill_runtime_artifacts": [
            item for item in runtime_artifacts if item["skill_id"] not in catalog_by_id
        ],
        "provenance_artifacts": provenance_artifacts,
        "skills": skill_results,
    }


# --------------------------------------------------------------------------- #
# outputs
# --------------------------------------------------------------------------- #


def _write_all(results: dict[str, Any]) -> None:
    write_json_canonical(DATA_PATH, results)
    write_text(RESULTS_DOC, render_results(results))
    write_text(QUALITY_DOC, render_quality_findings(results))


def _check_all(results: dict[str, Any]) -> int:
    committed = load_json(DATA_PATH)
    rendered_results = render_results(results)
    rendered_quality = render_quality_findings(results)
    with RESULTS_DOC.open(encoding="utf-8", newline="") as stream:
        committed_results_doc = stream.read()
    with QUALITY_DOC.open(encoding="utf-8", newline="") as stream:
        committed_quality_doc = stream.read()

    reports = [
        describe_data_drift("data/static_benchmark_results.json", committed, results),
        describe_text_drift("docs/benchmark-results.md", committed_results_doc, rendered_results),
        describe_text_drift("docs/skill-quality-findings.md", committed_quality_doc, rendered_quality),
    ]
    stale = [r for r in reports if r.is_stale]
    if not stale:
        print("Static benchmark outputs are current.")
        return 0
    for report in stale:
        sys.stderr.write(report.render() + "\n")
    sys.stderr.write(
        "Stale static benchmark outputs detected. Inputs drifted from the committed snapshot;"
        " run `tools/run_static_benchmarks.py` after confirming the drift is legitimate.\n"
    )
    return 1


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def build_parser() -> argparse.ArgumentParser:
    """Create the static reporting command parser."""
    parser = argparse.ArgumentParser(
        description="Validate benchmark assignments and report package checks and recorded evidence.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Do not write files; emit a compact drift report and exit 1 if outputs are stale.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Log per-phase progress on stderr. Stdout remains machine-consumable.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run local static checks and compare or write the result tables.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments, with None using the process arguments.

    Returns
    -------
    int
        Zero after writing results or confirming freshness, or one when the
        read-only check detects drift.
    """
    args = build_parser().parse_args(argv)
    try:
        results = run(verbose=args.verbose)
    except InvalidRegistry as error:
        print(f"Invalid benchmark registry\n{error}", file=sys.stderr)
        return 1
    if args.check:
        return _check_all(results)
    _write_all(results)
    print(
        f"Static benchmarks: {results['summary']['static_checks_passed']}/"
        f"{results['summary']['static_checks_total']} checks across {results['summary']['skill_count']} skills."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
