"""Copy one blob to a fresh caller-owned binary stream."""

from typing import IO

from azure.core import MatchConditions
from azure.storage.blob import ContainerClient


def copy_blob(container: ContainerClient, name: str, destination: IO[bytes], *, etag: str | None = None) -> int:
    """Copy the selected version or the latest blob. Discard output on failure."""
    seekable = destination.seekable()
    if seekable:
        if destination.tell() != 0:
            raise OSError("Expected a stream at position zero")
        if destination.seek(0, 2) != 0:
            destination.seek(0)
            raise OSError("Expected an empty destination")
    if etag is None:
        download = container.download_blob(name)
    else:
        if not etag.strip() or etag.strip() == "*" or "," in etag:
            raise ValueError("Expected one specific blob ETag")
        download = container.download_blob(name, etag=etag, match_condition=MatchConditions.IfNotModified)
    if seekable:
        expected = download.readinto(destination)
        written = destination.tell()
    else:
        expected = download.size
        written = 0
        for chunk in download.chunks():
            if destination.write(chunk) != len(chunk):
                raise OSError("Incomplete blob write")
            written += len(chunk)
    if written != expected:
        raise OSError("Blob download and output lengths disagree")
    return written
