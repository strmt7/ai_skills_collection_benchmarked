#!/usr/bin/env python3
"""Report recorded local Markdown link failures from runtime artifacts."""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from _bootstrap_paths import checked_path
from _lib_b.io_utils import write_text
from _trial_transcript import strict_json

ROOT = Path(__file__).resolve().parents[1]
REPORT_PATH = ROOT / "docs" / "local-markdown-link-failures.md"

# The documentation checks use this simple inline-link pattern. Its lookbehind
# excludes images.
INLINE_LINK_PATTERN = re.compile(r"(?<!!)\[[^\]]+\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def load_json(path: Path) -> dict[str, Any]:
    """Read the JSON object for one recorded artifact or result.

    Parameters
    ----------
    path : Path
        Artifact or result file to read as UTF-8.

    Returns
    -------
    dict
        Parsed JSON object with unique keys.
    """
    value = strict_json(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path.name}")
    return value


def table_cell(value: Any) -> str:
    """Format a value as one Markdown table cell.

    Parameters
    ----------
    value : object
        Value displayed via its string representation.

    Returns
    -------
    str
        Cell text with escaped separators and single-line content.
    """
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return text.replace("|", "\\|").replace("\n", " ")


def _code_cell(value: Any) -> str:
    """Preserve a nonempty cell in a code span, or leave an empty cell blank."""
    cell = table_cell(value)
    if not cell:
        return ""
    longest = max((len(match) for match in re.findall(r"`+", cell)), default=0)
    fence = "`" * (longest + 1)
    # CommonMark removes a surrounding space pair unless the content is all spaces.
    has_edge_spaces = cell.startswith(" ") and cell.endswith(" ") and bool(cell.strip(" "))
    if longest or has_edge_spaces:
        return f"{fence} {cell} {fence}"
    return f"{fence}{cell}{fence}"


# ---------------------------------------------------------------------------
# Link extraction helpers (reusable)
# ---------------------------------------------------------------------------


def extract_local_links(text: str) -> list[str]:
    """Find local targets matching the simple inline link pattern.

    Parameters
    ----------
    text : str
        Markdown text to inspect.

    Returns
    -------
    list[str]
        Local targets in source order, with queries and fragments removed.
        HTTP, HTTPS and mailto schemes are matched without regard to case.
    """
    links: list[str] = []
    for raw_target in INLINE_LINK_PATTERN.findall(text):
        target = raw_target.strip().split("#", 1)[0].split("?", 1)[0]
        if not target or target.lower().startswith(("http://", "https://", "mailto:")):
            continue
        links.append(target)
    return links


# ---------------------------------------------------------------------------
# Artifact iteration
# ---------------------------------------------------------------------------


def iter_runtime_results() -> list[tuple[Path, dict[str, Any], dict[str, Any]]]:
    """Read recorded independent runtime results from the checkout.

    Returns
    -------
    list[tuple]
        Artifact path, artifact object, and result object in path order.
    """
    rows = []
    for path in sorted((ROOT / "artifacts" / "benchmark-runs").rglob("artifact.json")):
        artifact_path = checked_path(ROOT, path.relative_to(ROOT).as_posix())
        artifact = load_json(artifact_path)
        if artifact.get("artifact_kind") != "independent_benchmark":
            continue
        result_path = checked_path(artifact_path.parent, artifact["outputs"]["path"])
        rows.append((artifact_path, artifact, load_json(result_path)))
    return rows


def local_link_failures(result: dict[str, Any]) -> list[str]:
    """Extract the first failed local-link check's recorded evidence.

    Parameters
    ----------
    result : dict
        Recorded runtime result.

    Returns
    -------
    list[str]
        Recorded targets in order, or an empty list when the check passed.
    """
    for check in result.get("outputs", {}).get("checks", []):
        if check.get("name") == "local_markdown_links_resolve" and check.get("passed") is False:
            return [str(item) for item in check.get("evidence", [])]
    return []


# ---------------------------------------------------------------------------
# Report rendering
# ---------------------------------------------------------------------------


def render_report() -> str:
    """Render the retained local-link failure inventory.

    Returns
    -------
    str
        Complete Markdown report grouped by the recorded target.
    """
    groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    runtime_results = iter_runtime_results()
    for artifact_path, artifact, result in runtime_results:
        for target in local_link_failures(result):
            groups[target].append(
                {
                    "skill_id": artifact["skill_id"],
                    "batch_name": artifact["runner"]["batch_name"],
                    "artifact_path": artifact_path.relative_to(ROOT).as_posix(),
                }
            )

    failing_artifacts = {item["artifact_path"] for entries in groups.values() for item in entries}

    lines = [
        "# Local Markdown Link Failures",
        "",
        "This report groups exact unresolved local Markdown targets recorded by the `local_markdown_links_resolve` check in independent runtime benchmark artifacts. It is generated from artifact `result.json` files and does not edit mirrored skills.",
        "",
        "## Summary",
        "",
        f"- Runtime artifacts scanned: `{len(runtime_results)}`",
        f"- Runtime artifacts with local-link failures: `{len(failing_artifacts)}`",
        f"- Unique missing targets: `{len(groups)}`",
        "",
        "## Missing Targets",
        "",
        "| Missing target | Occurrences | Batches | Skills | Artifacts |",
        "|---|---:|---|---|---|",
    ]

    for target, entries in sorted(groups.items(), key=lambda item: (-len(item[1]), item[0].lower())):
        batches = ", ".join(sorted({entry["batch_name"] for entry in entries}))
        skills = "<br>".join(sorted({_code_cell(entry["skill_id"]) for entry in entries}))
        artifacts = "<br>".join(
            _code_cell(entry["artifact_path"]) for entry in sorted(entries, key=lambda entry: entry["artifact_path"])
        )
        lines.append(f"| {_code_cell(target)} | {len(entries)} | {table_cell(batches)} | {skills} | {artifacts} |")

    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    """Declare the read and write modes for the report command.

    Returns
    -------
    ArgumentParser
        Parser for selecting the freshness check or stdout mode.
    """
    parser = argparse.ArgumentParser(
        description=(
            "Report unresolved local Markdown link targets recorded by the "
            "local_markdown_links_resolve check across every independent-runtime "
            "benchmark artifact. Writes docs/local-markdown-link-failures.md by "
            "default; does not modify any mirrored skill."
        ),
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--check",
        action="store_true",
        help=(
            "Do not write the report. Exit non-zero if the on-disk report "
            "differs from the freshly-rendered output (CI freshness guard)."
        ),
    )
    mode.add_argument(
        "--stdout",
        action="store_true",
        help="Print the rendered report to stdout instead of writing the file.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Check, print, or write the retained runtime link report.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments, with None using the process arguments.

    Returns
    -------
    int
        Zero on success and one when validation or publication fails.

    Notes
    -----
    Check mode compares the recorded report bytes with the same UTF-8 output
    used for publication. The stale diagnostic gives the first differing byte.
    """
    args = build_parser().parse_args(argv)
    try:
        rendered = render_report()
        if args.check:
            expected = rendered.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")
            on_disk = b""
            if REPORT_PATH.is_file():
                with REPORT_PATH.open("rb") as stream:
                    on_disk = stream.read(len(expected) + 1)
            if on_disk != expected:
                first_difference = next(
                    (
                        offset
                        for offset, (actual, wanted) in enumerate(zip(on_disk, expected, strict=False), 1)
                        if actual != wanted
                    ),
                    min(len(on_disk), len(expected)) + 1,
                )
                print(
                    f"FAIL: {REPORT_PATH.relative_to(ROOT).as_posix()} is stale "
                    f"(first differing byte: {first_difference})",
                    file=sys.stderr,
                )
                return 1
            print(f"OK: {REPORT_PATH.relative_to(ROOT).as_posix()} is current")
        elif args.stdout:
            print(rendered, end="")
        else:
            write_text(REPORT_PATH, rendered)
            print(f"Wrote {REPORT_PATH.relative_to(ROOT).as_posix()}")
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        print(f"Could not report recorded Markdown links: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
