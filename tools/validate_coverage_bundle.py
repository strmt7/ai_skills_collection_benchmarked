"""Validate measured Python tooling reports before a Codecov upload."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
from collections.abc import Iterator, Sequence
from pathlib import Path, PurePosixPath
from typing import Any, NamedTuple, Protocol

from _lib_b.io_utils import write_text
from _trial_transcript import strict_json
from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException

ROOT = Path(__file__).resolve().parents[1]
MAX_REPORT_BYTES = 16 * 1024 * 1024
MAX_RECEIPT_BYTES = 2 * 1024 * 1024
SHARD_RECEIPT = "coverage-shard.json"
LANE_PATTERN = re.compile(r"coverage-[a-z0-9][a-z0-9.-]{0,95}")


def git_output(root: Path, *arguments: str) -> bytes:
    """Read Git command output for a coverage checkout.

    Parameters
    ----------
    root : Path
        Checkout where the Git command runs.
    *arguments : str
        Arguments passed to Git without the executable name.

    Returns
    -------
    bytes
        Exact Git standard-output bytes.

    Raises
    ------
    subprocess.SubprocessError
        If Git exits with an error or exceeds its command timeout.
    """
    return subprocess.run(
        ["git", "-c", "core.longpaths=true", *arguments],
        cwd=root,
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout


def source_revision(root: Path) -> str:
    """Identify the measured checkout commit.

    Parameters
    ----------
    root : Path
        Git checkout containing the measured source files.

    Returns
    -------
    str
        Full lowercase Git object ID for the checked-out commit.

    Raises
    ------
    ValueError
        If Git produces an invalid object identity.
    subprocess.SubprocessError
        If the Git query fails.
    """
    return _resolve_revision(root, "HEAD")


def _resolve_revision(root: Path, expression: str) -> str:
    """Resolve one Git expression to its exact committed identity."""
    revision = git_output(root, "rev-parse", "--verify", "--end-of-options", expression + "^{commit}")
    commit = revision.decode("ascii").strip()
    if not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", commit):
        raise ValueError("coverage checkout revision is not a Git object ID")
    return commit


def committed_tool_sources(root: Path, revision: str) -> dict[str, str]:
    """Verify checked-out Python tooling against its committed Git object IDs.

    Parameters
    ----------
    root : Path
        Collection Git checkout containing the source files.
    revision : str
        Full commit ID whose Python tooling files are measured.

    Returns
    -------
    dict[str, str]
        Repository-relative Python tooling paths and their raw SHA-256 digests.

    Raises
    ------
    ValueError
        If a file is linked, differs from the commit or the input set is empty.
    OSError
        If a checked-out Python source file cannot be read.
    subprocess.SubprocessError
        If Git cannot list the requested commit.
    """
    return {name: hashlib.sha256(raw).hexdigest() for name, _, raw in _verified_tool_sources(root, revision)}


class _Source(NamedTuple):
    path: Path
    sha256: str
    lines: int


def _tracked_tool_objects(root: Path, revision: str) -> Iterator[tuple[str, str]]:
    """List the committed path and blob ID of each regular Python tool."""
    files = git_output(root, "ls-tree", "-rz", revision, "--", "tools/")
    for entry in files.decode("utf-8").split("\0"):
        if not entry:
            continue
        metadata, name = entry.split("\t", 1)
        if not name.endswith(".py"):
            continue
        mode, kind, oid = metadata.split()
        if kind != "blob" or mode not in {"100644", "100755"}:
            raise ValueError(f"coverage source must be a regular committed file: {name}")
        yield name, oid


def _verified_tool_sources(root: Path, revision: str) -> Iterator[tuple[str, Path, bytes]]:
    """Yield each checked-out Python file after comparing its raw Git object ID."""
    algorithm = "sha1" if len(revision) == 40 else "sha256"
    found = False
    scope = root.resolve() / "tools"
    for name, oid in _tracked_tool_objects(root, revision):
        source = root / name
        resolved = source.resolve()
        if source.is_symlink() or not resolved.is_relative_to(scope):
            raise ValueError(f"coverage source must be a regular committed file: {name}")
        raw = source.read_bytes()
        header = f"blob {len(raw)}\0".encode("ascii")
        blob = hashlib.new(algorithm, header, usedforsecurity=False)
        blob.update(raw)
        if blob.hexdigest() != oid:
            raise ValueError(f"coverage source bytes differ from the committed Git blob: {name}")
        found = True
        yield name, resolved, raw
    if not found:
        raise ValueError("no tracked Python tooling sources to measure")


def _archived_tool_sources(root: Path, revision: str) -> Iterator[tuple[str, Path, bytes]]:
    """Read exact archived source bytes in bounded Git blob batches."""
    from package_skills import snapshot as git_snapshot

    names = tuple(name for name, _ in _tracked_tool_objects(root, revision))
    if not names:
        raise ValueError("no tracked Python tooling sources to measure")
    for name, _, _, raw in git_snapshot(root, revision, *names):
        yield name, root / name, raw


class CoverageElement(Protocol):
    """The element operations needed to inspect a Cobertura report."""

    @property
    def tag(self) -> object:
        """Return the XML element tag."""
        ...

    @property
    def attrib(self) -> dict[str, str]:
        """Return the element's attribute values."""
        ...

    def findall(self, path: str) -> Sequence[CoverageElement]:
        """Return descendants matching the requested element path."""
        ...


def _report_document(path: Path, directory: Path) -> tuple[bytes, CoverageElement]:
    """Read a bounded report and reject unsafe paths or XML declarations."""
    name = path.as_posix()
    if any(ord(char) < 32 or ord(char) == 127 or char == "," for char in name):
        raise ValueError("report path cannot be represented safely in the upload file list")
    if path.is_symlink() or not path.resolve().is_relative_to(directory.resolve()):
        raise ValueError("linked or escaping report")
    with path.open("rb") as stream:
        raw = stream.read(MAX_REPORT_BYTES + 1)
    if len(raw) > MAX_REPORT_BYTES:
        raise ValueError("report exceeds 16 MiB")
    text = raw.decode("utf-8")
    if "\x00" in text:
        raise ValueError("NUL bytes are not coverage data")
    try:
        document = ET.fromstring(text, forbid_dtd=True, forbid_entities=True, forbid_external=True)
    except DefusedXmlException:
        raise ValueError("DTD/entity declarations are not coverage data") from None
    if document.tag != "coverage":
        raise ValueError("Cobertura coverage document required")
    return raw, document


def _source_name(name: str) -> str:
    """Normalize coverage.py separators and reject path aliases or traversal."""
    name = name.replace("\\", "/")
    if (
        not name
        or ":" in name
        or name.startswith("/")
        or ".." in PurePosixPath(name).parts
        or PurePosixPath(name).as_posix() != name
        or any(ord(char) < 32 or ord(char) == 127 for char in name)
    ):
        raise ValueError("noncanonical coverage source path")
    return name if name.startswith("tools/") else "tools/" + name


def _observed_sources(
    root: Path, document: CoverageElement, snapshot: dict[str, _Source] | None
) -> tuple[dict[str, str], int, int]:
    """Bind each unique source and observed line to its actual file bytes."""
    classes = document.findall("./packages/package/classes/class")
    if not classes:
        raise ValueError("coverage classes missing")
    sources: dict[str, str] = {}
    resolved_sources: set[Path] = set()
    source_scope = (root / "tools").resolve() if snapshot is None else root / "tools"
    total = covered = 0
    for item in classes:
        name = item.attrib["filename"]
        relative = _source_name(name)
        if relative in sources:
            raise ValueError(f"duplicate coverage source: {name}")
        if snapshot is None:
            source = root / relative
            resolved = source.resolve()
            if not source.is_file() or not resolved.is_relative_to(source_scope):
                raise ValueError(f"coverage source is absent or outside tools: {name}")
            raw = source.read_bytes()
            observed = _Source(resolved, hashlib.sha256(raw).hexdigest(), len(raw.splitlines()))
        else:
            cached = snapshot.get(relative)
            if cached is None:
                raise ValueError(f"coverage source is absent from the verified commit: {name}")
            observed = cached
        if observed.path in resolved_sources:
            raise ValueError(f"duplicate coverage source: {name}")
        resolved_sources.add(observed.path)
        seen: set[int] = set()
        for line in item.findall("./lines/line"):
            number, hits = int(line.attrib["number"]), int(line.attrib["hits"])
            if not 1 <= number <= observed.lines or hits < 0 or number in seen:
                raise ValueError(f"invalid or duplicate observed line in {name}")
            seen.add(number)
            total += 1
            covered += hits > 0
        sources[relative] = observed.sha256
    return sources, total, covered


def _check_metrics(document: CoverageElement, total: int, covered: int) -> None:
    """Compare declared line metrics with the report's distinct observations."""
    declared_total = int(document.attrib["lines-valid"])
    declared_covered = int(document.attrib["lines-covered"])
    rate = float(document.attrib["line-rate"])
    if (
        total < 1
        or declared_total != total
        or declared_covered != covered
        or not math.isfinite(rate)
        or not 0 <= rate <= 1
        or abs(rate - covered / total) > 0.000050000001
    ):
        raise ValueError("declared coverage metrics disagree with observed lines")


def inspect_report(
    root: Path, path: Path, directory: Path, *, source_snapshot: dict[str, _Source] | None = None
) -> dict[str, Any]:
    """Validate a native coverage report and identify its observed sources.

    Parameters
    ----------
    root : Path
        Collection checkout containing the measured `tools/` Python files.
    path : Path
        Cobertura XML report to inspect.
    directory : Path
        Directory containing the admitted report paths.
    source_snapshot : dict or None
        Verified source identities and line bounds shared by a report bundle.

    Returns
    -------
    dict
        Report path, raw SHA-256, measured source SHA-256 values and native
        coverage metrics.

    Raises
    ------
    ValueError
        If source paths, observed lines or declared coverage totals are invalid.
    OSError
        If the report or a measured source cannot be read.
    """
    raw, document = _report_document(path, directory)
    sources, total, covered = _observed_sources(root, document, source_snapshot)
    _check_metrics(document, total, covered)
    return {
        "path": path.as_posix(),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "source_sha256": sources,
        "native_metrics": document.attrib,
    }


def shard_receipt(revision: str, lane: str, report: dict[str, Any]) -> dict[str, Any]:
    """Build the identity receipt for a verified coverage shard.

    Parameters
    ----------
    revision : str
        Commit measured by the producing test job.
    lane : str
        Label of the measured matrix lane.
    report : dict
        Verified report with its XML SHA-256 and source SHA-256 values.

    Returns
    -------
    dict
        Versioned producer receipt binding the revision, lane and hashes.

    Raises
    ------
    ValueError
        If the lane does not match the allowed label pattern.
    """
    if not LANE_PATTERN.fullmatch(lane):
        raise ValueError(f"invalid coverage matrix lane: {lane!r}")
    return {
        "schema_version": 1,
        "source_revision": revision,
        "lane": lane,
        "report_sha256": report["sha256"],
        "source_sha256": report["source_sha256"],
    }


def _verify_receipt(path: Path, directory: Path, expected: dict[str, Any]) -> str:
    receipt = path.with_name(SHARD_RECEIPT)
    if not receipt.is_file():
        raise ValueError("producer receipt missing")
    if receipt.is_symlink() or not receipt.resolve().is_relative_to(directory.resolve()):
        raise ValueError("linked or escaping producer receipt")
    with receipt.open("rb") as stream:
        raw = stream.read(MAX_RECEIPT_BYTES + 1)
    if len(raw) > MAX_RECEIPT_BYTES:
        raise ValueError("producer receipt exceeds 2 MiB")
    actual = strict_json(raw.decode("utf-8"))
    if not isinstance(actual, dict) or type(actual.get("schema_version")) is not int or actual != expected:
        raise ValueError("producer receipt disagrees with the revision, matrix lane, report or measured sources")
    return hashlib.sha256(raw).hexdigest()


def validate_bundle(
    root: Path,
    directory: Path,
    expected_reports: int,
    revision: str,
    *,
    expected_lanes: Sequence[str] = (),
    source_snapshot: dict[str, _Source] | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """Verify report contents and producer receipts across a coverage bundle.

    Parameters
    ----------
    root : Path
        Checkout with the source files referenced by the reports.
    directory : Path
        Root directory with one coverage XML and receipt per lane subdirectory.
    expected_reports : int
        Required positive report count.
    revision : str
        Exact commit expected in every producer receipt.
    expected_lanes : Sequence[str]
        Optional complete list of distinct matrix lanes.
    source_snapshot : dict or None
        Verified source identities reused by all reports in this bundle.

    Returns
    -------
    tuple
        Bundle record containing verified reports and the list of validation
        errors. Publish only when the error list is empty.
    """
    errors = []
    reports = []
    expected_sources: dict[str, str] | None = None
    paths = sorted(directory.glob("*/coverage.xml"))
    if expected_reports < 1 or len(paths) != expected_reports:
        errors.append(f"Expected {expected_reports} coverage reports, found {len(paths)}")
    if expected_lanes:
        lanes = {path.parent.name for path in paths}
        if len(expected_lanes) != expected_reports or lanes != set(expected_lanes):
            errors.append("Coverage reports must match the declared matrix lanes")
    for path in paths:
        try:
            record = inspect_report(root, path, directory, source_snapshot=source_snapshot)
            lane = path.parent.name
            record["producer_receipt_sha256"] = _verify_receipt(path, directory, shard_receipt(revision, lane, record))
            sources = record["source_sha256"]
            if expected_sources is None:
                expected_sources = sources
            elif sources != expected_sources:
                raise ValueError("coverage source set differs across reports")
            reports.append(record)
        except (OSError, ValueError, KeyError, ET.ParseError) as error:
            errors.append(f"{path.name!r} in {path.parent.name!r}: {error}")
    return {
        "measurement_kind": "python_tooling_test_coverage",
        "source_scope": "tools/",
        "source_revision": revision,
        "agent_performance_claim": False,
        "reports": reports,
    }, errors


def build_parser() -> argparse.ArgumentParser:
    """Declare coverage report, matrix and output options.

    Returns
    -------
    argparse.ArgumentParser
        Parser for the bundle verification and publication command.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--revision", help="Verify archived reports with source bytes from this Git revision")
    parser.add_argument("--expected-reports", type=int, required=True)
    parser.add_argument("--expected-lanes", nargs="+", default=())
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--github-output", type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Verify coverage reports and emit the bundle result.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments without the script name. None reads the process
        argument list.

    Returns
    -------
    int
        Zero for a verified bundle or one for reported validation errors.
        Argument parsing uses argparse's usual exit behavior.

    Notes
    -----
    Check mode compares the existing receipt. Write mode publishes a receipt
    after validation. An explicit revision reads source from committed Git
    blobs for archived reports. If requested, either mode appends verified upload paths
    to the GitHub output file after its receipt operation succeeds.
    """
    args = build_parser().parse_args(argv)
    revision = None
    errors: list[str] = []
    report: dict[str, Any] = {"reports": []}
    try:
        if args.revision is None:
            revision = source_revision(args.root)
            sources = _verified_tool_sources(args.root, revision)
        else:
            if args.github_output is not None:
                raise ValueError("Use a checked-out revision with --github-output")
            revision = _resolve_revision(args.root, args.revision)
            sources = _archived_tool_sources(args.root, revision)
        snapshot = {
            name: _Source(path, hashlib.sha256(raw).hexdigest(), len(raw.splitlines())) for name, path, raw in sources
        }
        report, errors = validate_bundle(
            args.root,
            args.directory,
            args.expected_reports,
            revision,
            expected_lanes=args.expected_lanes,
            source_snapshot=snapshot,
        )
        if not errors:
            if args.check:
                if json.loads(args.output.read_text(encoding="utf-8")) != report:
                    errors.append("Coverage bundle receipt differs from current reports or sources")
            else:
                output = args.output.parent.resolve(strict=True) / args.output.name
                write_text(output, json.dumps(report, indent=2) + "\n")
            if args.github_output and not errors:
                with args.github_output.open("a", encoding="utf-8", newline="\n") as stream:
                    stream.write("files=" + ",".join(item["path"] for item in report["reports"]) + "\n")
    except (OSError, ValueError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        errors.append(str(error))
    print(json.dumps({"errors": errors, "reports": len(report["reports"]), "source_revision": revision}))
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
