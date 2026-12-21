"""Check a captured GitHub pull request file list without network access or Git."""

import re
from collections.abc import Iterable, Mapping
from typing import Any

_HUNK = re.compile(r"@@ -([0-9]+)(?:,([0-9]+))? \+([0-9]+)(?:,([0-9]+))? @@(?: .*)?")


def _count(row: Mapping[str, Any], key: str) -> int:
    value = row.get(key)
    if type(value) is not int or value < 0:
        raise ValueError(f"Expected a nonnegative integer for {key}")
    return value


def _snapshot(row: Mapping[str, Any]) -> tuple[str, str, str, int, int, int]:
    url = row.get("url")
    if not isinstance(url, str) or not url.strip():
        raise ValueError("Missing pull request API URL")
    revisions = []
    for side in ("base", "head"):
        ref = row.get(side)
        sha = ref.get("sha") if isinstance(ref, Mapping) else None
        if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{40}", sha):
            raise ValueError(f"Missing full {side} revision")
        revisions.append(sha)
    return (
        url,
        revisions[0],
        revisions[1],
        _count(row, "changed_files"),
        _count(row, "additions"),
        _count(row, "deletions"),
    )


def _counts_match(patch: str, additions: int, deletions: int) -> bool:
    """Check hunk spans and aggregate line counts. This cannot verify content identity."""
    old = new = added = removed = 0
    in_hunk = False
    marker_allowed = False
    for line in patch.removesuffix("\n").split("\n"):
        if line.startswith("@@"):
            match = _HUNK.fullmatch(line.removesuffix("\r"))
            if not match or old or new:
                return False
            old = int(match[2] or 1)
            new = int(match[4] or 1)
            in_hunk = True
            marker_allowed = False
        elif line == r"\ No newline at end of file" and marker_allowed:
            marker_allowed = False
        elif in_hunk and line.startswith((" ", "-", "+")):
            old -= line[0] != "+"
            new -= line[0] != "-"
            if old < 0 or new < 0:
                return False
            added += line[0] == "+"
            removed += line[0] == "-"
            marker_allowed = True
        else:
            return False
    return in_hunk and old == new == 0 and added == additions and removed == deletions


def inspect_changes(
    before: Mapping[str, Any], pages: Iterable[Iterable[Mapping[str, Any]]], after: Mapping[str, Any]
) -> dict[str, Any]:
    """Compare PR metadata around pagination and list files needing further evidence.

    Pass decoded PR objects and file pages from the same API URL. Each page
    must contain the original file objects. Paths are compared verbatim.
    """
    snapshot = _snapshot(before)
    if _snapshot(after) != snapshot:
        raise ValueError("Pull request identity, revisions or totals changed. Fetch a fresh file list.")
    url, base, head, expected, additions, deletions = snapshot
    names: set[str] = set()
    absent: list[str] = []
    suspect: list[str] = []
    added = removed = 0
    for page in pages:
        for row in page:
            if not isinstance(row, Mapping):
                raise ValueError("Expected a file record")
            name = row.get("filename")
            if not isinstance(name, str) or not name or name in names:
                raise ValueError("Missing or repeated filename")
            names.add(name)
            plus, minus = _count(row, "additions"), _count(row, "deletions")
            added += plus
            removed += minus
            patch = row.get("patch")
            if patch is None or patch == "":
                absent.append(name)
            elif not isinstance(patch, str) or not _counts_match(patch, plus, minus):
                suspect.append(name)
    return {
        "url": url,
        "base": base,
        "head": head,
        "files_seen": len(names),
        "files_expected": expected,
        "file_count_matches": len(names) == expected,
        "line_totals_match": (added, removed) == (additions, deletions),
        "without_patch": sorted(absent),
        "patch_count_mismatch": sorted(suspect),
    }
