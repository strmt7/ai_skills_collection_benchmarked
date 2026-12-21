#!/usr/bin/env python3
"""Track every catalog skill without treating inventory as completed research."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
from contextlib import AbstractContextManager, nullcontext
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

from _catalog_publication import _writer_guard
from _lib_b.hashing import sha256_file
from _lib_b.io_utils import dumps_deterministic, read_json, write_json
from build_catalog import skill_tree_hashes

ROOT = Path(__file__).resolve().parents[1]
PHASES = ("research", "revision", "evaluation")
STATUSES = {"pending", "in_progress", "complete", "not_applicable"}


def review_directory(path: Path) -> Path:
    """Locate the per-skill directory beside a ledger.

    Parameters
    ----------
    path : Path
        Base ledger path.

    Returns
    -------
    Path
        Sibling path named from the ledger stem and the _reviews suffix.
    """
    return path.with_name(path.stem + "_reviews")


def read_reviews(directory: Path) -> dict[str, dict[str, Any]]:
    """Load and validate per-skill review records.

    Parameters
    ----------
    directory : Path
        Sibling directory containing per-skill review records.

    Returns
    -------
    dict[str, dict[str, Any]]
        Overlays indexed by filename stem. A missing directory yields an empty mapping.

    Raises
    ------
    ValueError
        If a review path, version, or record structure is invalid.
    """
    if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
        raise ValueError("Review records require a regular directory")
    if not directory.is_dir():
        return {}
    if directory.resolve().parent != directory.parent.resolve():
        raise ValueError("Review directory must stay beside its ledger")
    reviews = {}
    for path in sorted(directory.iterdir()):
        if path.suffix != ".json":
            continue
        if path.is_symlink() or not path.is_file() or path.resolve().parent != directory.resolve():
            raise ValueError(f"{path.name}: expected a regular review file")
        value = read_json(path)
        if (
            not isinstance(value, dict)
            or set(value) != {"schema_version", "source_signature", "base_phases_sha256", "phases"}
            or type(value["schema_version"]) is not int
            or value["schema_version"] != 1
            or not isinstance(value["source_signature"], dict)
            or not isinstance(value["base_phases_sha256"], str)
            or not re.fullmatch(r"[a-f0-9]{64}", value["base_phases_sha256"])
            or not isinstance(value["phases"], dict)
            or not value["phases"]
            or not set(value["phases"]).issubset(PHASES)
            or any(not isinstance(phase, dict) for phase in value["phases"].values())
        ):
            raise ValueError(f"{path.name}: invalid review record")
        reviews[path.stem] = value
    return reviews


def phase_digest(base: dict[str, Any]) -> str:
    """Bind all three phase records to a stable digest.

    Parameters
    ----------
    base : dict[str, Any]
        One skill's baseline research, revision and evaluation records.

    Returns
    -------
    str
        SHA-256 of those phase records in deterministic JSON.
    """
    baseline = dumps_deterministic({phase: base[phase] for phase in PHASES})
    return hashlib.sha256(baseline.encode("utf-8")).hexdigest()


def review_record(base: dict[str, Any], phases: dict[str, Any]) -> dict[str, Any]:
    """Create an overlay bound to its exact source and baseline phases.

    Parameters
    ----------
    base : dict[str, Any]
        Skill state with its source signature and all baseline phases.
    phases : dict[str, Any]
        Phase records replaced by the overlay.

    Returns
    -------
    dict[str, Any]
        Independent versioned review record containing the source signature,
        phase digest and copies of the replacements.
    """
    return {
        "schema_version": 1,
        "source_signature": copy.deepcopy(base["source_signature"]),
        "base_phases_sha256": phase_digest(base),
        "phases": copy.deepcopy(phases),
    }


def contains_review(state: Any, review: dict[str, Any]) -> bool:
    """Check whether a state already contains the supplied overlay.

    Parameters
    ----------
    state : Any
        Candidate active, superseded, or retired skill state.
    review : dict[str, Any]
        Validated per-skill review overlay.

    Returns
    -------
    bool
        Whether source identity and every supplied phase agree.
    """
    return (
        isinstance(state, dict)
        and state.get("source_signature") == review["source_signature"]
        and all(state.get(phase) == record for phase, record in review["phases"].items())
    )


def apply_reviews(base: dict[str, Any], reviews: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Build the effective ledger from baseline and review overlays.

    Parameters
    ----------
    base : dict[str, Any]
        Unmodified baseline ledger.
    reviews : dict[str, dict[str, Any]]
        Validated overlays keyed by skill ID.

    Returns
    -------
    dict[str, Any]
        Ledger with applicable active phases replaced. An empty overlay mapping returns the
        input.

    Raises
    ------
    ValueError
        If a review conflicts with changed baseline phases or matches no source state.
    """
    if not isinstance(base, dict):
        raise ValueError("ledger root must be an object")
    if not reviews:
        return base
    result = copy.deepcopy(base)
    skills, retired = result.get("skills", {}), result.get("retired_skills", {})
    history = result.get("superseded_reviews", [])
    if not isinstance(skills, dict) or not isinstance(retired, dict) or not isinstance(history, list):
        raise ValueError("Invalid ledger skill or review history records")
    for skill_id, review in reviews.items():
        state = skills.get(skill_id)
        if isinstance(state, dict) and state.get("source_signature") == review["source_signature"]:
            if not contains_review(state, review) and phase_digest(state) != review["base_phases_sha256"]:
                raise ValueError(f"{skill_id}: review would replace changed baseline phases")
            state.update(copy.deepcopy(review["phases"]))
            continue
        archived = [retired.get(skill_id)]
        archived.extend(
            item.get("review") for item in history if isinstance(item, dict) and item.get("skill_id") == skill_id
        )
        if not any(contains_review(state, review) for state in archived):
            raise ValueError(f"{skill_id}: review does not match an active or archived source")
    return result


def read_ledger(path: Path) -> dict[str, Any]:
    """Load the effective ledger for an exact base path.

    Parameters
    ----------
    path : Path
        Base ledger JSON path.

    Returns
    -------
    dict[str, Any]
        Baseline ledger with its sibling review records applied.
    """
    return apply_reviews(read_json(path), read_reviews(review_directory(path)))


def without_active_reviews(
    updated: dict[str, Any], base: dict[str, Any], reviews: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """Project a synchronized ledger back to its persisted baseline.

    Parameters
    ----------
    updated : dict[str, Any]
        Synchronized effective ledger.
    base : dict[str, Any]
        Unmodified baseline ledger.
    reviews : dict[str, dict[str, Any]]
        Validated overlays keyed by skill ID.

    Returns
    -------
    dict[str, Any]
        Ledger with active overlay phases restored to baseline. Retired and superseded states
        remain.
    """
    if not reviews:
        return updated
    projected = copy.deepcopy(updated)
    for skill_id, review in reviews.items():
        state = projected["skills"].get(skill_id)
        prior = base["skills"].get(skill_id)
        if contains_review(state, review) and prior and prior["source_signature"] == review["source_signature"]:
            for phase in review["phases"]:
                state[phase] = prior[phase]
    return projected


def write_review_inventories(
    directory: Path,
    base: dict[str, Any],
    previous: dict[str, Any],
    updated: dict[str, Any],
    reviews: dict[str, dict[str, Any]],
) -> None:
    """Write changed resource inventories as individual overlays.

    Parameters
    ----------
    directory : Path
        Sibling directory containing per-skill review records.
    base : dict[str, Any]
        Unmodified baseline ledger.
    previous : dict[str, Any]
        Effective ledger before inventory.
    updated : dict[str, Any]
        Effective ledger after inventory.
    reviews : dict[str, dict[str, Any]]
        Validated overlays keyed by skill ID.

    Raises
    ------
    ValueError
        If a changed skill ID cannot name a review record.
    """
    pending = {}
    for skill_id, state in updated["skills"].items():
        if state["research"] == previous["skills"][skill_id]["research"]:
            continue
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", skill_id):
            raise ValueError(f"{skill_id}: skill ID cannot name a review file")
        review = reviews.get(skill_id)
        phases = review["phases"] if review and review["source_signature"] == state["source_signature"] else {}
        pending[directory / (skill_id + ".json")] = review_record(
            base["skills"][skill_id], {**phases, "research": state["research"]}
        )
    for path, value in pending.items():
        write_json(path, value)


def synchronize(catalog: list[dict[str, Any]], previous: dict[str, Any]) -> dict[str, Any]:
    """Reconcile an effective ledger with the catalog's current source signatures.

    Parameters
    ----------
    catalog : list[dict[str, Any]]
        Catalog entries with unique IDs and source signatures.
    previous : dict[str, Any]
        Existing ledger, including any retired and superseded work.

    Returns
    -------
    dict[str, Any]
        Synchronized ledger with changed sources reset and previous studies retained.

    Raises
    ------
    ValueError
        If IDs are duplicated or the ledger state has an invalid shape.
    """
    if not isinstance(previous, dict):
        raise ValueError("ledger root must be an object")
    ids = [entry["id"] for entry in catalog]
    if len(ids) != len(set(ids)):
        raise ValueError("catalog has duplicate skill IDs")
    old, retired = previous.get("skills", {}), previous.get("retired_skills", {})
    if not isinstance(old, dict) or not isinstance(retired, dict):
        raise ValueError("skills and retired_skills must be ID-indexed objects")
    if old.keys() & retired.keys():
        raise ValueError("active and retired skill IDs must be disjoint")
    result = copy.deepcopy(
        {name: value for name, value in previous.items() if name not in {"skills", "retired_skills"}}
    )
    result.setdefault("ledger_version", 1)
    retired = copy.deepcopy(retired)
    result["retired_skills"] = retired
    if not isinstance(result.get("superseded_reviews", []), list):
        raise ValueError("superseded_reviews must be a list")
    skills = {}
    for entry in sorted(catalog, key=lambda item: item["id"]):
        skill_id = entry["id"]
        state = copy.deepcopy(old[skill_id] if skill_id in old else retired.pop(skill_id, {}))
        if not isinstance(state, dict):
            raise ValueError(f"{skill_id}: review state must be an object")
        signature = {key: entry[key] for key in ("commit_sha", "skill_dir_sha256", "skill_file_sha256")}
        if state.get("source_signature") != signature:
            if state:
                result.setdefault("superseded_reviews", []).append({"skill_id": skill_id, "review": state})
            state = {phase: {"status": "pending", "evidence": []} for phase in PHASES}
        state.update(
            category=entry["category"],
            source_repo=entry["source_repo"],
            source_signature=signature,
            mirrored_path=entry["mirrored_path"],
        )
        skills[skill_id] = state
    retired.update({key: copy.deepcopy(value) for key, value in old.items() if key not in skills})
    result["skills"] = skills
    return result


def validate(ledger: dict[str, Any], root: Path, *, file_modes: dict[str, dict[str, str]] | None = None) -> list[str]:
    """Validate current phase, evidence, resource and time-gate records.

    Parameters
    ----------
    ledger : dict[str, Any]
        Effective, source-bound ledger.
    root : Path
        Collection root for mirror and evidence paths.
    file_modes : dict[str, dict[str, str]] or None
        Optional Git file modes indexed by skill ID and resource path.

    Returns
    -------
    list[str]
        Diagnostic messages in validation order. An empty list means the checked records are
        valid.
    """
    errors = []
    if not isinstance(ledger, dict):
        return ["ledger root must be an object"]
    if type(ledger.get("ledger_version")) is not int or ledger["ledger_version"] != 1:
        errors.append("unsupported ledger_version")
    skills = ledger.get("skills", {})
    if not isinstance(skills, dict):
        return [*errors, "skills must be an ID-indexed object"]
    retired = ledger.get("retired_skills", {})
    if not isinstance(retired, dict):
        errors.append("retired_skills must be an ID-indexed object")
    elif skills.keys() & retired.keys():
        errors.append("active and retired skill IDs must be disjoint")
    modes = file_modes or {}
    evidence_digests: dict[Path, str | None] = {}
    evidence_root = root.resolve()
    for skill_id, state in skills.items():
        if not isinstance(state, dict):
            errors.append(f"{skill_id}: review state must be an object")
            continue
        for phase in PHASES:
            record = state.get(phase, {})
            if not isinstance(record, dict):
                errors.append(f"{skill_id}/{phase}: phase record must be an object")
                continue
            status = record.get("status")
            if not isinstance(status, str) or status not in STATUSES:
                errors.append(f"{skill_id}/{phase}: invalid status")
            evidence = record.get("evidence")
            if not isinstance(evidence, list):
                errors.append(f"{skill_id}/{phase}: evidence must be a list")
                continue
            if isinstance(status, str) and status in {"complete", "not_applicable"} and not evidence:
                errors.append(f"{skill_id}/{phase}: finished status requires evidence")
            for item in evidence:
                if not isinstance(item, dict):
                    errors.append(f"{skill_id}/{phase}: evidence must contain path/hash records")
                    continue
                path = root / str(item.get("path", ""))
                if path not in evidence_digests:
                    resolved = path.resolve()
                    evidence_digests[path] = (
                        sha256_file(resolved) if resolved.is_relative_to(evidence_root) and resolved.is_file() else None
                    )
                digest = evidence_digests[path]
                if digest is None:
                    errors.append(f"{skill_id}/{phase}: missing or external evidence")
                elif digest != item.get("sha256"):
                    errors.append(f"{skill_id}/{phase}: evidence hash mismatch")
        research = state.get("research", {})
        if isinstance(research, dict):
            if "resources" in research:
                errors.extend(validate_resources(skill_id, state, root, file_modes=modes.get(skill_id)))
            elif research.get("status") == "complete":
                errors.append(f"{skill_id}/research: completed research requires a resource inventory")
    gate_ids = set()
    gates = ledger.get("time_gates", [])
    if not isinstance(gates, list):
        return [*errors, "time_gates must be a list"]
    for gate in gates:
        try:
            if not isinstance(gate, dict) or not isinstance(gate.get("id"), str) or gate["id"] in gate_ids:
                errors.append("time gate IDs must be unique strings")
                continue
            gate_ids.add(gate["id"])
            parse_utc(gate["not_before_utc"])
        except (KeyError, TypeError, ValueError):
            errors.append("time gate must contain an explicit UTC not_before_utc")
    return errors


def is_mirrored_resource(path: Path, mirror: Path) -> bool:
    """Check whether a resource is part of source hashing.

    Parameters
    ----------
    path : Path
        Candidate descendant of the mirror.
    mirror : Path
        Directory holding the mirrored skill resources.

    Returns
    -------
    bool
        Whether the relative path avoids excluded transient directories.
    """
    return not {".git", "__pycache__"}.intersection(path.relative_to(mirror).parts)


def validate_resources(
    skill_id: str, state: dict[str, Any], root: Path, *, file_modes: dict[str, str] | None = None
) -> list[str]:
    """Validate the resource inventory against the pinned mirror.

    Parameters
    ----------
    skill_id : str
        Exact catalog skill ID.
    state : dict[str, Any]
        Source-bound state for the selected skill.
    root : Path
        Collection root for mirror and evidence paths.
    file_modes : dict[str, str] or None
        Optional Git modes keyed by resource path.

    Returns
    -------
    list[str]
        Diagnostics for incomplete coverage, changed digests or invalid dispositions.
    """
    errors = []
    hash_policy = state["research"].get("resource_hash_policy", "raw")
    if hash_policy not in ("raw", "catalog-canonical-v1"):
        return [f"{skill_id}: unsupported resource hash policy"]
    resources = state["research"]["resources"]
    if not isinstance(resources, dict):
        return [f"{skill_id}: resources must be a path-indexed object"]
    mirror = root / str(state.get("mirrored_path", ""))
    if not mirror.is_dir() or not mirror.resolve().is_relative_to(root.resolve()):
        return [f"{skill_id}: resource mirror missing or external"]
    raw_files: dict[str, Path] = {}
    canonical_hashes: dict[str, str] = {}
    if hash_policy == "catalog-canonical-v1":
        try:
            tree_sha256, canonical_hashes = resource_tree_hashes(skill_id, mirror, root, file_modes=file_modes)
            if not matches_catalog_signature(state, tree_sha256, canonical_hashes):
                errors.append(f"{skill_id}: mirrored package differs from the catalog source signature")
        except (OSError, ValueError, TypeError, KeyError) as error:
            return [str(error)]
    else:
        raw_files = {
            file.relative_to(mirror).as_posix(): file
            for file in mirror.rglob("*")
            if is_mirrored_resource(file, mirror) and file.is_file()
        }
    if resources.keys() != (raw_files.keys() | canonical_hashes.keys()):
        errors.append(f"{skill_id}: resource inventory differs from complete mirrored package")
    for name, record in resources.items():
        relative = PurePosixPath(name)
        if (
            not name
            or "\\" in name
            or ":" in name
            or relative.is_absolute()
            or relative.as_posix() != name
            or any(part in {".", ".."} for part in relative.parts)
        ):
            errors.append(f"{skill_id}: noncanonical resource path")
            continue
        if (
            not isinstance(record, dict)
            or not isinstance(record.get("status"), str)
            or record["status"] not in {"pending", "reviewed"}
        ):
            errors.append(f"{skill_id}/{name}: invalid resource status")
            continue
        file = raw_files.get(name)
        if file is not None:
            if file.is_symlink() or not file.resolve().is_relative_to(mirror.resolve()):
                errors.append(f"{skill_id}/{name}: linked or external resource")
            elif sha256_file(file) != record.get("sha256"):
                errors.append(f"{skill_id}/{name}: resource hash mismatch")
        if name in canonical_hashes and canonical_hashes[name] != record.get("sha256"):
            errors.append(f"{skill_id}/{name}: resource hash mismatch")
        if record["status"] == "reviewed" and (
            not isinstance(record.get("review_scope"), str) or not record["review_scope"].strip()
        ):
            errors.append(f"{skill_id}/{name}: reviewed resource requires a concrete review scope")
        if state["research"].get("status") == "complete" and record["status"] != "reviewed":
            errors.append(f"{skill_id}/{name}: completed research retains pending resources")
    return errors


def resource_tree_hashes(
    skill_id: str, mirror: Path, root: Path, *, file_modes: dict[str, str] | None = None
) -> tuple[str, dict[str, str]]:
    """Hash the complete resource tree using the catalog boundary.

    Parameters
    ----------
    skill_id : str
        Exact catalog skill ID.
    mirror : Path
        Directory holding the mirrored skill resources.
    root : Path
        Collection root for mirror and evidence paths.
    file_modes : dict[str, str] or None
        Optional Git modes keyed by resource path.

    Returns
    -------
    tuple[str, dict[str, str]]
        Package digest and relative resource digests.

    Raises
    ------
    ValueError
        If the mirror is external, empty, linked, or differs from the catalog boundary.
    """
    resolved_mirror = mirror.resolve()
    if not mirror.is_dir() or not resolved_mirror.is_relative_to(root.resolve()):
        raise ValueError("Resource mirror missing or external")
    resource_paths = set()
    for file in sorted(mirror.rglob("*")):
        if not is_mirrored_resource(file, mirror):
            continue
        if file.is_symlink():
            raise ValueError("Linked resource cannot be inventoried")
        if not file.is_file():
            continue
        if not file.resolve().is_relative_to(resolved_mirror):
            raise ValueError("External resource cannot be inventoried")
        resource_paths.add(file.relative_to(mirror).as_posix())
    if not resource_paths:
        raise ValueError("Resource mirror contains no files")
    tree_sha256, file_hashes = skill_tree_hashes(mirror, file_modes=file_modes)
    if resource_paths != file_hashes.keys():
        raise ValueError(f"{skill_id}: resource inventory differs from the catalog package boundary")
    return tree_sha256, file_hashes


def matches_catalog_signature(state: dict[str, Any], tree_sha256: str, file_hashes: dict[str, str]) -> bool:
    """Compare resource hashes with a catalog source signature.

    Parameters
    ----------
    state : dict[str, Any]
        Source-bound state for the selected skill.
    tree_sha256 : str
        SHA-256 of normalized resource contents, paths and Git modes.
    file_hashes : dict[str, str]
        Resource SHA-256 digests keyed by relative POSIX path.

    Returns
    -------
    bool
        Whether both the package and SKILL.md digests agree.
    """
    signature = state["source_signature"]
    return (
        tree_sha256 == signature["skill_dir_sha256"] and file_hashes.get("SKILL.md") == signature["skill_file_sha256"]
    )


def inventory_category(
    ledger: dict[str, Any],
    root: Path,
    category: str,
    *,
    file_modes: dict[str, dict[str, str]] | None = None,
) -> tuple[dict[str, Any], int]:
    """Inventory eligible skills in the exact category.

    Parameters
    ----------
    ledger : dict[str, Any]
        Effective, source-bound ledger.
    root : Path
        Collection root for mirror and evidence paths.
    category : str
        Exact catalog category.
    file_modes : dict[str, dict[str, str]] or None
        Optional Git file modes indexed by skill ID and resource path.

    Returns
    -------
    tuple[dict[str, Any], int]
        Updated ledger and the number of newly inventoried skills.

    Raises
    ------
    ValueError
        If the category is absent or a selected skill cannot be inventoried.
    """
    skill_ids = [skill_id for skill_id, state in ledger["skills"].items() if state["category"] == category]
    if not skill_ids:
        raise ValueError("Unknown or empty category")
    return inventory_skills(ledger, root, skill_ids, file_modes=file_modes)


def inventory_skills(
    ledger: dict[str, Any],
    root: Path,
    skill_ids: list[str],
    *,
    file_modes: dict[str, dict[str, str]] | None = None,
) -> tuple[dict[str, Any], int]:
    """Add pending resource records for explicitly selected skills.

    Parameters
    ----------
    ledger : dict[str, Any]
        Effective, source-bound ledger.
    root : Path
        Collection root for mirror and evidence paths.
    skill_ids : list[str]
        Exact catalog IDs. Repeated IDs are processed once.
    file_modes : dict[str, dict[str, str]] or None
        Optional Git file modes indexed by skill ID and resource path.

    Returns
    -------
    tuple[dict[str, Any], int]
        Updated ledger and the number of newly inventoried skills.

    Raises
    ------
    ValueError
        If a selection is unknown, empty, finished without an inventory, or no longer pinned.
    """
    if not skill_ids or any(skill_id not in ledger["skills"] for skill_id in skill_ids):
        raise ValueError("Unknown or empty skill selection")
    updated = copy.deepcopy(ledger)
    modes = file_modes or {}
    added = 0
    for skill_id in dict.fromkeys(skill_ids):
        state = updated["skills"][skill_id]
        research = state["research"]
        if "resources" in research:
            continue
        if research["status"] in {"complete", "not_applicable"}:
            raise ValueError("A finished research record requires individual review before inventory")
        mirror = root / state["mirrored_path"]
        tree_sha256, file_hashes = resource_tree_hashes(skill_id, mirror, root, file_modes=modes.get(skill_id))
        if not matches_catalog_signature(state, tree_sha256, file_hashes):
            raise ValueError(f"{skill_id}: mirrored package differs from the catalog source signature")
        research["resource_hash_policy"] = "catalog-canonical-v1"
        research["resources"] = {name: {"sha256": digest, "status": "pending"} for name, digest in file_hashes.items()}
        added += 1
    return updated, added


def parse_utc(value: str) -> datetime:
    """Parse an explicit UTC ISO 8601 timestamp.

    Parameters
    ----------
    value : str
        Timestamp with a UTC offset or Z suffix.

    Returns
    -------
    datetime
        Offset-aware timestamp with zero UTC offset.

    Raises
    ------
    ValueError
        If the timestamp is invalid, timezone-naive or has a nonzero offset.
    """
    if not isinstance(value, str):
        raise ValueError("timestamp must be an explicit UTC string")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() != UTC.utcoffset(parsed):
        raise ValueError("timestamp must be explicit UTC")
    return parsed


def gate_open(ledger: dict[str, Any], gate_id: str, at: datetime) -> bool:
    """Evaluate one time gate at the supplied instant.

    Parameters
    ----------
    ledger : dict[str, Any]
        Effective, source-bound ledger.
    gate_id : str
        Exact time-gate ID.
    at : datetime
        Timezone-aware instant to evaluate.

    Returns
    -------
    bool
        Whether the time gate has reached its inclusive not-before timestamp.

    Raises
    ------
    ValueError
        If the gate is missing, duplicated or invalid, or the instant is naive.
    """
    if at.tzinfo is None:
        raise ValueError("gate check requires an aware time")
    if not isinstance(ledger, dict):
        raise ValueError("ledger root must be an object")
    entries = ledger.get("time_gates", [])
    if not isinstance(entries, list) or any(not isinstance(gate, dict) for gate in entries):
        raise ValueError("time_gates must be a list of objects")
    gates = [gate for gate in entries if gate.get("id") == gate_id]
    if len(gates) != 1:
        raise ValueError(f"expected exactly one time gate named {gate_id}")
    return at >= parse_utc(gates[0].get("not_before_utc"))


def summary(ledger: dict[str, Any]) -> dict[str, Any]:
    """Count effective records by category, phase and status.

    Parameters
    ----------
    ledger : dict[str, Any]
        Effective, source-bound ledger.

    Returns
    -------
    dict[str, Any]
        Global phase totals including zero counts, and sparse per-category counts.
    """
    categories: dict[str, Any] = {}
    totals = {phase: dict.fromkeys(sorted(STATUSES), 0) for phase in PHASES}
    for state in ledger["skills"].values():
        counts = categories.setdefault(state["category"], {"skills": 0, **{phase: {} for phase in PHASES}})
        counts["skills"] += 1
        for phase in PHASES:
            status = state[phase]["status"]
            totals[phase][status] += 1
            counts[phase][status] = counts[phase].get(status, 0) + 1
    return {
        "skill_count": len(ledger["skills"]),
        "category_count": len(categories),
        "phase_totals": totals,
        "categories": categories,
    }


def _review_cursor(phase: str, category: str | None, remaining: list[tuple[str, Any]], offset: int) -> str:
    """Bind the next position to the complete filtered queue, independent of presentation."""
    payload = json.dumps([phase, category, remaining, offset], sort_keys=True, separators=(",", ":"))
    return f"{offset}:{hashlib.sha256(payload.encode()).hexdigest()}"


def open_reviews(
    ledger: dict[str, Any],
    phase: str,
    category: str | None,
    offset: int,
    limit: int,
    *,
    summary_only: bool = False,
    cursor: str | None = None,
) -> dict[str, Any]:
    """Page through unfinished effective records for one phase.

    Parameters
    ----------
    ledger : dict[str, Any]
        Effective, source-bound ledger.
    phase : str
        Research, revision, or evaluation phase key.
    category : str or None
        Exact catalog category, or None across all categories.
    offset : int
        Zero-based record offset.
    limit : int
        Maximum number of records to return.
    summary_only : bool
        Include skill IDs, categories, phase status and resource counts in
        each row. Omit the source signature, repository and mirror path.
    cursor : str or None
        Resume an unchanged queue at the supplied position. Leave offset at zero.

    Returns
    -------
    dict[str, Any]
        Page metadata and rows, ordered by status, category and skill ID.

    Raises
    ------
    ValueError
        If the phase, page bounds or supplied category are invalid.
    """
    if phase not in PHASES:
        raise ValueError("Unknown ledger phase")
    if type(offset) is not int or offset < 0 or type(limit) is not int or limit < 1:
        raise ValueError("Review offset must be nonnegative and limit must be positive")
    if category is not None and not isinstance(category, str):
        raise ValueError("Category must be text or None")
    skills = ledger["skills"]
    if category is not None and not any(state["category"] == category for state in skills.values()):
        raise ValueError("Unknown or empty category")
    remaining = [
        (skill_id, state)
        for skill_id, state in skills.items()
        if (category is None or state["category"] == category) and state[phase]["status"] in {"in_progress", "pending"}
    ]
    remaining.sort(key=lambda item: (item[1][phase]["status"], item[1]["category"], item[0]))
    if cursor is not None:
        if offset or not isinstance(cursor, str) or not re.fullmatch(r"[1-9][0-9]{0,18}:[a-f0-9]{64}", cursor):
            raise ValueError("Invalid review cursor or conflicting offset")
        offset = int(cursor.split(":", 1)[0])
        if offset >= len(remaining) or cursor != _review_cursor(phase, category, remaining, offset):
            raise ValueError("Review cursor does not match the current queue. Restart from the first page.")
    rows = []
    for skill_id, state in remaining[offset : offset + limit]:
        resources = state["research"].get("resources")
        row: dict[str, Any] = {"id": skill_id, "category": state["category"]}
        if not summary_only:
            row.update(
                source_repo=state["source_repo"],
                source_signature=state["source_signature"],
                mirrored_path=state["mirrored_path"],
            )
        row.update(
            status=state[phase]["status"],
            research_resources=None
            if resources is None
            else {
                "inventoried": len(resources),
                "reviewed": sum(record["status"] == "reviewed" for record in resources.values()),
            },
        )
        rows.append(row)
    return {
        "phase": phase,
        "category": category,
        "total": len(remaining),
        "next_cursor": _review_cursor(phase, category, remaining, offset + limit)
        if offset + limit < len(remaining)
        else None,
        "offset": offset,
        "limit": limit,
        "skills": rows,
    }


def is_read_only(args: argparse.Namespace) -> bool:
    """Identify operations that display or validate the effective ledger.

    Parameters
    ----------
    args : argparse.Namespace
        Options validated by the ledger CLI parser.

    Returns
    -------
    bool
        Whether the selected operation checks, shows or lists ledger records.
    """
    return args.check or args.show_skill is not None or args.show_skills is not None or args.list_open is not None


def build_parser() -> argparse.ArgumentParser:
    """Declare the ledger CLI's modes and argument types.

    Returns
    -------
    argparse.ArgumentParser
        Parser with a mutually exclusive operation group.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, default=ROOT / "data/improvement_ledger.json")
    parser.add_argument("--catalog", type=Path, default=ROOT / "data/skills_catalog.json")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Check coverage and evidence without changing files")
    mode.add_argument("--show-skill", help="Print the effective record for one skill as JSON")
    mode.add_argument("--show-skills", nargs="+", metavar="ID", help="Print verified records keyed by skill ID")
    mode.add_argument("--list-open", choices=PHASES, help="List unfinished work for one phase as JSON")
    mode.add_argument("--inventory-category", help="Add pending resource records for a category")
    mode.add_argument(
        "--inventory-skill",
        action="append",
        help="Add pending resource records for a skill ID; repeat to select several",
    )
    parser.add_argument("--category", help="Exact category for --list-open")
    parser.add_argument("--limit", type=int, help="Maximum number of rows for --list-open (default: 25)")
    position = parser.add_mutually_exclusive_group()
    position.add_argument("--cursor", help="Resume --list-open using the preceding page's next_cursor")
    position.add_argument("--offset", type=int, help="Number of rows to skip for --list-open (default: 0)")
    parser.add_argument("--summary", action="store_true", help="Show only selection fields for --list-open")
    parser.add_argument("--json", action="store_true", help="Print machine-readable coverage and errors")
    mode.add_argument("--gate", help="Check a named time gate; exit 3 while it is closed")
    parser.add_argument("--at", help="UTC time for an explicit gate check (default: current UTC)")
    return parser


def run(args: argparse.Namespace, directory: Path) -> int:
    """Execute one parsed operation and print its report.

    Parameters
    ----------
    args : argparse.Namespace
        Options validated by the ledger CLI parser.
    directory : Path
        Sibling directory containing per-skill review records.

    Returns
    -------
    int
        Zero on success, one on validation failure, or three for a closed time gate.
    """
    base = read_json(args.ledger) if args.ledger.exists() else {"ledger_version": 1}
    if args.gate is not None:
        at = parse_utc(args.at) if args.at is not None else datetime.now(UTC)
        eligible = gate_open(base, args.gate, at)
        print(json.dumps({"gate": args.gate, "eligible": eligible}, sort_keys=True))
        return 0 if eligible else 3
    reviews = read_reviews(directory)
    previous = apply_reviews(base, reviews)
    catalog = read_json(args.catalog)
    file_modes = {entry["id"]: entry["file_modes"] for entry in catalog if "file_modes" in entry}
    updated = synchronize(catalog, previous)
    errors = validate(updated, ROOT, file_modes=file_modes)
    added = 0
    inventory = args.inventory_category is not None or args.inventory_skill is not None
    if inventory and not errors:
        if updated != previous:
            raise ValueError("Ledger is stale; synchronize it before inventory")
        if args.inventory_category is not None:
            updated, added = inventory_category(updated, ROOT, args.inventory_category, file_modes=file_modes)
        else:
            updated, added = inventory_skills(updated, ROOT, args.inventory_skill, file_modes=file_modes)
        errors = validate(updated, ROOT, file_modes=file_modes)
    read_only = is_read_only(args)
    if read_only and updated != previous:
        errors.append("ledger coverage is stale; synchronize before recording new research")
    if args.show_skills is not None and not errors:
        if len(set(args.show_skills)) != len(args.show_skills):
            raise ValueError("Duplicate skill ID")
        if not set(args.show_skills).issubset(updated["skills"]):
            raise ValueError("Unknown skill ID")
        print(dumps_deterministic({key: updated["skills"][key] for key in args.show_skills}), end="")
        return 0
    if args.show_skill is not None and not errors:
        if args.show_skill not in updated["skills"]:
            raise ValueError("Unknown skill ID")
        print(dumps_deterministic(updated["skills"][args.show_skill]), end="")
        return 0
    if args.list_open is not None and not errors:
        report = open_reviews(
            updated,
            args.list_open,
            args.category,
            args.offset,
            args.limit,
            summary_only=args.summary,
            cursor=args.cursor,
        )
        print(dumps_deterministic(report), end="")
        return 0
    if not read_only and not errors:
        if inventory and directory.is_dir():
            write_review_inventories(directory, base, previous, updated, reviews)
        else:
            write_json(args.ledger, without_active_reviews(updated, base, reviews))
    report = {"errors": errors, "skill_count": len(updated["skills"])}
    if inventory:
        report["resource_inventories_added"] = added
    if not errors:
        report.update(summary(updated))
    print(
        json.dumps(report, indent=2, sort_keys=True)
        if args.json or args.list_open is not None
        else f"{report['skill_count']} skills; {len(errors)} errors"
    )
    return 1 if errors else 0


def main(argv: list[str] | None = None) -> int:
    """Parse ledger arguments, guard writes and report failures.

    Parameters
    ----------
    argv : list[str] or None
        Arguments to parse, defaulting to the process arguments.

    Returns
    -------
    int
        Operation exit status. Validation and input failures return one.

    Raises
    ------
    SystemExit
        If argument parsing exits on invalid usage or help.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.at is not None and args.gate is None:
        parser.error("--at requires --gate")
    if args.list_open is None:
        if any(value is not None for value in (args.category, args.limit, args.offset, args.cursor)):
            parser.error("--category, --limit, --offset and --cursor require --list-open")
        if args.summary:
            parser.error("--summary requires --list-open")
    else:
        args.limit = 25 if args.limit is None else args.limit
        args.offset = 0 if args.offset is None else args.offset
        if args.limit < 1 or args.offset < 0:
            parser.error("--limit must be positive and --offset must be nonnegative")
    try:
        directory = review_directory(args.ledger)
        guard: AbstractContextManager[None] = nullcontext()
        if not is_read_only(args) and args.gate is None and directory.is_dir():
            staging = directory.parent / ".venv" / directory.name
            staging.mkdir(parents=True, exist_ok=True)
            guard = _writer_guard(staging)
        with guard:
            return run(args, directory)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"errors": [str(exc)]}, sort_keys=True))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
