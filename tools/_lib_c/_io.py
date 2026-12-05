"""Deterministic, UTF-8 JSON/text IO helpers.

The JSON writer emits sorted-key JSON with a trailing newline. This matches the
format committed across the repository and ensures byte-identical output on
repeated runs (RFC 8785-style canonicalisation is not required here because
the existing repo convention is `sort_keys=True` + 2-space indent + trailing
newline, which `json.dumps` produces deterministically for JSON-native
values).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_json(path: Path) -> Any:
    """Load a UTF-8 JSON document without applying a schema.

    Parameters
    ----------
    path : Path
        Existing JSON file.

    Returns
    -------
    Any
        Decoded JSON value.

    Raises
    ------
    OSError
        If the file cannot be read.
    ValueError
        If the bytes are not valid UTF-8 JSON.
    """
    return json.loads(path.read_text(encoding="utf-8"))


def write_json_canonical(path: Path, data: Any) -> None:
    """Write sorted-key, ASCII-escaped JSON with a trailing line feed.

    Parameters
    ----------
    path : Path
        Destination; missing parent directories are created.
    data : Any
        JSON-serializable data.

    Raises
    ------
    OSError
        If the destination cannot be created or written.
    TypeError
        If the value cannot be serialized as JSON.
    ValueError
        If the value contains circular references.

    Notes
    -----
    Two-space indentation and sorted keys preserve existing artifact bytes.
    This writer replaces contents directly without an atomic publication step.
    """

    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, indent=2, sort_keys=True) + "\n"
    path.write_text(payload, encoding="utf-8", newline="\n")


def read_text(path: Path) -> str:
    """Read UTF-8 text with universal newline decoding.

    Parameters
    ----------
    path : Path
        Existing text file.

    Returns
    -------
    str
        Decoded contents with normalized line endings.

    Raises
    ------
    OSError
        If the file cannot be read.
    UnicodeDecodeError
        If the file is not valid UTF-8.
    """
    return path.read_text(encoding="utf-8")


def write_text(path: Path, content: str) -> None:
    """Write text directly without platform newline translation.

    Parameters
    ----------
    path : Path
        Destination; missing parent directories are created.
    content : str
        Text encoded as UTF-8 without changing existing line endings.

    Raises
    ------
    OSError
        If the destination cannot be created or written.
    UnicodeEncodeError
        If the content cannot be encoded as UTF-8.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
