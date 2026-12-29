"""Count distinct publisher tasks in reviewed final comparisons. Never infer quality from coverage."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from _muse_pair import ARMS, compare, encode, sha256
from _trial_transcript import strict_json

ROOT = Path(__file__).resolve().parents[1]
PAIRS_PER_WINDOW = 4
MIN_TASKS = 2_000
MIN_BENCHMARKS = 4
DEVELOPMENT = ROOT / "data/muse_development_tasks.json"
CONTENT = ROOT / "data/muse_development_content.json"
CONTENT_SHA256 = "6b94e037551ca009310b4d31e04672e9659a720f320a884fa2077d7c1a66836e"
DEVELOPMENT_SHA256 = "387c4ebc056c70717bf0fb013c78ef1afcfee8e76e67a3933d3d91808e35e491"

RESERVATIONS = ROOT / "data/muse_publisher_reservations.json"
RESERVATIONS_SHA256 = "ea2f33aef8d93880cc5243373384df3b409dd836e3bac2f108f0e67d9648eb43"

SCREENED = ROOT / "benchmarks/agent-effectiveness/development/muse-python-screened/allocation.json"
SCREENED_SHA256 = "926bf207033af25deed1142ee0e40a6f4f16854e4c232908d30fa60de719bbe7"

PROCEDURE = ROOT / "benchmarks/agent-effectiveness/development/muse-python-procedure/allocation.json"
PROCEDURE_SHA256 = "dc679f917fb8beaa5aa22521885a793571f5d35f234c7410571854ef9c61d332"

# Historical selections supply additional identities even when original task text is unavailable.
ENGINEERING = ROOT / "artifacts/research/2026-10-02/skillsbench-engineering-partitions.json"
SWE_SKILLS = ROOT / "benchmarks/agent-effectiveness/development/swe-skills-pilot-v1/selection.json"
CANDIDATES = ROOT / "benchmarks/agent-effectiveness/development/partition-manifest.json"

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


def _allocation(path: Path, expected: str) -> dict[str, Any]:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Development allocation changed")
    records: dict[str, Any] = strict_json(raw)
    return records


def reserved_ids(groups: Mapping[str, Iterable[str]]) -> set[str]:
    """Union exact publisher IDs with pinned development allocations and repository aliases."""
    keys = {publisher_digest(origin, task) for origin, ids in groups.items() for task in ids}
    engineering = _allocation(ENGINEERING, "9cbd184acc6adb99194e1649265fc302b948bbb51eda2a0c17ecd97da4433045")
    keys.update(
        publisher_digest("skillsbench", row["name"])
        for row in engineering["tasks"]
        if row["partition"] == "development"
    )
    pilot = _allocation(SWE_SKILLS, "42de081f53b0273f936ea5ca12dd0a6f69da0c33ade087b7b76ac8e6b7bee1c5")
    keys.update(publisher_digest("swe-skills-bench", row["task_id"]) for row in pilot["selected"])
    manifest = _allocation(CANDIDATES, "e0fe675c76333757e9a74e87a5a5fc74bf5b200e0b68efd3e991cf1a9925a086")
    for row in manifest["tasks"]:
        if row["partition"] == "development" and row["kind"] == "candidate":
            for group in row["groups"]:
                origin, _, identifier = group.partition(":")
                keys.add(publisher_digest(origin, identifier))
    return keys


def publisher_reservations() -> dict[str, dict[str, str]]:
    """Controls and ambiguous publisher tests reserved after the development split."""
    groups = _allocation(RESERVATIONS, RESERVATIONS_SHA256)
    if not groups or not isinstance(groups, dict):
        raise ValueError("Missing publisher reservations")
    for family, tasks in groups.items():
        if not isinstance(tasks, dict) or not tasks:
            raise ValueError("Invalid publisher reservations")
        for key, content in tasks.items():
            publisher_digest(family, key)
            _digest(content)
    return groups


def development_content() -> dict[str, dict[str, str]]:
    """Validate the original development split before adding later publisher reservations."""
    groups = development_tasks()
    raw = CONTENT.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CONTENT_SHA256:
        raise ValueError("Development content changed")
    records: dict[str, dict[str, str]] = strict_json(raw)
    if not isinstance(records, dict) or set(records) != set(groups):
        raise ValueError("Development content families differ")
    for name, ids in groups.items():
        rows = records[name]
        if not isinstance(rows, dict) or set(rows) != set(ids):
            raise ValueError("Development content IDs differ")
        for value in rows.values():
            _digest(value)
    screened = _allocation(SCREENED, SCREENED_SHA256)["assignments"]
    # A failed control prevents scoring but cannot undo exposure to its assignment.
    procedure = _allocation(PROCEDURE, PROCEDURE_SHA256)["assignments"]
    for allocation in (publisher_reservations(), screened, procedure):
        for family, tasks in allocation.items():
            existing = records.setdefault(family, {})
            if existing.keys() & tasks.keys():
                raise ValueError("Publisher reservation overlaps development split")
            existing.update(tasks)
    return records


def _exposure() -> tuple[set[str], set[str]]:
    """Exclude all reserved IDs and check available source content independently of its identifier."""
    records = development_content()
    return reserved_ids(records), {digest for rows in records.values() for digest in rows.values()}


ENROLLMENT_INPUTS = (
    "plan_sha256",
    "source_sha256",
    "grader_sha256",
    "subject_sha256",
    "settings_sha256",
    "guidance_sha256",
    "exposure_review_sha256",
)


def enrollment_digest(study: dict[str, Any]) -> str:
    """Bind a verified request freeze, population and protocol without reading outcomes."""
    return _enrollment(study, *_exposure())


def _enrollment(study: dict[str, Any], reserved: set[str], excluded: set[str]) -> str:
    manifest = _population(study, reserved, excluded)
    manifest["study_sha256"] = _digest(study.get("study_sha256"))
    return sha256(encode(manifest))


def validate_population(study: dict[str, Any]) -> None:
    """Check proposed tasks before a request schedule exists. No enrollment is issued."""
    _population(study, *_exposure())


def _population(study: dict[str, Any], reserved: set[str], excluded: set[str]) -> dict[str, Any]:
    benchmark = study.get("benchmark")
    pairs = study.get("pairs")
    if not isinstance(benchmark, str) or not benchmark or not isinstance(pairs, list) or not pairs:
        raise ValueError("Missing benchmark or task population")
    inputs = {field: _digest(study.get(field)) for field in ENROLLMENT_INPUTS}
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
    return {"benchmark": benchmark, "inputs": inputs, "tasks": tasks}


def check_enrollments(drafts: Mapping[str, dict[str, Any]], study_sha256: str, *, required: bool) -> dict[str, Any]:
    """Bind every plan in this verified batch to the same freeze, or reject a partial registration."""
    exposure = _exposure()
    pins = {
        draft["plan_sha256"]: _enrollment(dict(draft, study_sha256=study_sha256), *exposure)
        for draft in drafts.values()
    }
    if not pins or len(pins) != len(drafts):
        raise ValueError("Missing or repeated plan in preregistration")
    registered = bool(pins.keys() & ENROLLMENTS.keys())
    if (required or registered) and any(ENROLLMENTS.get(plan) != value for plan, value in pins.items()):
        raise ValueError("Incomplete or changed batch preregistration")
    return {"enrollments": pins, "registered": registered}


def window_digest(windows: object, identities: object, pairs: int) -> str:
    """Commit to the ordered run evidence, independent of suite names and scores."""
    if (
        not isinstance(windows, list)
        or not windows
        or not isinstance(identities, list)
        or len(identities) != len(windows)
        or len(windows) != (pairs + PAIRS_PER_WINDOW - 1) // PAIRS_PER_WINDOW
    ):
        raise ValueError("Incomplete confirmation window inventory")
    if len({_digest(item) for item in windows}) != len(windows):
        raise ValueError("Repeated confirmation window")
    for index, row in enumerate(identities):
        size = min(PAIRS_PER_WINDOW, pairs - index * PAIRS_PER_WINDOW)
        # One run, one readiness response and two answers per task, even in a short last window.
        if not isinstance(row, list) or len(row) != 2 + len(ARMS) * size:
            raise ValueError("Incomplete confirmation window identities")
        for item in row:
            _digest(item)
    return sha256(encode([windows, identities]))


class _ReviewedRuns:
    """Check that reviews partition each audited collection into disjoint suites."""

    def __init__(self) -> None:
        self.protocols: dict[str, tuple[str, str, str]] = {}
        self.freezes: dict[str, str] = {}
        self.suites: set[tuple[str, str]] = set()
        self.windows: set[str] = set()
        self.identities: set[str] = set()
        self.records: set[str] = set()

    def admit(self, study: dict[str, Any]) -> None:
        if set(study) != {
            *ENROLLMENT_INPUTS,
            "benchmark",
            "scope",
            "conditions",
            "pairs",
            "records_sha256",
            "window_records_sha256",
            "window_ids_sha256",
            "study_sha256",
            "batch_records_sha256",
        }:
            raise ValueError("Unexpected confirmation window receipt fields")
        frozen = _digest(study["study_sha256"])
        batch = _digest(study["batch_records_sha256"])
        protocol = (batch, study["subject_sha256"], study["settings_sha256"])
        key = (frozen, study["benchmark"])
        if (
            self.protocols.setdefault(frozen, protocol) != protocol
            or self.freezes.setdefault(batch, frozen) != frozen
            or key in self.suites
        ):
            raise ValueError("Conflicting confirmation batch evidence")
        record = _digest(study["records_sha256"])
        if record in self.records:
            raise ValueError("Repeated confirmation records")
        runs = study["window_records_sha256"]
        identities = study["window_ids_sha256"]
        if window_digest(runs, identities, len(study["pairs"])) != record or not self.windows.isdisjoint(runs):
            raise ValueError("Changed or reused confirmation window evidence")
        for row in identities:
            for item in row:
                if item in self.identities:
                    raise ValueError("Reused confirmation run or response ID")
                self.identities.add(item)
        self.records.add(record)
        self.windows.update(runs)
        self.suites.add(key)


def coverage() -> dict[str, Any]:
    """Recount one observation per task from pinned receipts, never from supplied totals."""
    identifiers: set[str] = set()
    evidence = _ReviewedRuns()
    results = []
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
        plan = _digest(study.get("plan_sha256"))
        if plan not in pending or _enrollment(study, *exposure) != ENROLLMENTS[plan]:
            raise ValueError("Comparison does not match a pending batch preregistration")
        evidence.admit(study)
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
        outcomes = [{arm: {"passed": pair[arm]} for arm in ARMS} for pair in study["pairs"]]
        profile = sha256(encode([study["subject_sha256"], study["settings_sha256"]]))
        scores = compare(outcomes, "passed")
        both = scores["default"] - scores["losses"]
        results.append(
            {
                "benchmark": suite,
                "plan_sha256": plan,
                "profile_sha256": profile,
                "both_passed": both,
                "neither_passed": scores["ties"] - both,
                **scores,
            }
        )
    profiles = {row["profile_sha256"] for row in results}
    return {
        "distinct_tasks": len(contents),
        "minimum_tasks": MIN_TASKS,
        "benchmarks": sorted(suites),
        "results": sorted(results, key=lambda row: (row["benchmark"], row["plan_sha256"])),
        "minimum_benchmarks": MIN_BENCHMARKS,
        "pending_studies": len(pending),
        "distinct_profiles": len(profiles),
        "breadth_met": (
            not pending and len(profiles) == 1 and len(contents) >= MIN_TASKS and len(suites) >= MIN_BENCHMARKS
        ),
    }
