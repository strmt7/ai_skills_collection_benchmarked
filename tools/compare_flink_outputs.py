"""Compare Flink task output as one integer count per job, independent of row order.

The independently supplied reference must contain at least one job. This is a
separate development comparator, not the upstream verifier or a model score.
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Iterable
from pathlib import Path

ROW = re.compile(r"\(\s*([+-]?[0-9]+)\s*,\s*([0-9]+)\s*\)")


def _parse_rows(lines: Iterable[str], label: str) -> dict[int, int]:
    """Parse an iterable of complete result lines using labeled diagnostics."""
    records: dict[int, int] = {}
    for line_number, line in enumerate(lines, 1):
        match = ROW.fullmatch(line.strip())
        if match is None:
            raise ValueError(f"{label} line {line_number}: expected (jobId,nonnegative_count)")
        job_id, count = (int(value) for value in match.groups())
        if job_id in records:
            raise ValueError(f"{label} line {line_number}: duplicate jobId {job_id}")
        records[job_id] = count
    if not records:
        raise ValueError(f"{label}: no records")
    return records


def parse_rows(text: str, label: str) -> dict[int, int]:
    """Parse one result record per numeric job ID.

    Parameters
    ----------
    text : str
        Results separated by Python text line boundaries.
    label : str
        Name to use in diagnostics about the input.

    Returns
    -------
    dict[int, int]
        Job IDs and their nonnegative counts.

    Raises
    ------
    ValueError
        If a record is malformed, a job ID occurs twice, or the input is empty.
    """
    return _parse_rows(text.splitlines(), label)


def _parse_file(path: Path, label: str) -> dict[int, int]:
    """Stream UTF-8 records while preserving the text parser line boundaries."""
    with path.open(encoding="utf-8") as source:
        lines = (line for block in source for line in block.splitlines())
        return _parse_rows(lines, label)


def _compare_rows(expected: dict[int, int], actual: dict[int, int]) -> list[str]:
    """Collect differences in numeric order without sorting matching job IDs."""
    errors = [f"missing jobId {job_id}" for job_id in sorted(key for key in expected if key not in actual)]
    errors.extend(f"unexpected jobId {job_id}" for job_id in sorted(key for key in actual if key not in expected))
    changed = sorted(job_id for job_id, count in expected.items() if job_id in actual and count != actual[job_id])
    errors.extend(f"jobId {job_id}: expected {expected[job_id]}, got {actual[job_id]}" for job_id in changed)
    return errors


def compare(expected_text: str, actual_text: str) -> list[str]:
    """Compare a supplied result to the independent reference records.

    Parameters
    ----------
    expected_text : str
        Reference job IDs and counts as line-delimited tuples.
    actual_text : str
        Observed job IDs and counts in the same format.

    Returns
    -------
    list[str]
        Missing IDs, unexpected IDs and differing counts in numeric order within each group.

    Raises
    ------
    ValueError
        If either input is empty or contains malformed records or duplicate IDs.
    """
    return _compare_rows(parse_rows(expected_text, "expected"), parse_rows(actual_text, "actual"))


def build_parser() -> argparse.ArgumentParser:
    """Build the Flink output comparison command parser.

    Returns
    -------
    argparse.ArgumentParser
        Parser for the reference file, observed file and optional JSON report.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected", required=True, type=Path)
    parser.add_argument("--actual", required=True, type=Path)
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Compare UTF-8 output files and print the comparison result.

    Parameters
    ----------
    argv : list[str] or None, optional
        Command arguments excluding the executable name. None uses the process arguments.

    Returns
    -------
    int
        Zero when the results match. One for mismatches and input errors.
        The command prints a count or JSON report to standard output.
    """
    args = build_parser().parse_args(argv)
    try:
        errors = _compare_rows(_parse_file(args.expected, "expected"), _parse_file(args.actual, "actual"))
    except (OSError, UnicodeError, ValueError) as exc:
        errors = [str(exc)]
    report = {"passed": not errors, "errors": errors, "upstream_score": False, "model_scored": False}
    print(json.dumps(report, indent=2) if args.json else f"{len(errors)} differences")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
