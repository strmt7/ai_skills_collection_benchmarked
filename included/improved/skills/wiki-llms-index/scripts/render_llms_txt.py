"""Render a local documentation index from a UTF-8 JSON manifest."""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import unquote, urlsplit

MANIFEST_LIMIT = 1024**2
EXPANSION_LIMIT = 4 * 1024**2
DETAIL_HEADING = re.compile(r"^#{1,6}(?: |$)")


def _read(path: Path, limit: int) -> bytes:
    if not path.is_file():
        raise ValueError(f"Expected a regular file: {path.name}")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError(f"Input exceeds the byte limit: {path.name}")
    return raw


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError("Duplicate manifest field")
    return value


def _object(value: Any, fields: set[str], label: str) -> dict[str, Any]:
    if not isinstance(value, dict) or value.keys() - fields:
        raise ValueError(f"Expected a {label} object with supported fields")
    return value


def _items(value: Any, label: str) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError(f"Expected a list for {label}")
    return value


def _line(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip().splitlines()) != 1:
        raise ValueError(f"Expected one nonempty line for {label}")
    text = value.strip()
    if any(ord(character) < 32 or ord(character) == 127 for character in text):
        raise ValueError(f"Invalid control character in {label}")
    return text


def _heading(value: Any, label: str) -> str:
    return _line(value, label).replace("\\", "\\\\").replace("#", r"\#")


def _url(base: Path, value: Any) -> str:
    text = _line(value, "URL")
    if any(character.isspace() or character in ("<", ">", "\\") for character in text):
        raise ValueError("URL contains an unescaped character")
    url = urlsplit(text)
    if url.scheme:
        if url.scheme not in {"http", "https"} or not url.hostname or url.username is not None:
            raise ValueError("Use a documentation URL with HTTP or HTTPS")
    else:
        route = unquote(url.path, errors="strict")
        if url.netloc or not route or route.startswith("/") or "\\" in route or ":" in route:
            raise ValueError("Use a relative documentation path")
        if not (base / route).exists():
            raise ValueError(f"Local documentation path does not exist: {text}")
    return text


def _source(base: Path, path: Any) -> Path:
    value = _line(path, "source path")
    relative = PurePosixPath(value)
    if relative.is_absolute() or ".." in relative.parts or "\\" in value or ":" in value:
        raise ValueError("Source paths must be relative to the manifest directory")
    resolved = (base / relative).resolve(strict=True)
    if not resolved.is_relative_to(base):
        raise ValueError("Source files must be inside the manifest directory")
    return resolved


def _body(raw: bytes) -> str:
    lines = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines and lines[0] == "---":
        closing = next((index for index, line in enumerate(lines[1:], 1) if line in {"---", "..."}), None)
        if closing is not None:
            lines = lines[closing + 1 :]
    result = "\n".join(lines).strip("\n")
    if not result.strip():
        raise ValueError("Expanded source is empty")
    return result


def render(manifest: Path, *, full: bool = False) -> str:
    """Render the declared index or its expanded local documentation.

    Parameters
    ----------
    manifest : Path
        UTF-8 JSON input containing the project and ordered link sections.
    full : bool
        Inline declared local source files when true.

    Returns
    -------
    str
        LF-terminated Markdown in manifest order.

    Raises
    ------
    ValueError
        If the input contains an invalid entry or exceeds its byte limit.
    OSError
        If the manifest or a required source file cannot be read.
    """
    document = _object(
        json.loads(_read(manifest, MANIFEST_LIMIT).decode("utf-8-sig"), object_pairs_hook=_pairs),
        {"title", "summary", "details", "sections"},
        "manifest",
    )
    sections = ["# " + _heading(document.get("title"), "title")]
    if "summary" in document:
        sections.append("> " + _line(document["summary"], "summary"))
    for value in _items(document.get("details", []), "details"):
        detail = _line(value, "detail")
        sections.append("\\" + detail if DETAIL_HEADING.match(detail) else detail)
    remaining = EXPANSION_LIMIT
    base = manifest.parent.resolve()
    for value in _items(document.get("sections", []), "sections"):
        section = _object(value, {"title", "links"}, "section")
        title = _heading(section.get("title"), "section title")
        rows = []
        for item in _items(section.get("links"), "links"):
            link = _object(item, {"label", "url", "description", "source"}, "link")
            label = _line(link.get("label"), "link label")
            url = _url(base, link.get("url"))
            description = ""
            if "description" in link:
                description = ": " + _line(link["description"], "link description")
            if full and "source" in link:
                source = _source(base, link["source"])
                raw = _read(source, remaining)
                remaining -= len(raw)
                name = html.escape(source.relative_to(base).as_posix(), quote=True)
                rows.append(f'<doc title="{html.escape(label, quote=True)}" path="{name}">\n{_body(raw)}\n</doc>')
            else:
                escaped = label.replace("\\", "\\\\").replace("[", r"\[").replace("]", r"\]")
                rows.append(f"- [{escaped}](<{html.escape(url, quote=False)}>){description}")
        if rows:
            separator = "\n\n" if full else "\n"
            sections.append("## " + title + "\n\n" + separator.join(rows))
    return "\n\n".join(sections) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Print the complete local documentation index.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments. None reads the process argument list.

    Returns
    -------
    int
        Zero after rendering or one after an input or output error.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="UTF-8 JSON documentation manifest")
    parser.add_argument("--full", action="store_true", help="Inline declared local Markdown sources")
    args = parser.parse_args(argv)
    try:
        sys.stdout.buffer.write(render(args.manifest, full=args.full).encode("utf-8"))
    except (OSError, ValueError, RecursionError) as error:
        print(f"Cannot render index. {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
