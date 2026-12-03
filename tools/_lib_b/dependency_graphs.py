"""Explicit, hash-bound whole npm graphs; ordinary hashing never repairs inputs."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from _catalog_publication import checked_path

ROOT = Path(__file__).resolve().parents[2]


def graph_for(repo: str, commit: str, source_path: str, *, root: Path = ROOT) -> dict[str, Any] | None:
    """Find a registered whole-package graph for an exact source.

    Parameters
    ----------
    repo : str
        Canonical repository name.
    commit : str
        Exact source commit from the catalog lock.
    source_path : str
        Repository-relative skill entrypoint path.
    root : Path
        Collection checkout containing the graph registry.

    Returns
    -------
    dict or None
        Matching registration, or None when there is no registration.

    Raises
    ------
    ValueError
        If multiple registrations identify the same source.
    """
    registry = checked_path(root, "data/dependency_graphs.json")
    if not registry.exists():
        return None
    matches = [
        record
        for record in json.loads(registry.read_text(encoding="utf-8"))["graphs"]
        if (record["source_repo"], record["source_commit"], record["source_path"]) == (repo, commit, source_path)
    ]
    if len(matches) > 1:
        raise ValueError("duplicate dependency graph source identity")
    return matches[0] if matches else None


def replacements(source: Path, record: dict[str, Any], *, root: Path = ROOT) -> dict[str, bytes]:
    """Verify and return an entire registered npm declaration and lock pair.

    Parameters
    ----------
    source : Path
        Directory containing the original pinned declaration and lock.
    record : dict
        Graph registration with original and replacement digests and the
        approved direct dependency changes.
    root : Path
        Checkout containing the registered replacement files.

    Returns
    -------
    dict of str to bytes
        Verified LF-normalized replacement bytes, indexed by package filename.

    Raises
    ------
    OSError
        If a required source or replacement cannot be read.
    ValueError
        If the pair, digests, allowed changes, or npm lock declarations differ.
    """
    if set(record["files"]) != {"package.json", "package-lock.json"}:
        raise ValueError("dependency graph must replace the complete declaration/lock pair")
    result = {}
    original_package_bytes = b""
    for name, evidence in record["files"].items():
        original = checked_path(source, name).read_bytes()
        # Raw upstream Git bytes are LF; allow CRLF checkout representation only.
        original = original.replace(b"\r\n", b"\n")
        if hashlib.sha256(original).hexdigest() != evidence["source_sha256"]:
            raise ValueError(f"dependency graph original changed: {name}")
        if name == "package.json":
            original_package_bytes = original
        content = checked_path(root, evidence["replacement_path"]).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(content).hexdigest() != evidence["replacement_sha256"]:
            raise ValueError(f"qualified dependency graph changed: {name}")
        result[name] = content
    original_package = json.loads(original_package_bytes.decode("utf-8"))
    package = json.loads(result["package.json"])
    expected = {**original_package, "dependencies": {**original_package["dependencies"], **record["direct_floors"]}}
    if package != expected:
        raise ValueError("dependency floor changes unrelated package declarations")
    lock = json.loads(result["package-lock.json"])
    if lock["lockfileVersion"] != 3 or lock["packages"][""]["dependencies"] != package["dependencies"]:
        raise ValueError("dependency graph declaration/lock mismatch")
    return result


def for_entry(entry: dict[str, Any], source: Path, *, root: Path = ROOT) -> dict[str, bytes]:
    """Resolve the replacement files declared by a locked catalog entry.

    Parameters
    ----------
    entry : dict
        Locked source identity and optional graph identifier.
    source : Path
        Directory containing the pinned source package.
    root : Path
        Checkout containing the registry and replacement files.

    Returns
    -------
    dict of str to bytes
        Verified replacements, or an empty mapping when the entry has no graph.

    Raises
    ------
    ValueError
        If the declared graph is missing or disagrees with the entry identity.
    """
    record = graph_for(entry["source_repo"], entry["commit_sha"], entry["source_path"], root=root)
    if entry.get("dependency_graph") is None:
        return {}
    if record is None or entry["dependency_graph"] != record["id"]:
        raise ValueError("dependency graph metadata differs from declared policy")
    return replacements(source, record, root=root)


def validate_mirror(entry: dict[str, Any], mirror: Path, *, root: Path = ROOT) -> None:
    """Verify the complete registered package pair in an installed mirror.

    Parameters
    ----------
    entry : dict
        Locked source identity and optional graph identifier. Entries without
        a graph require no package pair verification.
    mirror : Path
        Directory containing the mirrored skill package.
    root : Path
        Checkout containing the registry and replacement files.

    Raises
    ------
    OSError
        If a required mirror or replacement file cannot be read.
    ValueError
        If the graph registration or file digests differ from the mirror.
    """
    if entry.get("dependency_graph") is None:
        return
    record = graph_for(entry["source_repo"], entry["commit_sha"], entry["source_path"], root=root)
    if record is None or record["id"] != entry["dependency_graph"]:
        raise ValueError("mirror dependency graph is not declared for this source")
    if set(record["files"]) != {"package.json", "package-lock.json"}:
        raise ValueError("mirror dependency graph must bind the complete package pair")
    for name, evidence in record["files"].items():
        for path in (checked_path(root, evidence["replacement_path"]), checked_path(mirror, name)):
            content = path.read_bytes().replace(b"\r\n", b"\n")
            if hashlib.sha256(content).hexdigest() != evidence["replacement_sha256"]:
                raise ValueError(f"mirror dependency graph differs from qualified bytes: {name}")
