"""Verify a nonempty committed tail under a held file lease or external lock."""

import hashlib
import re

from azure.core import MatchConditions
from azure.storage.filedatalake import DataLakeFileClient


def verify_tail(
    file: DataLakeFileClient, start: int, end: int, *, expected_sha256: str, lease: str | None = None
) -> int:
    """Return the verified end offset. Never append, flush or retry on a mismatch."""
    if type(start) is not int or type(end) is not int or not 0 <= start < end:
        raise ValueError("Expected a nonempty byte interval [start, end)")
    if not re.fullmatch(r"[a-fA-F0-9]{64}", expected_sha256):
        raise ValueError("Expected the SHA-256 hex digest of the intended append")
    if lease is not None and not lease.strip():
        raise ValueError("Expected a nonempty file lease ID")

    properties = file.get_file_properties(lease=lease)
    if properties.size != end:
        raise OSError("Committed length differs from the intended end")
    etag = properties.etag
    if not etag or etag.strip() in {"", "*"}:
        raise OSError("Expected a specific ETag for the committed file")
    stream = file.download_file(
        offset=start,
        length=end - start,
        lease=lease,
        etag=etag,
        match_condition=MatchConditions.IfNotModified,
    )
    digest = hashlib.sha256()
    received = 0
    for chunk in stream.chunks():
        received += len(chunk)
        digest.update(chunk)
    if received != end - start or digest.hexdigest() != expected_sha256.lower():
        raise OSError("Committed tail differs from the intended append")
    return end
