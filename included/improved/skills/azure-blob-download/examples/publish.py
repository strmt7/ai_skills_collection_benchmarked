"""Verify a staged file before replacing a destination in a caller-owned directory."""

import hashlib
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import IO


@contextmanager
def verified_destination(target: Path, *, expected_sha256: str) -> Iterator[IO[bytes]]:
    """Replace target on success. Supply the intended version's SHA-256 hex digest."""
    digest = expected_sha256.lower()
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("Expected a SHA-256 hex digest")
    target = target.absolute()
    staged = None
    try:
        with NamedTemporaryFile(dir=target.parent, delete=False) as stream:
            staged = Path(stream.name)
            yield stream
        with staged.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != digest:
                raise OSError("Downloaded file differs from the expected version")
        staged.replace(target)
    except BaseException:
        if staged is not None:
            staged.unlink(missing_ok=True)
        raise
