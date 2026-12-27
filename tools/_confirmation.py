"""Count distinct publisher tasks in reviewed final comparisons. Never infer quality from coverage."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from _trial_transcript import strict_json

ROOT = Path(__file__).resolve().parents[1]
MIN_TASKS = 2_000
MIN_BENCHMARKS = 4
DEVELOPMENT = ROOT / "data/muse_development_tasks.json"
CONTENT = ROOT / "data/muse_development_content.json"
CONTENT_SHA256 = "3f6e71b71001acc0c6d680e2689687a35c3edc23e5c7bea1c44ea250ed79ae52"
DEVELOPMENT_SHA256 = "2e2f5d519908564d3b22d1f401311862f44aa5323c40b222c0d31b9d1ac4e025"

# Commit before inference. Each plan digest maps to its enrollment_digest.
ENROLLMENTS: dict[str, str] = {}

# Register only reviewed, preregistered final studies after native replay and exposure review.
# Key by repository-relative receipt path. Values are (canonical benchmark, receipt SHA-256).
# Splits, translations and versions of a benchmark use the same canonical name.
REVIEWS: dict[str, tuple[str, str]] = {}


def _digest(value: object) -> str:
    if not isinstance(value, str) or re.fullmatch("[0-9a-f]{64}", value) is None:
        raise ValueError("Invalid confirmation fingerprint")
    return value


def publisher_digest(origin: str, identifier: str) -> str:
    """Keep the original namespace and ID across derived benchmarks, formats and splits."""
    for field in (origin, identifier):
        if not isinstance(field, str) or not field or field != field.strip():
            raise ValueError("Invalid publisher identity")
    encoded = json.dumps([origin, identifier], ensure_ascii=False, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def development_tasks() -> dict[str, list[str]]:
    """Include the entire development allocation even if only some tasks have been run."""
    raw = DEVELOPMENT.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DEVELOPMENT_SHA256:
        raise ValueError("Development inventory changed")
    groups = strict_json(raw)
    if not isinstance(groups, dict) or not groups:
        raise ValueError("Missing development inventory")
    for tasks in groups.values():
        if not isinstance(tasks, list) or not tasks or any(not isinstance(task, str) for task in tasks):
            raise ValueError("Invalid development assignments")
        if len(set(tasks)) != len(tasks):
            raise ValueError("Repeated development assignment")
    return groups


def _exposure() -> tuple[set[str], set[str]]:
    """Bind the same development allocation by exact publisher task text, independent of its identifier."""
    groups = development_tasks()
    raw = CONTENT.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CONTENT_SHA256:
        raise ValueError("Development content changed")
    records = strict_json(raw)
    if not isinstance(records, dict) or set(records) != set(groups):
        raise ValueError("Development content families differ")
    excluded: set[str] = set()
    for name, ids in groups.items():
        rows = records[name]
        if not isinstance(rows, dict) or set(rows) != set(ids):
            raise ValueError("Development content IDs differ")
        excluded.update(_digest(value) for value in rows.values())
    reserved = {publisher_digest(origin, task) for origin, ids in groups.items() for task in ids}
    return reserved, excluded


def enrollment_digest(study: dict[str, Any]) -> str:
    """Bind the frozen population and protocol without reading any model outcomes."""
    return _enrollment(study, *_exposure())


def _enrollment(study: dict[str, Any], reserved: set[str], excluded: set[str]) -> str:
    benchmark = study.get("benchmark")
    pairs = study.get("pairs")
    if not isinstance(benchmark, str) or not benchmark or not isinstance(pairs, list) or not pairs:
        raise ValueError("Missing benchmark or task population")
    fields = (
        "plan_sha256",
        "source_sha256",
        "grader_sha256",
        "subject_sha256",
        "settings_sha256",
        "guidance_sha256",
        "exposure_review_sha256",
    )
    inputs = {field: _digest(study.get(field)) for field in fields}
    tasks: dict[str, str] = {}
    for pair in pairs:
        if not isinstance(pair, dict):
            raise ValueError("Invalid task identity")
        key = _digest(pair.get("publisher_id_sha256"))
        if key in reserved:
            raise ValueError("Development task cannot confirm a skill")
        if key in tasks:
            raise ValueError("Duplicate publisher ID")
        content = _digest(pair.get("task_sha256"))
        if content in excluded:
            raise ValueError("Development task content cannot confirm a skill")
        tasks[key] = content
    if len(set(tasks.values())) != len(tasks):
        raise ValueError("Repeated task content")
    manifest = {"benchmark": benchmark, "inputs": inputs, "tasks": tasks}
    payload = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def coverage() -> dict[str, Any]:
    """Recount one observation per task from pinned receipts, never from supplied totals."""
    identifiers: set[str] = set()
    records: set[str] = set()
    contents: set[str] = set()
    suites: set[str] = set()
    exposure = _exposure()
    pending = set(ENROLLMENTS)
    for path, (suite, digest) in REVIEWS.items():
        raw = (ROOT / path).read_bytes()
        if not suite or hashlib.sha256(raw).hexdigest() != _digest(digest):
            raise ValueError("Unreviewed confirmation record")
        study = strict_json(raw)
        if (
            not isinstance(study, dict)
            or study.get("scope") != "muse_publisher_confirmation"
            or study.get("benchmark") != suite
            or study.get("conditions") != ["default", "collection"]
        ):
            raise ValueError("Expected a reviewed Muse publisher comparison")
        record = _digest(study.get("records_sha256"))
        if record in records:
            raise ValueError("Repeated confirmation records")
        records.add(record)
        plan = _digest(study.get("plan_sha256"))
        if plan not in pending or _enrollment(study, *exposure) != ENROLLMENTS[plan]:
            raise ValueError("Comparison does not match a pending preregistration")
        pending.remove(plan)
        suites.add(suite)
        for pair in study["pairs"]:
            if not isinstance(pair, dict) or set(pair) != {
                "publisher_id_sha256",
                "task_sha256",
                "default",
                "collection",
            }:
                raise ValueError("Invalid confirmation pair")
            identity = _digest(pair["publisher_id_sha256"])
            content = _digest(pair["task_sha256"])
            if identity in identifiers or content in contents:
                raise ValueError("Repeated publisher task or duplicate content")
            if any(type(pair[arm]) is not bool for arm in ("default", "collection")):
                raise ValueError("Unresolved confirmation pair")
            identifiers.add(identity)
            contents.add(content)
    return {
        "distinct_tasks": len(contents),
        "minimum_tasks": MIN_TASKS,
        "benchmarks": sorted(suites),
        "minimum_benchmarks": MIN_BENCHMARKS,
        "pending_studies": len(pending),
        "breadth_met": not pending and len(contents) >= MIN_TASKS and len(suites) >= MIN_BENCHMARKS,
    }
