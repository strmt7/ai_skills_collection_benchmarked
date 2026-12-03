"""Run pytest and bind its native coverage report to the measured source."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

from defusedxml import ElementTree as ET
from validate_coverage_bundle import (
    LANE_PATTERN,
    ROOT,
    SHARD_RECEIPT,
    git_output,
    inspect_report,
    shard_receipt,
    source_revision,
)


def snapshot_sources(root: Path) -> tuple[str, dict[str, str]]:
    """Capture the exact Python tooling inputs for a coverage lane.

    Parameters
    ----------
    root : Path
        Git checkout with its tracked `tools/` files at the measured commit.

    Returns
    -------
    tuple
        Collection commit and repository-relative Python source SHA-256 map.

    Raises
    ------
    OSError
        If a source file cannot be read.
    ValueError
        If the tooling differs from the commit or contains no tracked Python.
    subprocess.SubprocessError
        If the required Git operations fail.
    """
    revision = source_revision(root)
    if git_output(root, "diff", "--no-ext-diff", "--name-only", revision, "--", "tools/"):
        raise ValueError("coverage measurement requires an unchanged tools checkout")
    files = git_output(root, "ls-tree", "-rz", "--name-only", revision, "--", "tools/")
    sources = {
        name: hashlib.sha256((root / name).read_bytes()).hexdigest()
        for name in files.decode("utf-8").split("\0")
        if name.endswith(".py")
    }
    if not sources:
        raise ValueError("no tracked Python tooling sources to measure")
    return revision, sources


def measure(root: Path, directory: Path, lane: str, pytest_args: Sequence[str]) -> int:
    """Run one coverage lane and bind successful XML to its source inputs.

    Parameters
    ----------
    root : Path
        Git checkout where pytest runs and the tooling inputs are measured.
    directory : Path
        New directory for coverage data, XML and the producer receipt.
    lane : str
        Measurement label within the allowed lane naming pattern.
    pytest_args : Sequence[str]
        Options and test selectors passed to pytest before coverage options.

    Returns
    -------
    int
        Zero after the receipt is written or the nonzero pytest exit status.

    Raises
    ------
    OSError
        If a file or output directory cannot be read or written.
    ValueError
        If the lane is invalid, the measured sources change, or the coverage
        report disagrees with the source snapshot.
    """
    if not LANE_PATTERN.fullmatch(lane):
        raise ValueError(f"invalid coverage matrix lane: {lane!r}")
    revision, sources = snapshot_sources(root)
    directory.mkdir(parents=True)
    report = directory / "coverage.xml"
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            *pytest_args,
            "--cov=tools",
            "--cov-report=term-missing:skip-covered",
            f"--cov-report=xml:{report}",
        ],
        cwd=root,
        env={**os.environ, "COVERAGE_FILE": str(directory / ".coverage")},
        check=False,
    )
    if run.returncode:
        return run.returncode
    if snapshot_sources(root) != (revision, sources):
        raise ValueError("the tooling revision or sources changed during pytest")
    measurement = inspect_report(root, report, directory)
    if any(sources.get(name) != digest for name, digest in measurement["source_sha256"].items()):
        raise ValueError("the report references sources absent from the producer snapshot")
    receipt = shard_receipt(revision, lane, measurement)
    with (directory / SHARD_RECEIPT).open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Define the coverage producer interface."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--lane", required=True)
    parser.add_argument("--pytest-args", nargs=argparse.REMAINDER, default=())
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run a coverage lane and return its command status.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments without the script name. None reads the process
        argument list.

    Returns
    -------
    int
        Pytest's exit status, or one for reported setup and report errors.
        Argument parsing uses argparse's usual exit behavior.
    """
    args = build_parser().parse_args(argv)
    try:
        return measure(args.root.resolve(), args.directory.resolve(), args.lane, args.pytest_args)
    except (OSError, ValueError, KeyError, ET.ParseError, subprocess.SubprocessError) as error:
        print(f"Coverage producer failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
