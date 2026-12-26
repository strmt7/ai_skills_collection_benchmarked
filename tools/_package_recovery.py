"""Recover reviewed upstream Markdown from a verified maintained package."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path
from typing import Any

from _package_citations import MAX_DOCUMENT
from _trial_transcript import strict_json

RECORDS = Path(__file__).resolve().parents[1] / "data/package_recovery.json"


def _restore(original: bytes, record: dict[str, Any]) -> bytes:
    """Apply only reviewed line endings and space insertions, within the pinned output size."""
    size = record.get("upstream_bytes")
    ending = record.get("final_newlines")
    changes = record.get("spaces")
    if type(size) is not int or not 0 < size <= MAX_DOCUMENT or type(ending) is not int or ending not in (0, 1, 2):
        raise ValueError("Invalid source size or ending")
    if not isinstance(changes, list):
        raise ValueError("Expected a list of source spacing changes")

    # Preserve tabs, Unicode line separators and every other non-CRLF byte.
    lines = original.replace(b"\r\n", b"\n").rstrip(b"\n").split(b"\n")
    remaining = size - sum(map(len, lines)) - (len(lines) - 1) - ending
    previous = 0
    for edit in changes:
        if not isinstance(edit, list) or len(edit) != 3 or any(type(value) is not int for value in edit):
            raise ValueError("Invalid source spacing")
        number, leading, trailing = edit
        if not previous < number <= len(lines) or min(leading, trailing) < 0 or not 0 < leading + trailing <= remaining:
            raise ValueError("Invalid source spacing")
        lines[number - 1] = b" " * leading + lines[number - 1] + b" " * trailing
        remaining -= leading + trailing
        previous = number
    if remaining:
        raise ValueError("Recovered Markdown differs in size")
    return b"\n".join(lines) + b"\n" * ending


def recover(archive: zipfile.ZipFile, skills: list[dict[str, Any]], identifier: str) -> tuple[bytes, dict[str, str]]:
    """Bind the selected source to both reviewed byte sequences before publication."""
    records = strict_json(RECORDS.read_bytes())
    record = records.get(identifier) if isinstance(records, dict) else None
    skill = next((item for item in skills if item["id"] == identifier), None)
    if not isinstance(record, dict) or not skill or skill["immutable_source_url"] != record.get("source"):
        raise ValueError("No reviewed recovery for this skill and revision in the package")
    if archive.getinfo(skill["source_entrypoint"]).file_size > MAX_DOCUMENT:
        raise ValueError("Source exceeds the Markdown size limit")
    original = archive.read(skill["source_entrypoint"])
    digest = hashlib.sha256(original).hexdigest()
    if digest != record["catalog_sha256"] and (
        digest != record.get("previous_crlf_sha256")
        or hashlib.sha256(original.replace(b"\r\n", b"\n")).hexdigest() != record["catalog_sha256"]
    ):
        raise ValueError("Preserved source differs from the reviewed catalog copy")

    restored = _restore(original, record)
    blob = hashlib.sha1(f"blob {len(restored)}\0".encode("ascii"), usedforsecurity=False)
    blob.update(restored)
    if (
        hashlib.sha256(restored).hexdigest() != record["upstream_sha256"]
        or blob.hexdigest() != record["upstream_git_blob"]
    ):
        raise ValueError("Recovered Markdown differs from the pinned upstream file")
    receipt = {key: record[key] for key in ("source", "upstream_sha256", "upstream_git_blob")}
    return restored, {**receipt, "catalog_sha256": digest}
