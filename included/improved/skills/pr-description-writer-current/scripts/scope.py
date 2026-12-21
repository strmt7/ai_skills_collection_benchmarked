"""Report Git comparison scope without printing paths, subjects or patches."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter


def _git(*args: str) -> bytes:
    return subprocess.run(
        ["git", "--no-optional-locks", *args],
        check=True,
        capture_output=True,
        stdin=subprocess.DEVNULL,
        timeout=30,
    ).stdout


def _commit(value: str) -> str:
    if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", value):
        raise ValueError("Expected a full lowercase commit ID")
    if _git("rev-parse", "--verify", "--end-of-options", value + "^{commit}").strip() != value.encode():
        raise ValueError("Expected the commit itself")
    return value


def scope(base: str, head: str) -> dict[str, object]:
    """Count changes from the unique merge base and commits unique to the head."""
    base, head = _commit(base), _commit(head)
    if _git("rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError("Complete the local history first")
    bases = _git("merge-base", "--all", base, head).splitlines()
    if len(bases) != 1:
        raise ValueError("A unique merge base is required")
    start = bases[0].decode("ascii")
    changes = _git(
        "diff",
        "--no-ext-diff",
        "--no-textconv",
        "--ignore-submodules=none",
        "--no-renames",
        "--name-status",
        "-z",
        start,
        head,
        "--",
    )
    fields = changes.split(b"\0")
    if fields.pop() or len(fields) % 2:
        raise ValueError("Incomplete change list")
    counts = Counter(status.decode("ascii") for status in fields[::2])
    return {
        "base": base,
        "head": head,
        "merge_base": start,
        "head_only_commits": int(_git("rev-list", "--count", base + ".." + head, "--")),
        "changed_paths": counts.total(),
        "status_counts_without_renames": dict(sorted(counts.items())),
    }


def build_parser() -> argparse.ArgumentParser:
    """Parse two immutable commit IDs in target and proposed order."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("head")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Print a scope report, or stop if the comparison cannot be established."""
    args = build_parser().parse_args(argv)
    try:
        report = scope(args.base, args.head)
    except (OSError, ValueError, subprocess.SubprocessError):
        print("Check Git, both full commit IDs, complete history and a unique merge base.", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
