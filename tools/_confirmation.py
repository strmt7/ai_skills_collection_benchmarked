"""Count distinct publisher tasks in reviewed final comparisons. Never infer quality from coverage."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from _trial_transcript import strict_json

ROOT = Path(__file__).resolve().parents[1]
MIN_TASKS = 2_000
MIN_BENCHMARKS = 4

# Register only reviewed, preregistered final studies after native replay and exposure review.
# Key by repository-relative receipt path. Values are (canonical benchmark, receipt SHA-256).
# Splits, translations and versions of a benchmark use the same canonical name.
REVIEWS: dict[str, tuple[str, str]] = {}


def _digest(value: object) -> str:
    if not isinstance(value, str) or re.fullmatch("[0-9a-f]{64}", value) is None:
        raise ValueError("Invalid confirmation fingerprint")
    return value


def coverage() -> dict[str, Any]:
    """Recount one observation per task from pinned receipts, never from supplied totals."""
    identifiers: set[tuple[str, str]] = set()
    contents: set[str] = set()
    suites: set[str] = set()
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
            or not isinstance(study.get("pairs"), list)
            or not study["pairs"]
        ):
            raise ValueError("Expected a reviewed Muse publisher comparison")
        for field in ("plan_sha256", "source_sha256", "grader_sha256", "records_sha256"):
            _digest(study.get(field))
        suites.add(suite)
        for pair in study["pairs"]:
            if not isinstance(pair, dict) or set(pair) != {
                "publisher_id_sha256",
                "task_sha256",
                "default",
                "collection",
            }:
                raise ValueError("Invalid confirmation pair")
            identity = suite, _digest(pair["publisher_id_sha256"])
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
        "breadth_met": len(contents) >= MIN_TASKS and len(suites) >= MIN_BENCHMARKS,
    }
