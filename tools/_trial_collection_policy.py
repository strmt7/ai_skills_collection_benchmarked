"""Portable path identities, resource limits and scope rules for task workspaces."""

from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import Any

BOUNDS = {
    "max_files": 16384,
    "max_directories": 16384,
    "max_depth": 128,
    "max_file_bytes": 8 * 1024**2,
    "max_total_bytes": 512 * 1024**2,
    "max_total_path_bytes": 4 * 1024**2,
    "timeout_seconds": 300,
}
VERSIONED_FILE_LIMITS = {2: 24_576, 3: 69_632}
CACHE_NAMES = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
ROOT_EXCLUSIONS = {".trial-profile": "agent_runtime_profile", ".git": "repository_metadata"}


def default_collection_policy() -> dict[str, Any]:
    """Return a fresh unversioned policy for a small local capture.

    Returns
    -------
    dict
        All resource limits and a fresh list of admitted cache exclusions.
    """
    return {
        "max_files": 2048,
        "max_directories": 2048,
        "max_depth": 32,
        "max_file_bytes": 8 * 1024**2,
        "max_total_bytes": 64 * 1024**2,
        "max_total_path_bytes": 4 * 1024**2,
        "timeout_seconds": 60,
        "excluded_directory_names": sorted(CACHE_NAMES),
    }


def collection_policy(value: Any) -> dict[str, Any]:
    """Validate and copy an explicit capture policy.

    Parameters
    ----------
    value : object
        Complete policy with resource limits, cache exclusions and an optional
        integer policy version. Booleans are invalid as limits or versions.

    Returns
    -------
    dict
        Validated limits, the declared version when present and a fresh list
        of admitted cache exclusions in their declared order.

    Raises
    ------
    ValueError
        If a field is missing or unknown, an exclusion is unsupported or
        repeated, or a limit falls outside the declared version's bounds.
    """
    fields = set(BOUNDS) | {"excluded_directory_names"}
    if not isinstance(value, dict) or set(value) not in (fields, fields | {"policy_version"}):
        raise ValueError("collection policy must declare every resource limit and cache exclusion")
    versioned = "policy_version" in value
    bounds = BOUNDS
    if versioned:
        version = value["policy_version"]
        if type(version) is not int or version not in VERSIONED_FILE_LIMITS:
            raise ValueError("collection policy version is unsupported")
        bounds = {**BOUNDS, "max_files": VERSIONED_FILE_LIMITS[version]}
    if any(type(value[key]) is not int or not 0 < value[key] <= bound for key, bound in bounds.items()):
        raise ValueError("collection limits must be positive integers within the admitted bounds")
    names = value["excluded_directory_names"]
    if (
        not isinstance(names, list)
        or any(not isinstance(name, str) or name not in CACHE_NAMES for name in names)
        or len(names) != len(set(names))
    ):
        raise ValueError("collection cache exclusions must be distinct admitted directory names")
    policy = {**{key: value[key] for key in BOUNDS}, "excluded_directory_names": list(names)}
    if versioned:
        policy["policy_version"] = value["policy_version"]
    return policy


def excluded_directory(relative: str, policy: dict[str, Any]) -> str | None:
    """Find the exclusion reason for a relative directory.

    Parameters
    ----------
    relative : str
        Relative POSIX directory path. Fixed runtime exclusions apply only to
        a path directly under the workspace root.
    policy : dict
        Validated collection policy specifying the admitted cache exclusions.

    Returns
    -------
    str or None
        Reason for the fixed runtime root or declared cache exclusion, when
        one applies. Path matching uses case folding.
    """
    parts = relative.split("/")
    if len(parts) == 1 and parts[0].casefold() in ROOT_EXCLUSIONS:
        return ROOT_EXCLUSIONS[parts[0].casefold()]
    if parts[-1].casefold() in policy["excluded_directory_names"]:
        return "declared_generated_cache"
    return None


def scope_allows(relative: str, scopes: list[str]) -> bool:
    """Check a path against the exact files and directory scopes.

    Parameters
    ----------
    relative : str
        Workspace-relative path to check.
    scopes : list[str]
        File paths or directory prefixes with their trailing slash.

    Returns
    -------
    bool
        Whether a case-folded file or directory match exists.
    """
    name = relative.casefold()
    return any(
        name.startswith(scope.casefold()) if scope.endswith("/") else name == scope.casefold() for scope in scopes
    )


def relative_path(value: Any, *, workspace: bool = False) -> str:
    """Require canonical paths with the same file identity on supported hosts."""
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError("trial paths must be canonical relative POSIX paths")
    path = PurePosixPath(value)
    if (
        not path.parts
        or path.is_absolute()
        or path.as_posix() != value
        or any(part in {".", ".."} for part in path.parts)
    ):
        raise ValueError("trial paths must be canonical relative POSIX paths")
    for part in path.parts:
        if (
            part.endswith((".", " "))
            or any(ord(char) < 32 or char in '<>:"|?*' for char in part)
            or re.fullmatch(
                r"(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[1-9¹²³])", part.split(".")[0].rstrip(), re.I
            )
        ):
            raise ValueError("trial paths must have portable file identities")
    if workspace and path.parts[0].casefold() in {
        ".git",
        ".agents",
        ".codex",
        ".trial-profile",
        "agents.md",
        "agents.override.md",
    }:
        raise ValueError("trial workspace paths must not introduce agent context or profiles")
    return value
