#!/usr/bin/env python3
"""Check a lock against selected project extras in this interpreter without upgrading it."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]


def requirement_lines(text: str) -> list[str]:
    """Exclude generator metadata and resolver provenance, never requirements or hashes."""
    return [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]


def active_report_lines(text: str, environment: Mapping[str, str] | None = None) -> list[str]:
    """Project a universal report lock onto the interpreter used by pip-tools."""
    result = []
    active = True
    for line in requirement_lines(text):
        if line.startswith("--"):
            if active or not line.startswith("--hash="):
                result.append(line)
            continue
        requirement = Requirement(line.removesuffix("\\").rstrip())
        active = requirement.marker is None or requirement.marker.evaluate(environment)
        if active:
            requirement.name = canonicalize_name(requirement.name)
            requirement.marker = None
            continuation = " \\" if line.endswith("\\") else ""
            result.append(f"{requirement}{continuation}")
    return result


def verify(project: Path, lock: Path, extras: tuple[str, ...] = ("test", "lint", "security")) -> dict:
    # Seed the resolver with the actual lock. Resolving an empty output instead
    # silently upgrades dependencies and confuses new releases with stale inputs.
    original = lock.read_bytes()
    reports = extras == ("reports",)
    read_lines = active_report_lines if reports else requirement_lines
    expected = read_lines(original.decode("utf-8"))
    with tempfile.TemporaryDirectory(prefix="skills-lock-check-") as directory:
        candidate = Path(directory) / lock.name
        if reports:
            candidate.write_text(
                "\n".join("    " + line if line.startswith("--hash=") else line for line in expected) + "\n",
                encoding="utf-8",
                newline="\n",
            )
        else:
            candidate.write_bytes(original)
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "piptools",
                "compile",
                "--generate-hashes",
                "--allow-unsafe",
                "--no-emit-index-url",
                "--no-emit-trusted-host",
                *(f"--extra={extra}" for extra in extras),
                f"--output-file={candidate}",
                str(project.resolve()),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=600,
            check=False,
        )
        if result.returncode:
            return {"valid": False, "errors": ["dependency resolver failed"], "diagnostic": result.stderr[-4000:]}
        if lock.read_bytes() != original:
            return {"valid": False, "errors": ["lock changed during verification"]}
        same = expected == read_lines(candidate.read_text(encoding="utf-8"))
        return {"valid": same, "errors": [] if same else ["lock differs from seeded project resolution"]}


def build_parser() -> argparse.ArgumentParser:
    """Declare dependency verification paths and optional project extras.

    Returns
    -------
    ArgumentParser
        Parser for the project, lock, repeatable extras, and output format.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=ROOT / "pyproject.toml")
    parser.add_argument("--lock", type=Path, default=ROOT / "requirements-lock.txt")
    parser.add_argument(
        "--extra", action="append", help="Project extra to verify; repeatable (default: test, lint, security)"
    )
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Resolve the selected project extras and compare with the retained lock.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments, with None using the process arguments.

    Returns
    -------
    int
        Zero for a matching lock and one for reported resolution errors or drift.
    """
    args = build_parser().parse_args(argv)
    try:
        result = verify(args.project, args.lock, tuple(args.extra) if args.extra else ("test", "lint", "security"))
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        result = {"valid": False, "errors": [str(exc)]}
    print(json.dumps(result, sort_keys=True) if args.json else result)
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
