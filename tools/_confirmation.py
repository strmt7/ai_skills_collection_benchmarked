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


def enrollment_digest(study: dict[str, Any]) -> str:
    """Bind the frozen population and protocol without reading any model outcomes."""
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
        if key in tasks:
            raise ValueError("Duplicate publisher ID")
        tasks[key] = _digest(pair.get("task_sha256"))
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
        if plan not in pending or enrollment_digest(study) != ENROLLMENTS[plan]:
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
