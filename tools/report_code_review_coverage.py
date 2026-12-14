"""Count committed source lines and exact recorded review coverage."""

from __future__ import annotations

import argparse
import ast
import codecs
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from os import fsencode
from pathlib import Path, PurePosixPath
from typing import Any

from _trial_protocol import relative_path
from _trial_transcript import strict_json
from validate_native_qualification_index import HISTORY, INDEX, qualification_sections

ROOT = Path(__file__).resolve().parents[1]
CALLABLE_ROOTS = ("tools", "benchmarks/agent-effectiveness/graders")
PARAMETER_HEADINGS = {"Parameters", "Args", "Arguments"}
OUTPUT_HEADINGS = {"Returns", "Yields"}
CallableNode = ast.FunctionDef | ast.AsyncFunctionDef
SOURCE_SUFFIXES = frozenset(
    [
        ".py",
        ".pyi",
        ".ps1",
        ".psd1",
        ".psm1",
        ".sh",
        ".zsh",
        ".bash",
        ".fish",
        ".bat",
        ".cmd",
        ".ts",
        ".tsx",
        ".js",
        ".jsx",
        ".cjs",
        ".mjs",
        ".vue",
        ".svelte",
        ".go",
        ".rs",
        ".c",
        ".cc",
        ".cpp",
        ".h",
        ".hpp",
        ".cs",
        ".java",
        ".kt",
        ".rb",
        ".pl",
        ".php",
        ".sql",
        ".r",
        ".jl",
        ".lua",
        ".swift",
        ".cmake",
        ".yml",
        ".yaml",
        ".toml",
        ".ini",
        ".cfg",
        ".nix",
        ".tf",
        ".dockerfile",
    ]
)
SOURCE_NAMES = frozenset(
    ["makefile", "gnumakefile", "dockerfile", "cargofile", "jenkinsfile", "rakefile", "gemfile", "justfile"]
)


def _git(root: Path, *args: str) -> bytes:
    """Read an exact Git result from the supplied checkout."""
    return subprocess.check_output(["git", "-C", str(root), *args], timeout=30)


def review_ranges(root: Path, commit: str) -> dict[str, list[tuple[str, int, int]]]:
    """Load committed review ranges from both qualification layouts.

    Parameters
    ----------
    root : Path
        Git checkout containing the selected commit.
    commit : str
        Exact commit supplying the qualification index, history, and reviews.

    Returns
    -------
    dict
        Source paths mapped to their recorded digest and inclusive line ranges.

    Raises
    ------
    ValueError
        If a document, referenced digest, or range declaration is invalid.
    subprocess.SubprocessError
        If Git cannot read a required committed input.
    """

    with _git_blobs(root, "qualification review inventory") as worker:

        def read(path: str, expected_digest: str | None = None) -> dict[str, Any]:
            raw = _read_blob(worker, path, f"{commit}:{relative_path(path)}", exact_oid=False)
            if expected_digest is not None and hashlib.sha256(raw).hexdigest() != expected_digest:
                raise ValueError(f"Qualification bytes differ: {path}")
            value = strict_json(raw.decode("utf-8"))
            if not isinstance(value, dict):
                raise ValueError(f"Expected a qualification document: {path}")
            return value

        index = read(INDEX)
        components, historical = qualification_sections(index, lambda digest: read(HISTORY, digest))
        references: dict[str, str] = {}
        for row in (*components, *historical):
            if not isinstance(row, dict):
                raise ValueError("Invalid qualification review record")
            reference = row.get("review")
            if not isinstance(reference, dict) or set(reference) != {"path", "sha256"}:
                raise ValueError("A review requires its exact path and digest")
            path, digest = relative_path(reference["path"]), reference["sha256"]
            if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
                raise ValueError(f"Invalid qualification digest: {path}")
            if references.setdefault(path, digest) != digest:
                raise ValueError(f"Qualification index has conflicting review identities: {path}")

        ranges: dict[str, list[tuple[str, int, int]]] = defaultdict(list)
        for path, digest in references.items():
            review = read(path, digest)
            records = review.get("code_read_ranges", [])
            if not isinstance(records, list):
                raise ValueError(f"Expected a list of source review ranges: {path}")
            for record in records:
                if not isinstance(record, dict) or not {"path", "sha256", "first_line", "last_line"} <= record.keys():
                    raise ValueError(f"Invalid source review range in {path}")
                source, identity = relative_path(record["path"]), record["sha256"]
                first, last = record["first_line"], record["last_line"]
                if (
                    not isinstance(identity, str)
                    or not re.fullmatch(r"[a-f0-9]{64}", identity)
                    or type(first) is not int
                    or type(last) is not int
                    or not 1 <= first <= last
                ):
                    raise ValueError(f"Invalid source review range: {source}")
                ranges[source].append((identity, first, last))
        return ranges


def covered_lines(ranges: list[tuple[str, int, int]], digest: str, line_count: int) -> int:
    """Count the union of reviewed ranges matching one exact source digest.

    Parameters
    ----------
    ranges : list[tuple[str, int, int]]
        Reviewed digests with inclusive, one-based line boundaries.
    digest : str
        SHA-256 of the current committed file bytes.
    line_count : int
        Number of physical lines in the current file.

    Returns
    -------
    int
        Number of distinct current lines covered by matching reviews.

    Raises
    ------
    ValueError
        If a matching range lies outside the current file.
    """
    return line_count - sum(last - first + 1 for first, last in _unreviewed_ranges(ranges, digest, line_count))


def _unreviewed_ranges(ranges: list[tuple[str, int, int]], digest: str, line_count: int) -> Iterator[tuple[int, int]]:
    """Yield the gaps between matching inclusive review ranges."""
    matched = sorted((first, last) for identity, first, last in ranges if identity == digest)
    end = 0
    for first, last in matched:
        if type(first) is not int or type(last) is not int or not 1 <= first <= last <= line_count:
            raise ValueError("Review range exceeds the exact source line count")
        if first > end + 1:
            yield end + 1, first - 1
        end = max(end, last)
    if end < line_count:
        yield end + 1, line_count


def _resolve_commit(root: Path, revision: str) -> str:
    """Resolve an expression to one committed Git identity."""
    return _git(root, "rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode("ascii").strip()


def _is_source(path: PurePosixPath, mode: str) -> bool:
    """Identify source and build configuration among regular Git paths."""
    return mode != "120000" and (
        path.suffix.lower() in SOURCE_SUFFIXES or path.name.lower() in SOURCE_NAMES or bool(int(mode, 8) & 0o111)
    )


def _tracked_objects(root: Path, commit: str, *prefixes: str) -> list[tuple[str, str, str, str]]:
    """Read committed path, mode, object type, and identity tuples."""
    inventory = _git(root, "ls-tree", "-r", "--full-tree", "-z", commit, "--", *prefixes)
    objects = []
    for row in inventory.split(b"\0")[:-1]:
        header, raw_path = row.split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split()
        objects.append((raw_path.decode("utf-8", errors="surrogateescape"), mode, kind, oid))
    return objects


@contextmanager
def _git_blobs(root: Path, purpose: str) -> Iterator[subprocess.Popen[bytes]]:
    """Keep one Git object reader for a complete inventory."""
    with subprocess.Popen(
        ["git", "-C", str(root), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as worker:
        try:
            yield worker
        except BaseException:
            worker.kill()
            raise
        assert worker.stdin is not None
        worker.stdin.close()
        try:
            exit_code = worker.wait(timeout=10)
        except subprocess.TimeoutExpired:
            worker.kill()
            raise
        if exit_code:
            raise ValueError(f"Git did not complete the {purpose}")


def _blob_chunks(
    worker: subprocess.Popen[bytes], name: str, reference: str, *, exact_oid: bool = True
) -> Iterator[bytes]:
    """Drain one framed Git response, including the delimiter after the last byte."""
    assert worker.stdin is not None and worker.stdout is not None
    if "\n" in reference or "\0" in reference:
        raise ValueError(f"Invalid Git object reference for {name}")
    request = fsencode(reference)
    worker.stdin.write(request + b"\n")
    worker.stdin.flush()
    header = worker.stdout.readline()
    if header == request + b" missing\n":
        raise ValueError(f"Git object is missing for {name}")
    parts = header.split()
    if len(parts) != 3 or parts[1] != b"blob" or not parts[2].isdigit():
        raise ValueError(f"Git returned different object bytes for {name}")
    observed, _, length = parts
    if exact_oid and observed != request:
        raise ValueError(f"Git returned different object bytes for {name}")
    remaining = int(length)
    while remaining:
        chunk = worker.stdout.read(min(remaining, 256 * 1024))
        if not chunk:
            raise ValueError(f"Truncated Git object for {name}")
        remaining -= len(chunk)
        yield chunk
    if worker.stdout.read(1) != b"\n":
        raise ValueError(f"Git returned different object bytes for {name}")


def _read_blob(worker: subprocess.Popen[bytes], name: str, reference: str, *, exact_oid: bool = True) -> bytes:
    """Collect a document whose parser requires the complete payload."""
    return b"".join(_blob_chunks(worker, name, reference, exact_oid=exact_oid))


def _measure(chunks: Iterator[bytes], *, fingerprint: bool) -> tuple[int, int | None, str]:
    """Measure a blob in bounded memory, even after finding non-text bytes."""
    decoder = codecs.getincrementaldecoder("utf-8")()
    hasher = hashlib.sha256() if fingerprint else None
    size = lines = 0
    is_text = True
    trailing = False
    for chunk in chunks:
        size += len(chunk)
        if hasher is not None:
            hasher.update(chunk)
        if is_text:
            try:
                is_text = b"\0" not in chunk
                if is_text:
                    decoder.decode(chunk)
                    lines += chunk.count(b"\n")
                    trailing = not chunk.endswith(b"\n")
            except UnicodeDecodeError:
                is_text = False
    if is_text:
        try:
            decoder.decode(b"", final=True)
        except UnicodeDecodeError:
            is_text = False
    return size, lines + trailing if is_text else None, hasher.hexdigest() if hasher is not None else ""


def census(
    revision: str,
    *,
    root: Path = ROOT,
    include_files: bool = False,
    include_reviews: bool = False,
    summary: bool = False,
    review_breakdown: bool = False,
    review_queue: bool = False,
) -> dict[str, Any]:
    """Inventory files and optionally compare recorded reviews at a commit.

    Parameters
    ----------
    revision : str
        Git revision resolved to a commit before reading any inputs.
    root : Path
        Collection Git checkout.
    include_files : bool
        Include individual tracked files and their identities when true.
    include_reviews : bool
        Count the union of matching current source reviews when true.
    summary : bool
        Return totals with the counts of matching reviewed files and lines.
    review_breakdown : bool
        With include_reviews, separate recognized source from other reviewed
        text, while retaining the existing all-text review totals.
    review_queue : bool
        Include all file identities, exact unreviewed line intervals, and the
        breakdown without additional passes over the tracked objects.

    Returns
    -------
    dict
        Exact revision, inventory totals, and the requested detail.

    Raises
    ------
    ValueError
        If an object, qualification document, or matching range differs.
    subprocess.SubprocessError
        If Git cannot read the selected commit and its objects.
    """
    if type(review_queue) is not bool:
        raise ValueError("Review queue must be a boolean")
    if review_queue:
        if summary:
            raise ValueError("A review queue requires individual files")
        include_files = include_reviews = review_breakdown = True
    if type(review_breakdown) is not bool or (review_breakdown and not include_reviews):
        raise ValueError("Review breakdown requires matching review counts")
    commit = _resolve_commit(root, revision)
    objects = _tracked_objects(root, commit)
    by_directory: dict[str, Counter[str]] = defaultdict(Counter)
    contents: dict[str, tuple[int, int | None, str]] = {}
    ranges = review_ranges(root, commit) if include_reviews else {}
    reviewed_blobs = (
        {oid for name, _, kind, oid in objects if kind == "blob" and name in ranges}
        if ranges and not review_queue
        else set()
    )
    reviewed = {}
    recognized_reviewed: set[str] = set()
    files: list[dict[str, Any]] = []
    with _git_blobs(root, "exact source inventory") as worker:
        for name, mode, kind, oid in objects:
            path = PurePosixPath(name)
            directory = "/".join(path.parts[:2]) if name.startswith("included/") else path.parts[0]
            tally = by_directory[directory if len(path.parts) > 1 else "(root)"]
            if kind != "blob":
                tally["other_paths"] += 1
                continue
            if oid not in contents:
                contents[oid] = _measure(
                    _blob_chunks(worker, name, oid), fingerprint=review_queue or oid in reviewed_blobs
                )
            size, lines, digest = contents[oid]
            source = _is_source(path, mode)
            tally["tracked_blobs"] += 1
            if lines is not None:
                tally["text_files"] += 1
                tally["text_lines"] += lines
                if source:
                    tally["source_files"] += 1
                    tally["source_lines"] += lines
            gaps = None
            if lines is not None and (review_queue or name in ranges):
                records = ranges.get(name, [])
                if review_queue:
                    gaps = [list(pair) for pair in _unreviewed_ranges(records, digest, lines)]
                    matched = lines - sum(last - first + 1 for first, last in gaps)
                else:
                    matched = covered_lines(records, digest, lines)
                if matched:
                    reviewed[name] = {"lines": matched, "source_lines": lines, "complete": matched == lines}
                    if review_breakdown and source:
                        recognized_reviewed.add(name)
            if include_files:
                row: dict[str, Any] = {
                    "path": name,
                    "git_blob": oid,
                    "mode": mode,
                    "bytes": size,
                    "lines": lines,
                    "source_or_build_configuration": source and lines is not None,
                }
                if review_queue:
                    row.update(sha256=digest, unreviewed_ranges=gaps)
                files.append(row)
    report = {
        "schema_version": 1,
        "baseline_revision": commit,
        "scope": "Tracked Git objects and text line counts. File review requires separate dispositions.",
        "totals": dict(sum(by_directory.values(), Counter())),
    }
    if not summary:
        report["by_directory"] = {key: dict(value) for key, value in sorted(by_directory.items())}
    if include_files:
        report["files"] = files
    if include_reviews:
        review_totals: dict[str, Any] = {
            "matching_files": len(reviewed),
            "matching_lines": sum(row["lines"] for row in reviewed.values()),
            "fully_reviewed_files": sum(row["complete"] for row in reviewed.values()),
        }
        if review_breakdown:

            def scoped_totals(source_only: bool) -> dict[str, int]:
                """Summarize one disjoint class of recorded text reviews."""
                selected = [row for name, row in reviewed.items() if (name in recognized_reviewed) == source_only]
                return {
                    "matching_files": len(selected),
                    "matching_lines": sum(row["lines"] for row in selected),
                    "fully_reviewed_files": sum(row["complete"] for row in selected),
                }

            review_totals["breakdown"] = {
                "recognized_source": scoped_totals(True),
                "other_text": scoped_totals(False),
            }
        if not summary:
            review_totals["files"] = dict(sorted(reviewed.items()))
        report["reviews"] = review_totals
    return report


def review_gaps(
    revision: str,
    scope: str,
    *,
    root: Path = ROOT,
    limit: int = 12,
    after: str | None = None,
    include_other_text: bool = False,
) -> dict[str, Any]:
    """List the uncovered line intervals of committed regular files in one path.

    Parameters
    ----------
    revision : str
        Git revision from which to read source and review evidence.
    scope : str
        Literal, portable repository-relative file or directory path.
    root : Path
        Git checkout containing the selected revision.
    limit : int
        Maximum number of files returned, from 1 to 100.
    after : str or None
        Last returned uncovered file path from a previous page at the
        same commit, scope, and text setting.
    include_other_text : bool
        Include regular UTF-8 text files such as agent instructions and skill
        guides alongside recognized source and build configuration.

    Returns
    -------
    dict
        Baseline revision, queried path, and files with exact hashes and
        inclusive, one-based gaps. A next cursor identifies additional files.

    Raises
    ------
    ValueError
        If a path, limit, exact object, or matching review range is invalid.
    subprocess.SubprocessError
        If Git cannot read the requested revision or its objects.
    """
    scope = relative_path(scope)
    if after is not None:
        after = relative_path(after)
        if after != scope and not after.startswith(scope + "/"):
            raise ValueError("Review gap cursor is outside the selected path")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Review gap limit must be from 1 to 100")
    commit = _resolve_commit(root, revision)
    objects = _tracked_objects(root, commit, f":(top,literal){scope}")
    if not objects:
        raise ValueError(f"Review gap path is absent at {commit}: {scope}")
    ranges = review_ranges(root, commit)
    files: list[dict[str, Any]] = []
    next_after = None
    with _git_blobs(root, "exact review gap inventory") as worker:

        def gap_row(name: str, mode: str, kind: str, oid: str) -> dict[str, Any] | None:
            """Return the exact row when a tracked file has uncovered text lines."""
            if kind != "blob" or mode == "120000":
                return None
            if not include_other_text and not _is_source(PurePosixPath(name), mode):
                return None
            _, lines, digest = _measure(_blob_chunks(worker, name, oid), fingerprint=True)
            if not lines:
                return None
            gaps = list(_unreviewed_ranges(ranges.get(name, []), digest, lines))
            if not gaps:
                return None
            return {
                "path": name,
                "git_blob": oid,
                "sha256": digest,
                "lines": lines,
                "unreviewed_ranges": [list(gap) for gap in gaps],
            }

        if after is not None:
            cursor = next((item for item in objects if item[0] == after), None)
            if cursor is None or gap_row(*cursor) is None:
                file_kind = "text" if include_other_text else "source"
                raise ValueError(f"Review gap cursor is not an uncovered {file_kind} file at {commit}: {after}")
        for name, mode, kind, oid in sorted(objects):
            if after is not None and name <= after:
                continue
            row = gap_row(name, mode, kind, oid)
            if row is None:
                continue
            if len(files) == limit:
                next_after = files[-1]["path"]
                break
            files.append(row)
    result = {
        "schema_version": 1,
        "baseline_revision": commit,
        "scope": scope,
        "files": files,
        "next_after": next_after,
    }
    if include_other_text:
        result["include_other_text"] = True
    return result


def _public_callables(module: ast.Module) -> Iterator[tuple[str, CallableNode]]:
    function_types = (ast.FunctionDef, ast.AsyncFunctionDef)
    for node in module.body:
        if isinstance(node, function_types) and not node.name.startswith("_"):
            yield node.name, node
        if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            for method in node.body:
                if isinstance(method, function_types) and not method.name.startswith("_"):
                    yield f"{node.name}.{method.name}", method


def callable_census(revision: str, *, root: Path = ROOT, summary: bool = False) -> dict[str, Any]:
    """Count callable docstring sections in committed Python tooling and graders.

    Parameters
    ----------
    revision : str
        Git revision from which to read regular Python source files.
    root : Path
        Collection Git checkout containing the selected revision.
    summary : bool
        Show counts without the list of entry points requiring review.

    Returns
    -------
    dict
        Exact revision, scope, public callable totals and missing CLI sections.

    Raises
    ------
    ValueError
        If a source file cannot be parsed or Git returns inconsistent blob data.
    subprocess.SubprocessError
        If Git cannot read the requested revision or its objects.
    """
    commit = _resolve_commit(root, revision)
    counts = dict.fromkeys(
        ("public_callables", "with_docstrings", "with_parameter_section", "with_return_or_yield_section"), 0
    )
    file_count = 0
    entrypoint_count = 0
    entrypoint_modules: set[str] = set()
    missing: list[str] = []
    with _git_blobs(root, "callable inventory") as worker:
        for name, mode, kind, oid in _tracked_objects(root, commit, *CALLABLE_ROOTS):
            if kind != "blob" or mode == "120000" or not name.endswith(".py"):
                continue
            try:
                page = ast.parse(_read_blob(worker, name, oid), filename=name)
            except SyntaxError as error:
                raise ValueError(f"{name}:{error.lineno}: {error.msg}") from error
            file_count += 1
            for identifier, node in _public_callables(page):
                doc = ast.get_docstring(node) or ""
                headings = {line.strip().rstrip(":") for line in doc.splitlines()}
                parameters = bool(headings & PARAMETER_HEADINGS)
                outputs = bool(headings & OUTPUT_HEADINGS)
                counts["public_callables"] += 1
                counts["with_docstrings"] += bool(doc)
                counts["with_parameter_section"] += parameters
                counts["with_return_or_yield_section"] += outputs
                if identifier in {"main", "build_parser"}:
                    entrypoint_count += 1
                    entrypoint_modules.add(name)
                    args = node.args
                    takes_arguments = bool(
                        args.args or args.kwonlyargs or args.posonlyargs or args.vararg or args.kwarg
                    )
                    if not outputs or (takes_arguments and not parameters):
                        missing.append(f"{name}:{identifier}")
    result: dict[str, Any] = {
        "schema_version": 1,
        "baseline_revision": commit,
        "scope": list(CALLABLE_ROOTS),
        "tracked_python_files": file_count,
        "callable_contract_counts": counts,
        "entrypoint_modules": len(entrypoint_modules),
        "main_or_parser_contracts": entrypoint_count,
        "missing_entrypoints": len(missing),
    }
    if not summary:
        result["entrypoints_missing_applicable_sections"] = sorted(missing)
    return result


def build_parser() -> argparse.ArgumentParser:
    """Build the committed review inventory command.

    Returns
    -------
    argparse.ArgumentParser
        Parser for counts, review queues, callable contracts and scoped gaps.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="HEAD", help="Git revision to inspect")
    detail = parser.add_mutually_exclusive_group()
    detail.add_argument("--files", action="store_true", help="Include the full tracked file inventory")
    detail.add_argument("--summary", action="store_true", help="Print aggregate counts")
    report_type = parser.add_mutually_exclusive_group()
    report_type.add_argument("--reviewed", action="store_true", help="Count matching source-bound review ranges")
    report_type.add_argument(
        "--callable-contracts", action="store_true", help="Count Python callable documentation sections"
    )
    report_type.add_argument("--review-gaps", metavar="PATH", help="List uncovered source intervals at a literal path")
    parser.add_argument(
        "--review-breakdown",
        action="store_true",
        help="With --reviewed, separate recognized source from other reviewed text",
    )
    parser.add_argument("--limit", type=int, help="Maximum files per review gap page (default 12)")
    parser.add_argument("--after", metavar="PATH", help="Resume a review gap page after this file")
    parser.add_argument(
        "--include-other-text", action="store_true", help="Include guides and other tracked UTF-8 text in review gaps"
    )
    report_type.add_argument(
        "--review-queue", action="store_true", help="Report every tracked blob, SHA-256 and uncovered line intervals"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Print the selected committed inventory and its requested detail.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments without the script name. None reads the process
        argument list.

    Returns
    -------
    int
        Zero for a report or one for unreadable or inconsistent inputs.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.review_queue and (args.summary or args.files or args.review_breakdown):
        parser.error("--review-queue includes files and a review breakdown")
    if args.review_gaps is not None and (args.files or args.summary):
        parser.error("--review-gaps has its own page format")
    if args.review_gaps is None:
        if args.limit is not None or args.after is not None:
            parser.error("--limit and --after require --review-gaps")
        if args.include_other_text:
            parser.error("--include-other-text requires --review-gaps")
    if args.callable_contracts and args.files:
        parser.error("--files requires the source file inventory")
    if args.review_breakdown and not args.reviewed:
        parser.error("--review-breakdown requires --reviewed")
    try:
        if args.callable_contracts:
            result = callable_census(args.revision, summary=args.summary)
        elif args.review_gaps is not None:
            result = review_gaps(
                args.revision,
                args.review_gaps,
                limit=12 if args.limit is None else args.limit,
                after=args.after,
                include_other_text=args.include_other_text,
            )
        else:
            result = census(
                args.revision,
                include_files=args.files,
                include_reviews=args.reviewed,
                summary=args.summary,
                review_breakdown=args.review_breakdown,
                review_queue=args.review_queue,
            )
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        print(json.dumps({"errors": [str(error)]}))
        return 1
    json.dump(result, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
