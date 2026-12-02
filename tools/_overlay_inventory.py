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


def canonical_package_path(name: Any) -> bool:
    if not isinstance(name, str):
        return False
    path = PurePosixPath(name)
    return (
        "\\" not in name
        and ":" not in name
        and not path.is_absolute()
        and path.as_posix() == name
        and ".." not in path.parts
    )


def committed_overlay(manifest: Any, skill_id: str) -> dict[str, Any]:
    """Resolve the selected record and its declared committed inventory."""
    if not isinstance(manifest, dict) or manifest.get("manifest_version") != 1:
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
    """Check normalized identities while yielding the untouched Git payloads."""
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
