#!/usr/bin/env python3
"""Validate the generated AI skills catalog and its cross-references.

Invariants checked:

* catalog / manifest / agent-ready / source-lock / static snapshot stay in
  lockstep (set equality of IDs; per-field equality for entries that appear in
  multiple places);
* mirrored SKILL.md files and their directory trees hash to the values stored
  in the catalog (both digests come from ``build_catalog.skill_tree_hashes``);
* README statistics / required links / absence of overclaim phrases;
* legacy "priority" / "requested" wording removed from catalog + tree;
* vulnerable package-lock minimums respected in mirrored node_modules entries;
* assignment and scenario coverage for candidate skills.

Validation collects cross-reference and source findings in catalog order.
Add ``--json`` for the machine-readable report.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import build_catalog  # noqa: E402
from _lib_b import dependency_graphs  # noqa: E402
from _lib_b import source_lock as lock_format  # noqa: E402
from _source_admission import require_admitted_source  # noqa: E402
from _source_history import historical_entries  # noqa: E402
from report_local_markdown_link_failures import extract_local_links  # noqa: E402

MIN_CATALOG = 200
HEX64 = re.compile(r"[0-9a-f]{64}")
SHA1_40 = re.compile(r"[0-9a-f]{40}")
PACKAGE_LOCK_MINIMUMS = {
    "node_modules/brace-expansion": (2, 0, 3),
    "node_modules/protobufjs": (7, 5, 5),
}
REQUIRED_REPOS = {
    "strmt7/simple_ai_bitcoin_trading_binance",
    "strmt7/ome-zarr-C",
    "strmt7/project_air_defense",
    "ZMB-UZH/omero-docker-extended",
    "Varnan-Tech/opendirectory",
    "supermemoryai/skills",
    "hardikpandya/stop-slop",
}
# Direct-source repo references that MUST NOT appear in the README (privacy / scope policy).
README_FORBIDDEN_SOURCES = {
    "strmt7/simple_ai_bitcoin_trading_binance",
    "strmt7/ome-zarr-C",
    "strmt7/project_air_defense",
    "ZMB-UZH/omero-docker-extended",
}
README_OVERCLAIM_PHRASES = ("bug-free", "error-free", "guaranteed", "best skills", "fully proven")
DELEGATION_FORBIDDEN_PHRASES = ("subagent", "parallel agent", "multi-agent orchestration")


@dataclass
class Report:
    """Track catalog counts and validation diagnostics."""

    errors: list[str] = field(default_factory=list)
    catalog_entries: int = 0
    tracks: int = 0
    scenarios: int = 0

    def require(self, condition: bool, message: str) -> None:
        """Record the diagnostic when the condition is false.

        Parameters
        ----------
        condition : bool
            Result of the validation condition.
        message : str
            Diagnostic to append when the condition fails.
        """
        if not condition:
            self.errors.append(message)

    def fail(self, message: str) -> None:
        """Append a validation diagnostic.

        Parameters
        ----------
        message : str
            Diagnostic to record in observation order.
        """
        self.errors.append(message)

    def ok(self) -> bool:
        """Report whether validation succeeded.

        Returns
        -------
        bool
            True when no diagnostics have been recorded.
        """
        return not self.errors


def load(path: str | Path) -> Any:
    """Read and decode a UTF-8 JSON input.

    Parameters
    ----------
    path : str or Path
        Absolute input path or a path relative to the collection checkout.

    Returns
    -------
    Any
        Decoded JSON value.

    Raises
    ------
    OSError
        If the input cannot be read.
    UnicodeDecodeError
        If the input is not UTF-8.
    json.JSONDecodeError
        If the decoded input is not valid JSON.
    """
    return build_catalog.read_catalog_json(ROOT / path)


def _index_rows(report: Report, items: Any, key: str, label: str) -> dict[str, dict[str, Any]]:
    """Index valid text identities while collecting malformed and duplicate rows.

    Parameters
    ----------
    report : Report
        Diagnostic collector.
    items : Any
        Decoded list of records.
    key, label : str
        Identity field and diagnostic label.

    Returns
    -------
    dict[str, dict[str, Any]]
        First record for each distinct nonblank identity, in input order.
    """
    if not isinstance(items, list):
        report.fail(f"{label} must contain a list of records")
        return {}
    rows: dict[str, dict[str, Any]] = {}
    for number, item in enumerate(items, 1):
        identity = item.get(key) if isinstance(item, dict) else None
        if not isinstance(identity, str) or not identity.strip():
            report.fail(f"{label} row {number} requires a nonempty {key}")
        elif identity in rows:
            report.fail(f"duplicate {label} id {identity}")
        else:
            rows[identity] = item
    return rows


def _compare_membership(report: Report, observed: set[str], expected: set[str], label: str) -> None:
    """Record missing and unexpected identities in deterministic order."""
    for identity in sorted(expected - observed):
        report.fail(f"{label} is missing {identity}")
    for identity in sorted(observed - expected):
        report.fail(f"{label} contains unexpected {identity}")


def _required_text_fields(report: Report, row: dict[str, Any], fields: tuple[str, ...], label: str) -> bool:
    """Report required fields that are missing, nontext, or blank.

    Parameters
    ----------
    report : Report
        Diagnostic collector.
    row : dict[str, Any]
        Decoded record.
    fields : tuple[str, ...]
        Required text field names in diagnostic order.
    label : str
        Record label used in diagnostics.

    Returns
    -------
    bool
        True when each required field contains nonblank text.
    """
    missing = [name for name in fields if not isinstance(row.get(name), str) or not row[name].strip()]
    for name in missing:
        report.fail(f"{label} requires nonempty text in {name}")
    return not missing


CATALOG_TEXT_FIELDS = (
    "subcategory",
    "install_name",
    "mirrored_path",
    "agent_ready_path",
    "source_repo",
    "source_path",
    "immutable_source_url",
    "commit_sha",
    "skill_file_sha256",
    "skill_dir_sha256",
    "source_group",
    "name",
    "description",
    "category",
    "source_url",
    "source_tier",
    "selected_ref",
    "selection_policy",
)


def _version_tuple(version: Any) -> tuple[int, ...]:
    return tuple(int(part) for part in str(version).split(".")[:3] if part.isdigit())


def validate_readme(report: Report, readme: str, catalog: list[dict[str, Any]], scenario_count: int) -> None:
    """Check the snapshot and the public catalog and evidence routes.

    Parameters
    ----------
    report : Report
        Report that receives README inconsistencies.
    readme : str
        Source of the root README.
    catalog : list[dict[str, Any]]
        Current catalog entries used to calculate snapshot values.
    scenario_count : int
        Number of current benchmark scenario templates.

    Returns
    -------
    None
        Appends snapshot and public-link diagnostics to the report.
    """
    headings = list(re.finditer(r"^\| Collection snapshot \| Count \|\n", readme, flags=re.MULTILINE))
    report.require(len(headings) <= 1, "README contains multiple collection snapshot headings")
    table = readme[headings[0].end() :] if headings else ""
    snapshot = table.split("\n\n", 1)[0]
    rows = re.findall(r"^\| ([^|\n]+?) \| ([^|\n]*?) \|$", snapshot, flags=re.MULTILINE)
    reported = dict(rows)
    row_counts: dict[str, int] = {}
    for label, _ in rows:
        row_counts[label] = row_counts.get(label, 0) + 1
    expected = {
        "Source-backed skills, mirrors and compact entrypoints": f"{len(catalog)} each",
        "Skill categories": str(
            len({entry["category"] for entry in catalog if isinstance(entry.get("category"), str)})
        ),
        "Selected repository entries": str(sum(1 for entry in catalog if entry.get("selected_subset"))),
        "Scenario templates": str(scenario_count),
        "Minimum scenarios per covered skill": str(build_catalog.MIN_SCENARIOS),
    }
    for label, count in expected.items():
        report.require(row_counts.get(label, 0) <= 1, f"README {label} is duplicated")
        report.require(reported.get(label) == count, f"README {label} is stale")

    report.require("Early alpha" in readme, "README missing early alpha note")
    report.require(
        "priority entries from requested repositories" not in readme, "README uses requested repositories wording"
    )
    direct = {(ROOT / path).resolve() for path in extract_local_links(readme)}
    report.require(ROOT / "docs/selected-skills.md" in direct, "README missing selected skills link")
    guide = ROOT / "docs/README.md"
    reachable = direct
    if guide in direct and guide.is_file():
        reachable = direct | {
            (guide.parent / path).resolve() for path in extract_local_links(guide.read_text(encoding="utf-8"))
        }
    report.require(ROOT / "docs/skill-risk-findings.md" in reachable, "README missing skill risk link")
    report.require(ROOT / "docs/immutable-audit-model.md" in reachable, "README missing immutable audit model link")


def _check_assignment(report: Report, entry: dict[str, Any], row: dict[str, Any]) -> list[str]:
    """Count only distinct workflow templates belonging to this category."""
    identity = entry["id"]
    assigned = row.get("scenario_ids")
    if not isinstance(assigned, list) or any(not isinstance(value, str) or not value.strip() for value in assigned):
        report.fail(f"assignment {identity} requires a list of nonempty scenario IDs")
        return []
    report.require(entry.get("scenario_covered_candidate") is True, f"{identity} invalid scenario_covered_candidate")
    report.require(assigned == entry.get("benchmark_scenarios"), f"{identity} assignment does not match catalog")
    report.require(len(set(assigned)) == len(assigned), f"{identity} repeats a benchmark scenario")
    proof = f"skill-proof-{identity}"
    report.require(assigned[:1] == [proof], f"{identity} missing source-grounded first scenario")
    category = entry.get("category")
    if not isinstance(category, str) or category not in build_catalog.SCENARIO_TRACKS:
        report.fail(f"{identity} has no declared workflow tracks")
        return assigned
    workflows = build_catalog.scenario_ids(category)
    report.require(
        len(set(assigned[1:]).intersection(workflows)) >= build_catalog.MIN_SCENARIOS,
        f"{identity} has insufficient distinct scenarios",
    )
    report.require(assigned[1:] == workflows, f"{identity} workflow assignments differ from the category templates")
    return assigned


def _different_fields(expected: dict[str, Any], observed: dict[str, Any]) -> set[str]:
    """Compare JSON values without treating true, 1 and 1.0 as interchangeable."""
    fields = expected.keys() ^ observed.keys()
    fields.update(
        key
        for key in expected.keys() & observed.keys()
        if json.dumps(expected[key], sort_keys=True) != json.dumps(observed[key], sort_keys=True)
    )
    return fields


def _check_manifests(
    report: Report,
    catalog: list[dict[str, Any]],
    mirrors: dict[str, dict[str, Any]],
    selected: dict[str, dict[str, Any]],
    ready: dict[str, dict[str, Any]],
) -> None:
    """Check all three views against the complete catalog, including conflicts outside the selection."""
    ids = [row["id"] for row in catalog]
    subset = [row["id"] for row in catalog if row.get("selected_subset") is True]
    for label, rows, expected_ids in (
        ("included skills manifest", mirrors, ids),
        ("selected manifest", selected, subset),
        ("agent-ready manifest", ready, ids),
    ):
        if rows.keys() != set(expected_ids):
            _compare_membership(report, set(rows), set(expected_ids), label)
        elif list(rows) != expected_ids:
            report.fail(f"{label} order differs from catalog")

    # Malformed names get their own catalog errors. Still check independent rows.
    named = [row for row in catalog if isinstance(row.get("name"), str) and row["name"].strip()]
    conflicts = build_catalog.name_conflict_groups(named)
    for entry in named:
        identity = entry["id"]
        conflict = conflicts[identity]
        try:
            expected = (
                ("skills", mirrors, build_catalog.mirror_manifest_entry(entry, conflict)),
                ("selected", selected, build_catalog.skill_manifest_entry(entry, conflict)),
                ("agent-ready", ready, build_catalog.agent_ready_manifest_entry(entry)),
            )
        except KeyError as exc:
            report.fail(f"catalog {identity} missing manifest input {exc.args[0]}")
            continue
        for label, rows, template in expected:
            if identity in rows:
                for key in sorted(_different_fields(template, rows[identity])):
                    report.fail(f"{identity} {label} manifest {key} mismatch")


def _check_definitions(
    report: Report,
    catalog: list[dict[str, Any]],
    scenarios: dict[str, dict[str, Any]],
    tracks: dict[str, dict[str, Any]],
) -> None:
    """Check each definition once, including provenance selectors and nested grading fields."""
    required = ("category", "name", "immutable_source_url", "source_repo", "source_path", "commit_sha")
    complete = [row for row in catalog if _required_text_fields(report, row, required, f"scenario source {row['id']}")]
    expected = _index_rows(report, build_catalog.build_scenarios(complete), "id", "generated scenario")
    _compare_membership(report, set(scenarios), set(expected), "scenario registry")
    evaluators: set[str] = set()
    for identity, template in expected.items():
        report.require(template["dataset_track_id"] in tracks, f"{identity} unknown track")
        report.require(template["real_data_or_workflow"] is True, f"{identity} not real-data/workflow")
        for key in ("expected_output_schema", "environment_requirements", "input_selector", "dataset_snapshot_policy"):
            report.require(bool(template.get(key)), f"{identity} missing {key}")
        evaluators.add(template["evaluator_path"])
        if identity not in scenarios:
            continue
        observed = scenarios[identity]
        fields = _different_fields(template, observed)
        if fields:
            report.fail(f"{identity} differs from generated scenario in {', '.join(sorted(fields))}")
    for path in sorted(evaluators):
        report.require((ROOT / path).is_file(), f"missing evaluator file {path}")


def validate_benchmark_registry(
    report: Report, catalog: Any, track_items: Any, scenario_items: Any, assignment_items: Any
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Validate the shared registry before catalog inspection or static reporting."""
    catalog_by_id = _index_rows(report, catalog, "id", "catalog")
    tracks = _index_rows(report, track_items, "id", "track")
    scenarios = _index_rows(report, scenario_items, "id", "scenario")
    assignments = _index_rows(report, assignment_items, "skill_id", "assignment")
    report.catalog_entries = len(catalog_by_id)
    report.tracks = len(tracks)
    report.scenarios = len(scenarios)
    report.require(len(catalog_by_id) >= MIN_CATALOG, f"catalog has {len(catalog_by_id)} entries")
    for identity in sorted(assignments.keys() - catalog_by_id.keys()):
        report.fail(f"assignment for unknown skill id {identity}")
    assigned: set[str] = set()
    for identity, entry in catalog_by_id.items():
        if identity not in assignments:
            report.fail(f"missing assignment for {identity}")
        else:
            assigned.update(_check_assignment(report, entry, assignments[identity]))
    for scenario_id in sorted(scenarios.keys() - assigned):
        report.fail(f"unassigned scenario {scenario_id}")
    for scenario_id in sorted(assigned - scenarios.keys()):
        report.fail(f"unknown scenario {scenario_id}")
    _check_definitions(report, list(catalog_by_id.values()), scenarios, tracks)
    expected_tracks = [
        {
            "id": t[0],
            "title": t[1],
            "url": t[2],
            "kind": "real dataset or repository workflow",
            "problem": t[3],
            "metrics": t[4],
        }
        for t in build_catalog.TRACKS
    ]
    report.require(track_items == expected_tracks, "benchmark_tracks.json is stale against build_catalog.TRACKS")
    return catalog_by_id, scenarios


def validate_catalog(report: Report) -> None:
    """Check catalog, manifest, source, and benchmark data together.

    Parameters
    ----------
    report : Report
        Report that receives the observed counts and validation diagnostics.

    Returns
    -------
    None
        Updates the report counts and appends diagnostics.

    Raises
    ------
    OSError
        If a required input cannot be read.
    UnicodeDecodeError
        If a required input cannot be decoded as UTF-8.
    json.JSONDecodeError
        If a required JSON document cannot be parsed.
    """
    catalog = load("data/skills_catalog.json")
    track_items = load("data/benchmark_tracks.json")
    scenario_items = load("data/benchmark_scenarios.json")
    assignment_items = load("data/benchmark_assignments.json")
    selected_manifest = load("included/selected/manifest.json")
    skills_manifest = load("included/skills/manifest.json")
    agent_ready_manifest = load("included/agent-ready/manifest.json")
    source_lock = load("data/source_lock.json")
    best_practice_sources = load("data/best_practice_sources.json")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    catalog_by_id, scenarios = validate_benchmark_registry(
        report, catalog, track_items, scenario_items, assignment_items
    )
    selected_by_id = _index_rows(report, selected_manifest, "id", "selected manifest")
    skills_manifest_by_id = _index_rows(report, skills_manifest, "id", "skills manifest")
    agent_ready_by_id = _index_rows(report, agent_ready_manifest, "id", "agent-ready manifest")

    catalog = list(catalog_by_id.values())
    missing_required = REQUIRED_REPOS - {
        entry["source_repo"] for entry in catalog if isinstance(entry.get("source_repo"), str)
    }
    report.require(not missing_required, f"missing required repos: {sorted(missing_required)}")

    validate_readme(report, readme, catalog, len(scenarios))
    report.require(not (ROOT / "docs" / "priority-skills.md").exists(), "legacy priority skills document still exists")
    report.require(not (ROOT / "included" / "priority").exists(), "legacy priority manifest directory still exists")
    for forbidden in README_FORBIDDEN_SOURCES:
        report.require(forbidden not in readme, f"README reveals direct source {forbidden}")

    report.require(
        best_practice_sources == build_catalog.BEST_PRACTICE_SOURCES,
        "best_practice_sources.json is stale against build_catalog.BEST_PRACTICE_SOURCES",
    )
    benchmarks_doc = (ROOT / "docs" / "benchmarks.md").read_text(encoding="utf-8")
    for _, _, url, _, _ in build_catalog.TRACKS:
        report.require(url in benchmarks_doc, f"benchmarks.md missing track URL {url}")

    _check_manifests(report, catalog, skills_manifest_by_id, selected_by_id, agent_ready_by_id)
    report.require(
        len(list((ROOT / "included" / "skills").rglob("SKILL.md"))) == len(catalog),
        "included skill SKILL.md count does not match catalog",
    )
    _check_entrypoints(report, catalog)
    install_names = [entry["install_name"] for entry in catalog if isinstance(entry.get("install_name"), str)]
    report.require(len(install_names) == len(set(install_names)), "duplicate catalog install_name")
    report.require(
        all(len(name) <= build_catalog.INSTALL_NAME_MAX_LENGTH for name in install_names),
        "catalog install_name value exceeds path policy",
    )

    declared_pins = build_catalog.source_pins(build_catalog.SOURCES)
    locked_skills = {}
    locked_refs = set()
    if not isinstance(source_lock, dict):
        report.fail("source lock must contain an object")
        source_lock = {}
    for error in lock_format.metadata_errors(source_lock):
        report.fail(f"source lock: {error}")
    try:
        historical_entries(ROOT)
    except (OSError, ValueError) as exc:
        report.require(False, f"source history: {exc}")
    sources = source_lock.get("sources")
    if not isinstance(sources, list):
        sources = []
    for number, source in enumerate(sources, 1):
        if not isinstance(source, dict):
            report.fail(f"source lock row {number} must contain an object")
            continue
        if not _required_text_fields(
            report, source, ("repo", "selected_ref", "commit_sha"), f"source lock row {number}"
        ):
            continue
        source_ref = (source["repo"], source["selected_ref"])
        report.require(source_ref not in locked_refs, f"duplicate source lock ref {source_ref}")
        locked_refs.add(source_ref)
        declared = declared_pins.get(source_ref, {})
        if "commit" in declared:
            report.require(
                source["commit_sha"] == declared["commit"],
                f"{source['repo']} source lock commit differs from the declared checkout",
            )
        upstream_repo = declared.get("upstream_repo") or source["repo"]
        if declared:
            report.require(
                source.get("local_dir") == declared["dir"],
                f"{source['repo']} source lock checkout directory differs from its declaration",
            )
        if source_lock.get("lock_version") == lock_format.LOCK_VERSION or upstream_repo != source["repo"]:
            report.require(
                source.get("origin_url") == lock_format.canonical_origin(upstream_repo),
                f"{source['repo']} canonical upstream origin differs from the declared checkout",
            )
        for skill_id, skill in _index_rows(report, source.get("skills"), "id", f"source lock {source['repo']}").items():
            if skill_id in locked_skills:
                report.fail(f"duplicate source lock skill {skill_id}")
            else:
                locked_skills[skill_id] = source | {"skill": skill, "upstream_repo": upstream_repo}
        try:
            require_admitted_source(ROOT, source["repo"], source["commit_sha"])
            build_catalog.validate_preserved_notice(ROOT, source.get("preserved_notice"), source["commit_sha"])
        except (OSError, ValueError) as error:
            report.require(False, f"{source.get('repo')}: {error}")
    for ref in sorted(locked_refs - declared_pins.keys()):
        report.fail(f"source lock contains undeclared ref {ref}")
    _compare_membership(report, set(locked_skills), set(catalog_by_id), "source lock")

    for lock_path in (ROOT / "included" / "skills").rglob("package-lock.json"):
        try:
            lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            report.fail(f"{lock_path} is not valid JSON")
            continue
        packages = lock_data.get("packages") if isinstance(lock_data, dict) else None
        if not isinstance(packages, dict):
            report.fail(f"{lock_path} missing package lock packages")
            continue
        for package_path, minimum in PACKAGE_LOCK_MINIMUMS.items():
            package_data = packages.get(package_path)
            if not isinstance(package_data, dict):
                continue
            observed = _version_tuple(package_data.get("version"))
            report.require(
                observed >= minimum,
                f"{lock_path} keeps vulnerable {package_path} version {package_data.get('version')}",
            )

    # Default to one worker. Preserve diagnostic order even when parallel I/O is requested.
    env_workers = os.environ.get("VALIDATE_CATALOG_MAX_WORKERS", "").strip()
    try:
        workers = int(env_workers) if env_workers.isdecimal() else 1
    except ValueError:
        workers = 1  # Integer conversion length limit.
    if workers <= 1:
        for entry in catalog:
            _validate_entry(report, entry, locked_skills)
    else:
        with ThreadPoolExecutor(max_workers=min(workers, 32)) as pool:
            for errors in pool.map(lambda e: _collect_entry_errors(e, locked_skills), catalog):
                report.errors.extend(errors)

    selected_install_names = []
    for identity, item in selected_by_id.items():
        if _required_text_fields(report, item, ("install_name",), f"selected manifest {identity}"):
            selected_install_names.append(item["install_name"])
        required = item.get("has_required_frontmatter")
        report.require(
            type(required) is bool and item.get("standalone_installable") is required,
            f"{identity} standalone_installable/frontmatter mismatch",
        )
        bulk_safe = required is True and item.get("name_conflict_group") is None
        report.require(
            "name_conflict_group" in item and item.get("bulk_install_safe") is bulk_safe,
            f"{identity} invalid bulk_install_safe",
        )
    report.require(len(selected_install_names) == len(set(selected_install_names)), "duplicate selected install_name")

    text = readme.lower()
    for phrase in README_OVERCLAIM_PHRASES:
        report.require(phrase not in text, f"README overclaim: {phrase}")


def _collect_entry_errors(
    entry: dict[str, Any],
    locked_skills: dict[str, Any],
) -> list[str]:
    """Run `_validate_entry` into a scratch Report and return just its errors.

    Thread-safe wrapper for the ThreadPoolExecutor dispatch: each worker gets
    its own Report so `list.append` is bounded to that worker's scope. The
    main thread then merges errors in catalog order.
    """
    local = Report()
    _validate_entry(local, entry, locked_skills)
    return local.errors


def _check_entrypoints(report: Report, catalog: list[dict[str, Any]]) -> None:
    """Check paths, aliases, policy and rendered bytes in a single traversal."""
    expected = {}
    aliases: set[str] = set()
    for entry in catalog:
        if not all(isinstance(entry.get(field), str) and entry[field].strip() for field in CATALOG_TEXT_FIELDS):
            continue  # The entry validator reports all malformed text fields.
        identity = entry["id"]
        try:
            path = build_catalog.skill_agent_ready_path(entry["category"], entry["subcategory"], entry["install_name"])
        except ValueError as error:
            report.fail(f"{identity} invalid agent-ready alias: {error}")
            continue
        alias = Path(path).parent.name
        report.require(alias not in aliases, f"{identity} duplicate agent-ready alias: {alias}")
        aliases.add(alias)
        if entry["agent_ready_path"] != path:
            report.fail(f"{identity} agent_ready_path differs from the canonical layout")
            continue
        scenarios = entry.get("benchmark_scenarios")
        if not isinstance(scenarios, list) or any(not isinstance(value, str) or not value for value in scenarios):
            report.fail(f"{identity} cannot render agent-ready entrypoint without valid scenario IDs")
            continue
        expected[path] = entry

    paths = sorted((ROOT / "included/agent-ready").rglob("SKILL.md"))
    report.require(len(paths) == len(catalog), "agent-ready SKILL.md count does not match catalog")
    for file in paths:
        relative = file.relative_to(ROOT).as_posix()
        record = expected.pop(relative, None)
        report.require(record is not None, f"unexpected agent-ready entrypoint: {relative}")
        try:
            actual = file.read_bytes()
            text = actual.decode("utf-8").lower()
        except (OSError, UnicodeDecodeError) as error:
            report.fail(f"{relative} cannot read agent-ready SKILL.md: {error}")
            continue
        for phrase in DELEGATION_FORBIDDEN_PHRASES:
            report.require(phrase not in text, f"{relative} recommends delegated AI work: {phrase}")
        if record is not None:
            try:
                rendered = build_catalog.render_agent_ready_skill(record, root=ROOT)
            except (OSError, ValueError) as error:
                report.fail(f"{relative} cannot render agent-ready SKILL.md: {error}")
                continue
            report.require(
                actual == rendered.encode("utf-8"),
                f"{record['id']} generated agent-ready SKILL.md differs from the canonical layout",
            )
    for missing, absent in expected.items():
        report.fail(f"{absent['id']} missing agent-ready SKILL.md: {missing}")


def _validate_entry(
    report: Report,
    entry: dict[str, Any],
    locked_skills: dict[str, Any],
) -> None:
    identity = entry["id"]
    if not _required_text_fields(report, entry, CATALOG_TEXT_FIELDS, f"catalog {identity}"):
        return
    report.require(isinstance(entry.get("selected_subset"), bool), f"{entry['id']} invalid selected_subset")
    report.require(not entry["source_tier"].startswith("priority"), f"{entry['id']} has legacy priority source_tier")
    report.require("requested" not in entry["source_tier"], f"{entry['id']} has requested source_tier wording")
    report.require(
        isinstance(entry.get("has_required_frontmatter"), bool), f"{entry['id']} invalid has_required_frontmatter"
    )
    report.require(entry["source_path"].endswith("SKILL.md"), f"{entry['id']} is not SKILL.md")
    report.require(SHA1_40.fullmatch(entry["commit_sha"]) is not None, f"{entry['id']} invalid commit_sha")
    report.require(HEX64.fullmatch(entry["skill_file_sha256"]) is not None, f"{entry['id']} invalid skill_file_sha256")
    report.require(HEX64.fullmatch(entry["skill_dir_sha256"]) is not None, f"{entry['id']} invalid skill_dir_sha256")
    report.require(
        entry["mirrored_path"]
        == build_catalog.skill_mirror_path(entry["category"], entry["subcategory"], entry["install_name"]),
        f"{entry['id']} mirrored_path/install_name mismatch",
    )
    report.require(
        Path(entry["mirrored_path"]).name == entry["install_name"],
        f"{entry['id']} mirrored_path leaf does not match install_name",
    )
    for path_key in ("install_name", "mirrored_path", "agent_ready_path", "source_path", "immutable_source_url"):
        report.require("..." not in entry[path_key], f"{entry['id']} {path_key} contains an elided path")
    locked = locked_skills.get(identity)
    if locked is not None:
        upstream = locked["upstream_repo"]
        expected_immutable = f"https://github.com/{upstream}/blob/{entry['commit_sha']}/{entry['source_path']}"
        report.require(
            entry["immutable_source_url"] == expected_immutable, f"{entry['id']} immutable_source_url mismatch"
        )
        if entry.get("latest_release_tag"):
            expected_source = f"https://github.com/{upstream}/blob/{entry['latest_release_tag']}/{entry['source_path']}"
            report.require(
                entry["selected_ref"] == entry["latest_release_tag"],
                f"{entry['id']} selected_ref does not match latest_release_tag",
            )
            report.require(entry["source_url"] == expected_source, f"{entry['id']} release source_url mismatch")
        else:
            report.require(
                entry["source_url"] == expected_immutable,
                f"{entry['id']} source_url should be commit-pinned without release tag",
            )
    report.require(
        entry.get("benchmark_status") == "artifact_gated",
        f"{entry['id']} benchmark_status must remain artifact-gated until validated runtime artifacts exist",
    )
    if locked is not None:
        report.require(locked["repo"] == entry["source_repo"], f"{entry['id']} source lock repo mismatch")
        report.require(locked["commit_sha"] == entry["commit_sha"], f"{entry['id']} source lock commit mismatch")
        report.require(locked["selected_ref"] == entry["selected_ref"], f"{entry['id']} source lock ref mismatch")
        report.require(
            locked["skill"].get("source_path") == entry["source_path"], f"{entry['id']} source lock path mismatch"
        )
        report.require(
            locked["skill"].get("install_name") == entry["install_name"],
            f"{entry['id']} source lock install_name mismatch",
        )
        report.require(
            locked["skill"].get("skill_file_sha256") == entry["skill_file_sha256"],
            f"{entry['id']} source lock file hash mismatch",
        )
        report.require(
            locked["skill"].get("skill_dir_sha256") == entry["skill_dir_sha256"],
            f"{entry['id']} source lock dir hash mismatch",
        )
    policy = entry.get("credential_policy_version", 1)
    valid_policy = type(policy) is int and policy in (1, 2, 3)
    report.require(valid_policy, f"{entry['id']} unknown credential neutralization policy")
    if locked is not None:
        record = locked["skill"]
        for field_name in ("credential_policy_version", "file_modes", "dependency_graph"):
            default = 1 if field_name == "credential_policy_version" else None
            report.require(
                json.dumps(record.get(field_name, default), sort_keys=True)
                == json.dumps(entry.get(field_name, default), sort_keys=True),
                f"{identity} source lock {field_name} mismatch",
            )
    mirror_path = ROOT / entry["mirrored_path"]
    report.require(mirror_path.is_dir(), f"{entry['id']} missing mirrored directory")
    report.require((mirror_path / "SKILL.md").is_file(), f"{entry['id']} mirrored directory missing SKILL.md")
    report.require(
        len(list(mirror_path.rglob("SKILL.md"))) == 1,
        f"{entry['id']} mirrored directory contains nested SKILL.md files",
    )
    if mirror_path.is_dir() and (mirror_path / "SKILL.md").is_file():
        try:
            dependency_graphs.validate_mirror(entry, mirror_path, root=ROOT)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            report.fail(f"{entry['id']} dependency graph validation failed: {exc}")
        try:
            tree_hash, resources = build_catalog.skill_tree_hashes(
                mirror_path, file_modes=entry.get("file_modes"), credential_policy=policy if valid_policy else 1
            )
        except (OSError, ValueError) as exc:
            report.fail(f"{identity} mirrored resource/mode validation failed: {exc}")
            return
        report.require(
            resources.get("SKILL.md") == entry["skill_file_sha256"], f"{identity} mirrored SKILL.md hash mismatch"
        )
        report.require(tree_hash == entry["skill_dir_sha256"], f"{identity} mirrored directory hash mismatch")


def build_parser() -> argparse.ArgumentParser:
    """Declare the catalog validation options.

    Returns
    -------
    argparse.ArgumentParser
        Parser for JSON output and the human-readable diagnostic limit.
    """
    parser = argparse.ArgumentParser(
        description="Validate the AI skills catalog and its cross-references.",
    )
    parser.add_argument("--json", action="store_true", help="Emit a machine-readable JSON summary instead of text.")
    parser.add_argument(
        "--max-errors",
        type=int,
        default=50,
        help="Cap the number of failure messages printed (human mode only; JSON mode prints all).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Validate current catalog inputs and print the requested report.

    Parameters
    ----------
    argv : list[str] or None
        CLI arguments, defaulting to the process arguments.

    Returns
    -------
    int
        Zero after successful validation or one when diagnostics were collected.

    Raises
    ------
    SystemExit
        If argument parsing exits on invalid usage or help.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.max_errors < 0:
        parser.error("--max-errors must be nonnegative")
    report = Report()
    try:
        validate_catalog(report)
    except FileNotFoundError as exc:
        report.fail(f"required input missing: {exc}")
    except OSError as exc:
        report.fail(f"required input unreadable: {exc}")
    except UnicodeDecodeError as exc:
        report.fail(f"invalid UTF-8 in required input: {exc}")
    except json.JSONDecodeError as exc:
        report.fail(f"invalid JSON in input: {exc}")

    if args.json:
        print(
            json.dumps(
                {
                    "ok": report.ok(),
                    "catalog_entries": report.catalog_entries,
                    "tracks": report.tracks,
                    "scenarios": report.scenarios,
                    "error_count": len(report.errors),
                    "errors": report.errors,
                },
                indent=2,
                sort_keys=True,
            )
        )
    else:
        if report.ok():
            print(
                f"OK: {report.catalog_entries} catalog entries, {report.tracks} dataset tracks, {report.scenarios} scenarios"
            )
        else:
            printable = report.errors[: args.max_errors]
            for message in printable:
                print(f"FAIL: {message}", file=sys.stderr)
            if len(report.errors) > args.max_errors:
                print(f"  ... {len(report.errors) - args.max_errors} more drift entries suppressed", file=sys.stderr)
            print(f"FAIL: {len(report.errors)} catalog validation errors", file=sys.stderr)
    return 0 if report.ok() else 1


if __name__ == "__main__":
    raise SystemExit(main())
