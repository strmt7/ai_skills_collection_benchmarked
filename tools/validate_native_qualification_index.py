"""Bind current native-source qualifications without rewriting historical reviews."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

from _bootstrap_paths import checked_path
from _lib_b.hashing import sha256_file
from _trial_protocol import relative_path
from _trial_transcript import strict_json

ROOT = Path(__file__).resolve().parents[1]
INDEX = "data/native_qualification_index.json"
HISTORY = "data/native_qualification_history.json"
DOCUMENT_BYTE_LIMIT = 16 * 1024**2


def review_sources(review: dict[str, Any]) -> dict[str, str]:
    """Read legacy path maps or explicit file records without merging conflicting declarations."""
    if "source_records" not in review:
        legacy = review.get("source_sha256")
        if not isinstance(legacy, dict):
            raise ValueError("A review requires artifact and source inventories")
        return legacy
    rows = review["source_records"]
    if "source_sha256" in review or not isinstance(rows, list) or not rows:
        raise ValueError("Expected one nonempty source inventory")
    sources = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"path", "sha256"} or not isinstance(row["path"], str):
            raise ValueError("Expected source records with a path and SHA-256 digest")
        path = row["path"]
        if path in sources:
            raise ValueError("Repeated source record")
        sources[path] = row["sha256"]
    return sources


def qualification_sections(
    index: dict[str, Any], load_history: Callable[[str], dict[str, Any]]
) -> tuple[list[Any], list[Any]]:
    """Resolve current components and historical review records.

    Parameters
    ----------
    index : dict
        Decoded version 2 or 3 qualification index.
    load_history : Callable
        Reader that checks the supplied SHA-256 and decodes the version 3
        history document from the same source.

    Returns
    -------
    tuple[list, list]
        Current components and historical review records in declaration order.

    Raises
    ------
    ValueError
        If the index or history has an unsupported structure or digest.
    """
    version = index.get("schema_version")
    history_field = "historical_reviews" if version == 2 else "history_sha256"
    if (
        set(index) != {"schema_version", "components", history_field}
        or type(version) is not int
        or version not in {2, 3}
        or not isinstance(index["components"], list)
        or not index["components"]
    ):
        raise ValueError("Expected a versioned current/historical qualification index")
    historical = index.get("historical_reviews")
    if version == 3:
        digest = index["history_sha256"]
        if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError("Invalid qualification digest: " + HISTORY)
        history = load_history(digest)
        if (
            set(history) != {"schema_version", "historical_reviews"}
            or type(history["schema_version"]) is not int
            or history["schema_version"] != 1
        ):
            raise ValueError("Expected a versioned qualification history")
        historical = history["historical_reviews"]
    if not isinstance(historical, list):
        raise ValueError("Qualification history requires a list of retained reviews")
    return index["components"], historical


def ledger_conflicts(name: str, review: dict[str, Any], sources: dict[str, str]) -> list[str]:
    """Cross-check current native sources. The full ledger gate covers all other evidence."""
    phases = review.get("phases")
    if not isinstance(phases, dict):
        raise ValueError(f"Expected ledger review phases in {name}")
    errors = []
    for phase, record in phases.items():
        evidence = record.get("evidence") if isinstance(record, dict) else None
        if not isinstance(evidence, list):
            raise ValueError(f"Expected evidence in {name} ({phase})")
        for item in evidence:
            if not isinstance(item, dict):
                raise ValueError(f"Expected an evidence record in {name} ({phase})")
            path = relative_path(item.get("path"))
            if path in sources and item.get("sha256") != sources[path]:
                errors.append(f"Conflicting evidence for {path} in {name} ({phase})")
    return errors


def validate(root: Path = ROOT) -> dict[str, Any]:
    """Verify current source bindings and retained native evidence.

    Parameters
    ----------
    root : Path
        Collection checkout containing the qualification index and reviews.

    Returns
    -------
    dict[str, Any]
        Validation result with a success flag, diagnostic messages, and
        the verified scope.

    Notes
    -----
    The current index binds its history document by SHA-256. Version 2
    indexes retain the same review data inside the index.
    Shared review references are validated once per call. The validator
    retains their source digests until the final reference.
    """
    errors: list[str] = []
    remaining_reviews: Counter[str] = Counter()
    reviews: dict[str, tuple[str, dict[str, str]]] = {}

    def read(path: Path, expected_digest: str | None = None) -> dict[str, Any]:
        with path.open("rb") as stream:
            size = os.fstat(stream.fileno()).st_size
            if size > DOCUMENT_BYTE_LIMIT:
                raise ValueError("Qualification document exceeds its byte budget")
            raw = stream.read(size + 1)
        if len(raw) != size:
            raise ValueError("Qualification document size changed while reading: " + str(path.relative_to(root)))
        if expected_digest is not None and hashlib.sha256(raw).hexdigest() != expected_digest:
            raise ValueError("Qualification bytes differ: " + str(path.relative_to(root)))
        value = strict_json(raw.decode("utf-8"))
        if not isinstance(value, dict):
            raise ValueError("Qualification document must be an object")
        return value

    def require_digest(name: str, digest: Any) -> None:
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Invalid qualification digest: " + name)

    def check_digest(path: Path, digest: Any) -> None:
        require_digest(path.name, digest)
        if sha256_file(path) != digest:
            errors.append("Qualification bytes differ: " + str(path.relative_to(root)))

    def review(reference: Any) -> tuple[Path, dict[str, str]]:
        if not isinstance(reference, dict) or set(reference) != {"path", "sha256"}:
            raise ValueError("A review requires its exact path and digest")
        name = reference["path"]
        path = checked_path(root, name)
        expected_digest = reference["sha256"]
        require_digest(path.name, expected_digest)
        remaining_reviews[name] -= 1
        cached = reviews.get(name)
        if cached is not None:
            recorded_digest, source_digests = cached
            if recorded_digest != expected_digest:
                raise ValueError("Conflicting qualification digests: " + str(path.relative_to(root)))
            if not remaining_reviews[name]:
                del reviews[name]
            return path, source_digests
        value = read(path, expected_digest)
        if not isinstance(value.get("artifacts"), dict):
            raise ValueError("A review requires artifact and source inventories")
        source_digests = review_sources(value)
        for source, digest in source_digests.items():
            require_digest(relative_path(source), digest)
        for artifact, digest in value["artifacts"].items():
            check_digest(checked_path(path.parent, artifact), digest)
        if remaining_reviews[name]:
            reviews[name] = (expected_digest, source_digests)
        return path, source_digests

    try:
        index = read(checked_path(root, INDEX))
        components, historical = qualification_sections(index, lambda digest: read(checked_path(root, HISTORY), digest))
        remaining_reviews.update(
            reference["path"]
            for row in (*components, *historical)
            if isinstance(row, dict)
            and isinstance(reference := row.get("review"), dict)
            and isinstance(reference.get("path"), str)
        )
        sources = {}
        component_ids = set()
        for component in components:
            if (
                not isinstance(component, dict)
                or set(component) != {"id", "review", "sources"}
                or not isinstance(component["id"], str)
                or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", component["id"])
                or component["id"] in component_ids
            ):
                raise ValueError("Current components require distinct IDs, review references and source scopes")
            component_ids.add(component["id"])
            _, current = review(component["review"])
            selected = component["sources"]
            if not isinstance(selected, list) or not selected or any(not isinstance(name, str) for name in selected):
                raise ValueError("Each component must select qualified source paths")
            for name in selected:
                if name in sources or name not in current:
                    raise ValueError("Source ownership overlaps or lacks qualification: " + name)
                sources[name] = current[name]
        for name, digest in sources.items():
            path = checked_path(root, name)
            if name.startswith("data/improvement_ledger_reviews/") and name.endswith(".json"):
                errors.extend(ledger_conflicts(name, read(path, digest), sources))
            else:
                check_digest(path, digest)
        seen = set()
        for entry in historical:
            if not isinstance(entry, dict) or set(entry) != {"review", "superseded_sources"}:
                raise ValueError("Historical entries must declare their source supersessions")
            path, previous = review(entry["review"])
            if path in seen:
                raise ValueError("Historical review is repeated")
            seen.add(path)
            declared = entry["superseded_sources"]
            if not isinstance(declared, list) or any(not isinstance(name, str) for name in declared):
                raise ValueError("Superseded sources must be distinct paths")
            if len(set(declared)) != len(declared):
                raise ValueError("Superseded source is repeated")
            changed = {name for name in previous.keys() & sources.keys() if previous[name] != sources[name]}
            if set(declared) != changed:
                errors.append("Source supersessions differ: " + str(path.relative_to(root)))
    except (OSError, ValueError, TypeError, KeyError, UnicodeError) as error:
        errors.append(str(error))
    return {"ok": not errors, "errors": errors, "scope": "Current source binding and retained review evidence"}


def build_parser() -> argparse.ArgumentParser:
    """Declare the qualification check's read-only CLI options.

    Returns
    -------
    argparse.ArgumentParser
        Parser for selecting validation and JSON output.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Validate without modifying any record")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Check qualification bindings and print the requested output.

    Parameters
    ----------
    argv : list[str] or None
        CLI arguments, defaulting to the process arguments.

    Returns
    -------
    int
        Zero when qualification passes, or one when validation reports errors.
    """
    args = build_parser().parse_args(argv)
    result = validate()
    print(json.dumps(result, indent=2) if args.json else ("OK" if result["ok"] else "\n".join(result["errors"])))
    return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
