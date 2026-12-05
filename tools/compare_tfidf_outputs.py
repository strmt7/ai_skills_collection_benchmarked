"""Compare complete TF-IDF structures and query outputs outside candidate code.

Expected data comes from a reviewed reference and independent fixture inputs,
never from skill text. This comparator does not score performance.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, NoReturn

MAX_DIFFERENCES = 100
MAX_DEPTH = 32

REQUIRED_INDEX_FIELDS = {
    "num_documents",
    "vocabulary",
    "document_frequencies",
    "idf",
    "inverted_index",
    "doc_vectors",
    "doc_norms",
}


def compare(expected: dict[str, Any], actual: Any) -> list[str]:
    """Compare a complete candidate index and search result to its reference.

    Parameters
    ----------
    expected : dict[str, Any]
        Independent reference with the required index and result sections.
    actual : Any
        Observed output parsed from the candidate's JSON file.

    Returns
    -------
    list[str]
        Up to 100 shape, type, or value differences in reference traversal order.

    Raises
    ------
    ValueError
        If the trusted reference envelope is incomplete or invalid.
    """
    if (
        not isinstance(expected, dict)
        or set(expected) != {"index", "search_results"}
        or not isinstance(expected["index"], dict)
    ):
        raise ValueError("invalid trusted reference envelope")
    if set(expected["index"]) != REQUIRED_INDEX_FIELDS or not isinstance(expected["search_results"], list):
        raise ValueError("incomplete trusted reference structure")
    errors: list[str] = []

    def visit(left: Any, right: Any, path: str, depth: int) -> None:
        """Append bounded differences without reading descendants after the limit."""
        if len(errors) >= MAX_DIFFERENCES:
            return
        if depth > MAX_DEPTH:
            errors.append(f"{path}: nesting limit exceeded")
        elif isinstance(left, dict):
            if not isinstance(right, dict):
                errors.append(f"{path}: expected object")
                return
            if set(left) != set(right):
                errors.append(f"{path}: object keys differ")
            for key, value in left.items():
                if len(errors) >= MAX_DIFFERENCES:
                    break
                if key in right:
                    visit(value, right[key], f"{path}.{key}", depth + 1)
        elif isinstance(left, list):
            if not isinstance(right, list):
                errors.append(f"{path}: expected list")
                return
            if len(left) != len(right):
                errors.append(f"{path}: list length differs ({len(left)} expected, {len(right)} actual)")
            for index in range(min(len(left), len(right))):
                if len(errors) >= MAX_DIFFERENCES:
                    break
                visit(left[index], right[index], f"{path}[{index}]", depth + 1)
        elif type(left) is float:
            try:
                matches = (
                    type(right) in {int, float}
                    and math.isfinite(right)
                    and math.isclose(left, right, rel_tol=1e-8, abs_tol=1e-10)
                )
            except OverflowError:
                matches = False
            if not matches:
                errors.append(f"{path}: finite numeric value differs")
        elif type(left) is not type(right) or left != right:
            errors.append(f"{path}: value or type differs")

    visit(expected, actual, "$", 0)
    return errors


def load_bounded(path: Path) -> Any:
    """Read a bounded JSON comparison input with finite decimal numbers.

    Parameters
    ----------
    path : Path
        UTF-8 comparison file of at most 16 MiB.

    Returns
    -------
    Any
        Parsed JSON using the default Python JSON value types.

    Raises
    ------
    ValueError
        If the input exceeds the limit, is invalid JSON, contains duplicate
        keys, or uses a decimal number that converts to a nonfinite float.
    OSError
        If the file cannot be read.
    RecursionError
        If JSON nesting exceeds the parser recursion limit.
    """

    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate comparison key")
            result[key] = value
        return result

    def reject_nonfinite(value: str) -> NoReturn:
        raise ValueError(f"nonfinite comparison number: {value}")

    def finite_float(value: str) -> float:
        number = float(value)
        if not math.isfinite(number):
            reject_nonfinite(value)
        return number

    with path.open("rb") as stream:
        raw = stream.read(16 * 1024 * 1024 + 1)
    if len(raw) > 16 * 1024 * 1024:
        raise ValueError("comparison input exceeds 16 MiB")
    return json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=pairs,
        parse_constant=reject_nonfinite,
        parse_float=finite_float,
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the TF-IDF result comparison command parser.

    Returns
    -------
    argparse.ArgumentParser
        Parser for the reference file, observed file and optional JSON report.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected", type=Path, required=True)
    parser.add_argument("--actual", type=Path, required=True)
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Compare the supplied JSON files and print the comparison result.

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
        expected = load_bounded(args.expected)
        if not isinstance(expected, dict):
            raise ValueError("trusted reference must be an object")
        errors = compare(expected, load_bounded(args.actual))
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        errors = [str(exc)]
    report = {"passed": not errors, "errors": errors, "performance_scored": False}
    print(json.dumps(report, indent=2) if args.json else f"{len(errors)} differences")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
