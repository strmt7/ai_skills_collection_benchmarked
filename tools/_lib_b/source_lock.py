"""Shared envelope and checkout bindings for generated source locks."""

from __future__ import annotations

import copy
import os
import re
from pathlib import Path
from typing import Any, TypeGuard

LEGACY_VERSION = 1
LOCK_VERSION = 2
HASH_ALGORITHM = "sha256"
GIT_OBJECT_ID = re.compile(r"[0-9a-f]{40}")
SKILL_SHA256 = re.compile(r"[0-9a-f]{64}")
ENV_SOURCE_ROOT = "AI_SKILL_SOURCE_ROOT"
LOCAL_CONTEXT_FIELDS = ("source_root", "unused_staged_source_dirs")
GITHUB_HTTPS = "https://github.com/"
GITHUB_ORIGIN = re.compile(
    r"(?:https://github\.com/|ssh://git@github\.com/|git@github\.com:)([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)"
)
CHECKOUT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
WINDOWS_DEVICE = re.compile(r"(?:aux|con|nul|prn|com[1-9]|lpt[1-9])(?:\..*)?", re.IGNORECASE)


def metadata_errors(lock: dict[str, Any]) -> list[str]:
    """Collect version and envelope errors for a parsed source lock.

    Parameters
    ----------
    lock : dict
        Parsed source lock object.

    Returns
    -------
    list of str
        Envelope errors in check order. An empty list means the envelope passed.
    """
    errors = []
    version = lock.get("lock_version")
    if type(version) is not int or version not in (LEGACY_VERSION, LOCK_VERSION):
        errors.append(f"unsupported lock_version: expected {LEGACY_VERSION} or {LOCK_VERSION}, got {version!r}")
    if lock.get("hash_algorithm") != HASH_ALGORITHM:
        errors.append(f"unsupported hash_algorithm: expected {HASH_ALGORITHM!r}, got {lock.get('hash_algorithm')!r}")
    sources = lock.get("sources")
    if not isinstance(sources, list) or not sources:
        errors.append("sources must be a non-empty list")
    local_fields = [name for name in LOCAL_CONTEXT_FIELDS if name in lock]
    if version == LOCK_VERSION and local_fields:
        errors.append(f"portable source lock contains local fields: {', '.join(local_fields)}")
    if version == LEGACY_VERSION and "unused_staged_source_dirs" in lock:
        unused = lock["unused_staged_source_dirs"]
        if not isinstance(unused, list) or any(not isinstance(name, str) for name in unused):
            errors.append("unused_staged_source_dirs must be a list of directory names")
    return errors


def is_checkout_name(value: object) -> TypeGuard[str]:
    """Check whether a value names one portable staged checkout directory.

    Parameters
    ----------
    value : object
        Unvalidated local_dir field from the source lock.

    Returns
    -------
    bool
        True for a supported single-component directory name.
    """
    return (
        isinstance(value, str)
        and CHECKOUT_NAME.fullmatch(value) is not None
        and not value.endswith(".")
        and WINDOWS_DEVICE.fullmatch(value) is None
    )


def canonical_origin(repo: str) -> str:
    """Render a repository name as a canonical GitHub HTTPS origin.

    Parameters
    ----------
    repo : str
        GitHub owner and repository name without a URL prefix.

    Returns
    -------
    str
        HTTPS origin with the .git suffix.
    """
    return f"{GITHUB_HTTPS}{repo}.git"


def normalize_origin(value: object) -> str | None:
    """Normalize a supported public GitHub origin spelling.

    Parameters
    ----------
    value : object
        Raw origin from Git configuration or a legacy lock.

    Returns
    -------
    str or None
        Canonical HTTPS GitHub origin, or None for an unsupported value.
    """
    match = GITHUB_ORIGIN.fullmatch(value) if isinstance(value, str) else None
    if match is None:
        return None
    repo = match[1].removesuffix(".git")
    if any(part in {"", ".", ".."} for part in repo.split("/")):
        return None
    return canonical_origin(repo)


def portable_lock(lock: object) -> dict[str, Any]:
    """Convert a supported source lock into an independent portable copy.

    Parameters
    ----------
    lock : object
        Version 1 or 2 source lock parsed from JSON.

    Returns
    -------
    dict
        Version 2 lock with local context removed and legacy origins normalized.

    Raises
    ------
    ValueError
        If the envelope or a required legacy origin is invalid.
    """
    if not isinstance(lock, dict):
        raise ValueError("source lock must be an object")
    errors = metadata_errors(lock)
    if errors:
        raise ValueError("; ".join(errors))
    result = copy.deepcopy({key: value for key, value in lock.items() if key not in LOCAL_CONTEXT_FIELDS})
    if lock["lock_version"] == LEGACY_VERSION:
        for row in result["sources"]:
            origin = normalize_origin(row.get("origin_url")) if isinstance(row, dict) else None
            if origin is None:
                raise ValueError("legacy source lock requires a public GitHub origin for every source")
            row["origin_url"] = origin
    result["lock_version"] = LOCK_VERSION
    return result


def require_checkout_root(checkout: Path, git_root: str) -> None:
    """Verify that a staged checkout is the worktree root reported by Git.

    Parameters
    ----------
    checkout : Path
        Declared staged directory.
    git_root : str
        Output of Git's top-level path query.

    Raises
    ------
    ValueError
        If the two resolved paths differ.
    """
    if Path(git_root).resolve() != checkout.resolve():
        raise ValueError(f"source checkout root differs from staged directory: {checkout}")


def resolve_source_root(explicit: str | None) -> Path | None:
    """Resolve the selected source checkout root.

    Parameters
    ----------
    explicit : str or None
        User-supplied path. None defers to the AI_SKILL_SOURCE_ROOT variable.

    Returns
    -------
    Path or None
        Absolute path with a user-home prefix expanded, or None for offline
        validation when no root is configured.

    Raises
    ------
    ValueError
        If an explicit root is empty.
    """
    if explicit == "":
        raise ValueError("--source-root must name a directory")
    value = explicit if explicit is not None else os.environ.get(ENV_SOURCE_ROOT)
    return Path(value).expanduser().resolve() if value else None
