"""Verify maintained file inventories against committed payloads."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Iterator
from pathlib import PurePosixPath
from typing import Any

from _installed_search import MAX_ACTIONS_FILE, procedures
from _lib_b.frontmatter_utils import parse
from _lib_b.source_identity import require_unique
from _trial_protocol import relative_path
from build_catalog import sha256_normalized_bytes
from markdown_it import MarkdownIt

MANIFEST_PATH = "data/improved_skills_manifest.json"
ACTION_PATH = "references/actions.json"
ALLOWED_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}


def check_actions(data: bytes) -> set[str]:
    """Keep package admission consistent with the dependency-free installed reader."""
    if len(data) > MAX_ACTIONS_FILE:
        raise ValueError("Procedure declaration exceeds the installed size limit")
    try:
        return set(procedures(data))
    except (ValueError, RecursionError) as error:
        raise ValueError("Invalid procedure declaration") from error


def check_procedure_names(labels: set[str], body: str) -> None:
    """Every offered procedure must have an exact inline code span in the guide body."""
    mentioned = {
        token.content
        for block in MarkdownIt("commonmark").parse(body)
        if block.type == "inline"
        for token in block.children or ()
        if token.type == "code_inline"
    }
    missing = labels - mentioned
    if missing:
        raise ValueError(f"Procedure names missing from SKILL.md body: {', '.join(sorted(missing))}")


def frontmatter_errors(meta: dict[str, Any], directory: str) -> list[str]:
    """Apply the same maintained-skill contract before refreshing hashes or exporting a wrapper."""
    errors = []
    name = meta.get("name")
    if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) or len(name) > 64:
        errors.append("invalid skill name")
    elif name != directory:
        errors.append("skill name differs from directory")
    description = meta.get("description")
    if not isinstance(description, str) or not description.strip() or len(description) > 1024:
        errors.append("invalid description")
    if meta.keys() - ALLOWED_FIELDS:
        errors.append("unsupported frontmatter fields")
    metadata = meta.get("metadata", {})
    if not isinstance(metadata, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in metadata.items()
    ):
        errors.append("metadata must contain string keys and values")
    if "compatibility" in meta:
        value = meta["compatibility"]
        if not isinstance(value, str) or not value.strip() or len(value) > 500:
            errors.append("compatibility must contain 1 to 500 characters and cannot be blank")
    if "allowed-tools" in meta and not isinstance(meta["allowed-tools"], str):
        errors.append("allowed-tools must be a string")
    return errors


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


def original_bytes_match(item: dict[str, Any], data: bytes) -> bool:
    """Compare the preserved copy before catalog whitespace normalization."""
    return hashlib.sha256(data).hexdigest() == item.get("original_raw_sha256")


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
    original_digest = item.get("original_raw_sha256")
    if not isinstance(original_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", original_digest):
        raise ValueError(f"{skill_id}: missing or invalid original_raw_sha256 in the committed overlay manifest")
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
        If an entry, normalized hash or original byte digest differs from the inventory.
    """
    skill_id = item["skill_id"]
    prefix = item["overlay_path"] + "/"
    declared = item["package_file_sha256"]
    seen: set[str] = set()
    labels: set[str] = set()
    guide = b""
    for path, mode, blob, data in entries:
        name = path.removeprefix(prefix)
        if name == path or name not in declared or name in seen:
            raise ValueError(f"{skill_id}: committed package inventory differs from the manifest")
        if sha256_normalized_bytes(data) != declared[name]:
            raise ValueError(f"{skill_id}: committed package bytes differ from the normalized digest for {name}")
        if path == item["original_path"] and not original_bytes_match(item, data):
            raise ValueError(f"{skill_id}: original provenance bytes differ from the recorded SHA-256")
        if name == ACTION_PATH:
            labels = check_actions(data)
        elif name == "SKILL.md":
            guide = data
        seen.add(name)
        yield path, mode, blob, data
    if seen != declared.keys():
        raise ValueError(f"{skill_id}: committed package inventory differs from the manifest")
    if labels:
        _, body = parse(guide.decode("utf-8"))
        check_procedure_names(labels, body)
