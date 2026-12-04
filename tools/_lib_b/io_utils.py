"""Deterministic serialization and atomic replacement for generated files.

Writes stage UTF-8 bytes beside the target, flush the temporary file and
replace the destination in one operation. File synchronization is best effort.
Callers that coordinate several related outputs manage their own publication.
"""

from __future__ import annotations

import contextlib
import json
import os
import stat
from pathlib import Path
from time import sleep
from typing import Any
from uuid import uuid4


def _replace_file(source: Path, target: Path) -> None:
    # Windows can temporarily reject an atomic rename during another rename or open.
    for delay in (0.01, 0.03, 0.09):
        try:
            os.replace(source, target)
            return
        except PermissionError as error:
            if getattr(error, "winerror", None) not in {5, 32, 33}:
                raise
            sleep(delay)
    os.replace(source, target)


def _atomic_write_bytes(path: Path, data: bytes, *, mode: int | None = None) -> None:
    """Stage and replace one complete artifact on the same filesystem.

    Parameters
    ----------
    path : Path
        Destination, with missing parent directories created as needed.
    data : bytes
        Complete artifact bytes to stage.
    mode : int or None
        Explicit file permissions. None preserves an existing regular file's
        permissions on POSIX and uses normal creation permissions otherwise.

    Raises
    ------
    OSError
        If staging, writing or replacing the destination fails.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    if mode is None and os.name != "nt":
        with contextlib.suppress(FileNotFoundError):
            existing = path.lstat().st_mode
            if stat.S_ISREG(existing):
                mode = existing & 0o777
    temporary = path.with_name(f".write-{uuid4().hex}.tmp")
    handle = temporary.open("xb")
    try:
        with handle:
            if mode is not None:
                temporary.chmod(mode)
            if handle.write(data) != len(data):
                raise OSError(f"Incomplete staged write for {path.name}")
            handle.flush()
            # Some filesystems do not support fsync.
            with contextlib.suppress(OSError):
                os.fsync(handle.fileno())
        _replace_file(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def write_bytes(path: Path, data: bytes) -> None:
    """Stage exact binary data before replacing a generated file.

    Parameters
    ----------
    path : Path
        Destination path. Missing parent directories are created. Existing
        links continue to point to the replaced destination.
    data : bytes
        Complete generated artifact bytes.

    Raises
    ------
    OSError
        If the destination cannot be resolved, staged, or replaced.
    """
    try:
        destination = path.resolve()
    except RuntimeError as error:
        raise OSError(f"Cannot resolve output path: {path}") from error
    try:
        existing = destination.stat().st_mode
    except FileNotFoundError:
        mode = None
    else:
        if not stat.S_ISREG(existing):
            path.write_bytes(data)
            return
        mode = existing & 0o777 if os.name != "nt" else None
    _atomic_write_bytes(destination, data, mode=mode)


def dumps_deterministic(data: Any) -> str:
    """Serialize a value as deterministic JSON.

    Parameters
    ----------
    data : object
        Value accepted by json.dumps.

    Returns
    -------
    str
        JSON with two-space indentation, sorted keys, visible Unicode text
        and a final line feed.

    Raises
    ------
    TypeError
        If the input contains an unsupported value or incompatible key types.
    ValueError
        If the input contains a circular reference.
    """
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def write_json(path: Path, data: Any) -> None:
    """Atomically replace a generated JSON file.

    Parameters
    ----------
    path : Path
        Destination path. Missing parent directories are created and existing
        regular file permissions are preserved on POSIX.
    data : object
        Value accepted by dumps_deterministic and encoded as UTF-8.

    Raises
    ------
    OSError
        If staging or replacing the destination fails.
    TypeError
        If data cannot be serialized as deterministic JSON.
    ValueError
        If data is circular or cannot be encoded as UTF-8.
    """
    _atomic_write_bytes(path, dumps_deterministic(data).encode("utf-8"))


def write_text(path: Path, text: str) -> None:
    """Atomically replace a generated UTF-8 text file.

    Parameters
    ----------
    path : Path
        Destination path. Missing parent directories are created and existing
        regular file permissions are preserved on POSIX.
    text : str
        File contents. CRLF and bare CR become LF.

    Raises
    ------
    OSError
        If staging or replacing the destination fails.
    UnicodeEncodeError
        If text cannot be encoded as UTF-8.
    """
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    _atomic_write_bytes(path, normalized.encode("utf-8"))


def read_json(path: Path) -> Any:
    """Load a UTF-8 JSON file.

    Parameters
    ----------
    path : Path
        Existing JSON file.

    Returns
    -------
    object
        The decoded Python value.

    Raises
    ------
    OSError
        If the file cannot be read.
    UnicodeDecodeError
        If the file is not valid UTF-8.
    json.JSONDecodeError
        If the file is not valid JSON.
    """
    return json.loads(path.read_text(encoding="utf-8"))


def as_relative_posix(path: Path, root: Path) -> str:
    """Resolve an emitted path relative to its collection root.

    Parameters
    ----------
    path : Path
        File or directory name to resolve.
    root : Path
        Containing directory used to remove the host-specific prefix.

    Returns
    -------
    str
        Resolved relative path using forward slashes.

    Raises
    ------
    ValueError
        If the resolved path is outside the root.
    """
    return path.resolve().relative_to(root.resolve()).as_posix()
