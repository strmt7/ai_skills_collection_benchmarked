"""Check requested npm script names in one explicit package manifest."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _unique(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate key")
    return result


def _invalid_constant(value: str) -> None:
    raise ValueError("Invalid JSON number")


def check(path: Path, names: list[str]) -> dict[str, list[int]]:
    """Return one-based argument positions without printing manifest data."""
    with path.open("rb") as stream:
        raw = stream.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError("Oversized manifest")
    manifest = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique, parse_constant=_invalid_constant)
    if not isinstance(manifest, dict):
        raise ValueError("Expected an object")
    scripts = manifest.get("scripts", {})
    if not isinstance(scripts, dict):
        raise ValueError("Expected a scripts object")
    report: dict[str, list[int]] = {"declared": [], "missing": [], "invalid": []}
    for index, name in enumerate(names, 1):
        command = scripts.get(name)
        if name not in scripts:
            report["missing"].append(index)
        elif not isinstance(command, str) or not command.strip():
            report["invalid"].append(index)
        else:
            report["declared"].append(index)
    return report


def build_parser() -> argparse.ArgumentParser:
    """Accept an explicit package file and one or more exact script names."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("scripts", nargs="+")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Report declarations only. Never invoke the package manager."""
    args = build_parser().parse_args(argv)
    try:
        report = check(args.manifest, args.scripts)
    except (OSError, ValueError, RecursionError):
        print(json.dumps({"error": "Expected a readable UTF-8 package object up to 1 MiB with unique keys"}))
        return 2
    print(json.dumps(report))
    return int(bool(report["missing"] or report["invalid"]))


if __name__ == "__main__":
    raise SystemExit(main())
