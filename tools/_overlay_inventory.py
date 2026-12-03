"""Verify maintained file inventories against committed payloads."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from pathlib import PurePosixPath
from typing import Any

from _lib_b.source_identity import require_unique
from _trial_protocol import relative_path
from build_catalog import sha256_normalized_bytes

MANIFEST_PATH = "data/improved_skills_manifest.json"


def has_supported_manifest_version(manifest: Any) -> bool:
    """Validate the manifest version used by checkout and committed package modes.

    Parameters
    ----------
    manifest : Any
        Decoded overlay manifest.

    Returns
    -------
    bool
        Whether the manifest declares the supported integer version.
    """
    if not isinstance(manifest, dict):
        return False
    version = manifest.get("manifest_version")
    return type(version) is int and version == 1


def canonical_package_path(name: Any) -> bool:
    """Check whether a package path uses the canonical relative POSIX form.

    Parameters
    ----------
    name : Any
        Manifest path value to validate.

    Returns
    -------
    bool
        Whether the value is a nonempty, canonical relative file path.
    """
    if not isinstance(name, str):
        return False
    path = PurePosixPath(name)
    return (
        bool(path.parts)
        and "\x00" not in name
        and "\\" not in name
        and ":" not in name
        and not path.is_absolute()
        and path.as_posix() == name
        and ".." not in path.parts
    )


def committed_overlay(manifest: Any, skill_id: str) -> dict[str, Any]:
    """Resolve a selected record and its declared committed inventory.

    Parameters
    ----------
    manifest : Any
        Decoded versioned overlay manifest from the target Git revision.
    skill_id : str
        Exact catalog ID of the requested overlay.

    Returns
    -------
    dict[str, Any]
        The selected overlay record with its validated file declarations.

    Raises
    ------
    ValueError
        If the version, selection, paths, or package inventory are invalid.
    """
    if not has_supported_manifest_version(manifest):
        raise ValueError("unsupported overlay manifest version")
    item = require_unique(manifest["skills"], "skill_id", skill_id, f"Overlay {skill_id!r}")
    overlay = relative_path(item["overlay_path"])
    original = relative_path(item["original_path"])
    prefix = overlay + "/"
    declared = item.get("package_file_sha256")
    if (
        not isinstance(declared, dict)
        or "SKILL.md" not in declared
        or any(
            not canonical_package_path(name) or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
            for name, digest in declared.items()
        )
    ):
        raise ValueError(f"{skill_id}: complete recorded package file hashes required")
    if not original.startswith(prefix) or original.removeprefix(prefix) not in declared:
        raise ValueError(f"{skill_id}: original provenance must be a declared package file")
    return item


def verified_overlay_files(
    item: dict[str, Any], entries: Iterable[tuple[str, str, str, bytes]]
) -> Iterator[tuple[str, str, str, bytes]]:
    """Verify normalized identities and yield the original Git payloads.

    Parameters
    ----------
    item : dict[str, Any]
        Selected committed overlay record with a validated inventory.
    entries : Iterable[tuple[str, str, str, bytes]]
        Git snapshot entries containing the path, mode, blob ID and bytes.

    Yields
    ------
    tuple[str, str, str, bytes]
        Verified entries in their incoming order with identical payload bytes.

    Raises
    ------
    ValueError
        If a Git entry or its normalized hash differs from the inventory.
    """
    skill_id = item["skill_id"]
    prefix = item["overlay_path"] + "/"
    declared = item["package_file_sha256"]
    seen: set[str] = set()
    for path, mode, blob, data in entries:
        name = path.removeprefix(prefix)
        if name == path or name not in declared or name in seen:
            raise ValueError(f"{skill_id}: committed package inventory differs from the manifest")
        if sha256_normalized_bytes(data) != declared[name]:
            raise ValueError(f"{skill_id}: committed package bytes differ from the normalized digest for {name}")
        seen.add(name)
        yield path, mode, blob, data
    if seen != declared.keys():
        raise ValueError(f"{skill_id}: committed package inventory differs from the manifest")
