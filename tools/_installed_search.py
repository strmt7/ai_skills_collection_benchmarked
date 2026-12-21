"""Search a verified, extracted skill library offline. Uses only Python's standard library."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from _package_ranking import Document, rank_task, rank_with_overlap

MAX_MANIFEST = 32 * 1024**2
MAX_INSTRUCTIONS = 64 * 1024**2
_ALIAS = r"[a-z0-9]+(?:-[a-z0-9]+)*"


def _unique(items: list[tuple[str, Any]]) -> dict[str, Any]:
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("Repeated key in library manifest")
    return obj


def _read(root: Path, name: str, budget: int) -> bytes:
    path = root / name
    size = path.stat().st_size
    if path.resolve(strict=True) != path or not path.is_file() or size > budget:
        raise ValueError(f"Unexpected library file or size: {name}")
    with path.open("rb") as stream:
        raw = stream.read(size + 1)
    if len(raw) != size:
        raise ValueError("Library file size changed during lookup")
    return raw


def entries(manifest: dict[str, Any]) -> dict[str, dict[str, str]]:
    """Index verified relative paths. Never use an ID as a filename."""
    rows: dict[str, dict[str, str]] = {}
    paths = set()
    for item in manifest["skills"]:
        if not isinstance(item, dict):
            raise ValueError("Invalid skill record")
        key, path = item.get("id"), item.get("entrypoint")
        if (
            not isinstance(key, str)
            or not key
            or key in rows
            or not isinstance(path, str)
            or not re.fullmatch(rf"library/skills/{_ALIAS}/SKILL\.md", path)
            or path in paths
            or path not in manifest["files"]
            or not all(isinstance(item.get(field), str) for field in ("search_name", "search_description", "preview"))
            or len(item["search_name"]) > 256
            or len(item["search_description"]) > 4096
            or not 1 <= len(item["preview"]) <= 144
        ):
            raise ValueError("Invalid or duplicate library entry")
        rows[key] = item
        paths.add(path)
    if not rows:
        raise ValueError("Empty library")
    return rows


def instruction_paths(manifest: dict[str, Any], row: dict[str, str]) -> tuple[str, ...]:
    """Check the installed view first and rank the original checkout text if links changed."""
    name = row["entrypoint"].split("/")[2]
    maintained = manifest["variant"] == "maintained"
    path = row.get("maintained_entrypoint" if maintained else "source_entrypoint")
    folder = f"included/improved/skills/{name}" if maintained else f"sources/{name}"
    if path != f"{folder}/SKILL.md" or path not in manifest["files"]:
        raise ValueError("Unexpected instruction path")
    original = f"{folder}/provenance/checkout/SKILL.md"
    if maintained and ("git_blob" not in manifest["files"][path] or original in manifest["files"]):
        if original not in manifest["files"]:
            raise ValueError("Missing maintained checkout text")
        return path, original
    return (path,)


def _checked(root: Path, manifest: dict[str, Any], path: str, budget: int) -> bytes:
    raw = _read(root, path, budget)
    if hashlib.sha256(raw).hexdigest() != manifest["files"][path]["sha256"]:
        raise ValueError(f"Instruction digest mismatch: {path}")
    return raw


def _documents(root: Path, manifest: dict[str, Any], rows: dict[str, dict[str, str]]) -> Iterator[Document]:
    """Read only the selected variant's verified ranking inputs."""
    remaining = MAX_INSTRUCTIONS
    for key, row in rows.items():
        for path in instruction_paths(manifest, row):
            raw = _checked(root, manifest, path, remaining)
            remaining -= len(raw)
        yield Document(key, row["search_name"], row["search_description"], raw.decode("utf-8"))


def _focused(counts: dict[str, int]) -> bool:
    """Require a name or description hit and a strict majority of distinct task words."""
    scope = counts["scope"]
    return scope > 0 and scope + counts["instructions_only"] > counts["missing"]


def compatibility_footer(note: object) -> bytes:
    """Keep the original compatibility note short and separate from ranking text."""
    if not isinstance(note, str) or not 1 <= len(note) <= 240 or not note.isprintable() or note.strip() != note:
        raise ValueError("Invalid compatibility note")
    return f"\n**Compatibility** {note}\n".encode()


def check_compatibility(raw: bytes, row: dict[str, Any], *, original: bool) -> None:
    """Bind the displayed note to the verified original wrapper."""
    if "compatibility" in row:
        if not original or not raw.endswith(compatibility_footer(row["compatibility"])):
            raise ValueError("Wrapper and compatibility note differ")
    elif original and b"\n**Compatibility** " in raw:
        raise ValueError("Missing compatibility note")


def search(
    root: Path,
    query: str,
    *,
    exact: bool,
    limit: int,
    offset: int | None = None,
    details: bool = False,
    explain: bool = False,
    focused: bool = False,
) -> dict[str, Any]:
    """Return a short list of entrypoints. An unknown ID never falls back to ranking."""
    if offset is not None and (exact or offset < 0):
        raise ValueError("--offset requires --task and a nonnegative count")
    if exact and focused:
        raise ValueError("--focused requires --task")
    if exact and explain:
        raise ValueError("--explain requires --task")
    if not query.strip() or len(query) > 4096 or not 1 <= limit <= 5:
        raise ValueError("Supply 1–4096 characters and a limit from 1 to 5")
    manifest = json.loads(_read(root, "package-manifest.json", MAX_MANIFEST), object_pairs_hook=_unique)
    if (
        not isinstance(manifest, dict)
        or type(manifest.get("routing_version")) is not int
        or manifest["routing_version"] != 3
        or manifest.get("variant") not in ("original", "maintained")
        or not isinstance(manifest.get("skills"), list)
        or not isinstance(manifest.get("files"), dict)
    ):
        raise ValueError("Expected a version 3 library directory")
    rows = entries(manifest)
    start = offset or 0
    end = start + limit
    overlap: dict[str, dict[str, int]] = {}
    if exact:
        keys = [query] if query in rows else []
    elif explain or focused:
        # Filter before pagination so an incidental hit cannot displace an eligible match.
        keys, overlap = rank_with_overlap(_documents(root, manifest, rows), query, limit=len(rows) if focused else end)
        if focused:
            keys = [key for key in keys if _focused(overlap[key])]
    else:
        keys = rank_task(_documents(root, manifest, rows), query)
    matches = []
    for key in keys[start:end]:
        row = rows[key]
        wrapper = _checked(root, manifest, row["entrypoint"], MAX_INSTRUCTIONS)
        check_compatibility(wrapper, row, original=manifest["variant"] == "original")
        scope = {"id": key, "description": row["search_description"]} if details else {"preview": row["preview"]}
        match: dict[str, Any] = {"entrypoint": row["entrypoint"], **scope}
        if "compatibility" in row:
            match["compatibility"] = row["compatibility"]
        if explain:
            match["overlap"] = overlap[key]
        matches.append(match)
    return {"matches": matches, "more": len(keys) > end}


def build_parser() -> argparse.ArgumentParser:
    """Describe the two lookup modes for a local library."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--task", help="Short task description to rank against installed instructions")
    mode.add_argument("--id", help="Exact catalog ID")
    parser.add_argument("--limit", type=int, default=3, help="Return 1 to 5 matches (default 3)")
    parser.add_argument("--offset", type=int, help="Skip this many matching --task results after filtering")
    parser.add_argument(
        "--details", action="store_true", help="Show catalog IDs and full descriptions instead of previews"
    )
    parser.add_argument(
        "--explain",
        action="store_true",
        help="Count distinct task words in the name or description, only in instructions, and missing",
    )
    parser.add_argument(
        "--focused",
        action="store_true",
        help="Require a name or description match and more than half of distinct task words anywhere in the skill",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Search relative to the installed program, independent of the working directory."""
    args = build_parser().parse_args(argv)
    exact = args.id is not None
    try:
        result = search(
            Path(__file__).resolve().parents[2],
            args.id if exact else args.task,
            exact=exact,
            limit=args.limit,
            offset=args.offset,
            details=args.details,
            explain=args.explain,
            focused=args.focused,
        )
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 2
    print(json.dumps(result, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
