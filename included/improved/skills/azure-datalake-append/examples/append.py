"""Append bounded chunks to an existing file under exclusive write ownership."""

from collections.abc import Iterable
from typing import TypedDict

from azure.storage.filedatalake import DataLakeFileClient


class _WriteOptions(TypedDict, total=False):
    lease: str


def append_chunks(file: DataLakeFileClient, start: int, chunks: Iterable[bytes], *, lease: str | None = None) -> int:
    """Use a held file lease or an external lock and an already verified length."""
    if type(start) is not int:
        raise TypeError("Expected an integer byte offset")
    if start < 0:
        raise ValueError("Expected a nonnegative byte offset")
    options: _WriteOptions = {}
    if lease is not None:
        if not isinstance(lease, str) or not lease.strip():
            raise ValueError("Expected a nonempty file lease ID")
        if file.get_file_properties(lease=lease).size != start:
            raise ValueError("Committed file length differs from the expected start")
        options["lease"] = lease
    end = start
    for data in chunks:
        if not isinstance(data, bytes):
            raise TypeError("Encode chunks before computing offsets")
        if data:
            file.append_data(data=data, offset=end, length=len(data), **options)
            end += len(data)
    if end != start:
        file.flush_data(end, **options)
    return end
