"""Capture pytest selections, then compare them as an exact partition."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
import weakref
from collections import Counter
from pathlib import Path


class Selection:
    """Observe pytest after marker and plugin selection, without parsing terminal text."""

    def __init__(self, with_sources: bool = False) -> None:
        self.with_sources = with_sources
        self.paths: list[Path] = []
        self.initial: dict[Path, str] = {}
        self.collected = 0
        self.origins: dict[int, tuple[weakref.ReferenceType, str, Path]] = {}
        self.reassigned: list[str] = []
        self.deselected = 0
        self.incomplete = 0
        self.nodes: list[str] = []

    def pytest_collectstart(self, collector) -> None:
        if self.with_sources:
            path = collector.path
            if path not in self.initial and path.is_file():
                self.initial[path] = file_digest(path)

    def pytest_itemcollected(self, item) -> None:
        # A plugin may replace or relabel items without changing the set of
        # IDs. Keep identity without retaining deselected tests and fixtures.
        self.collected += 1
        self.origins[id(item)] = (weakref.ref(item), item.nodeid, item.path)

    def pytest_deselected(self, items) -> None:
        self.deselected += len(items)

    def pytest_collectreport(self, report) -> None:
        if not report.passed:
            self.incomplete += 1

    def snapshot(self, session) -> None:
        for item in session.items:
            origin = self.origins.get(id(item))
            if origin is None or origin[1:] != (item.nodeid, item.path) or origin[0]() is not item:
                self.reassigned.append(item.nodeid)
            self.nodes.append(item.nodeid)
            if self.with_sources:
                self.paths.append(item.path)

    def checked(self, required: list[str] | None) -> list[str]:
        if self.incomplete:
            raise ValueError(f"Incomplete collection: {self.incomplete} skipped or failed collectors")
        if self.reassigned:
            raise ValueError(f"Items replaced or relabeled during collection: {self.reassigned}")
        if required is not None and (self.deselected or self.collected != len(self.nodes)):
            raise ValueError("Reference collection changed during selection. Check filters, addopts and plugins.")
        if required:
            missing = sorted(set(required).difference(self.nodes))
            if missing:
                raise ValueError(f"Reference collection lacks required cases: {missing}")
        return validate(self.nodes)


def validate(nodes: object) -> list[str]:
    """Require an unambiguous list of collected items, including parameter IDs."""
    if not isinstance(nodes, list) or not nodes or any(not isinstance(node, str) or not node for node in nodes):
        raise ValueError("Expected a nonempty array of pytest node IDs")
    if len(set(nodes)) != len(nodes):
        raise ValueError("A single collection contains repeated node IDs")
    return nodes


def file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def fingerprint(nodes: list[str], paths: list[Path], initial: dict[Path, str]) -> list[tuple[str, str]]:
    """Recheck each selected file once, without recording checkout paths."""
    checked: set[Path] = set()
    rows = []
    for node, path in zip(nodes, paths, strict=True):
        if path not in checked:
            if path not in initial:
                raise ValueError(f"No initial test file snapshot for {node}")
            if not path.is_file() or file_digest(path) != initial[path]:
                raise ValueError(f"Test file changed during collection for {node}")
            checked.add(path)
        rows.append((node, initial[path]))
    return rows


def capture(output: Path, args: list[str], *, required: list[str] | None = None, with_sources: bool = False) -> int:
    import pytest

    class Collector(Selection):
        complete = False

        @pytest.hookimpl(tryfirst=True)
        def pytest_runtestloop(self, session) -> None:
            # Pytest enters this hook even for --collect-only, after collection
            # returns normally and before session cleanup can alter the list.
            self.snapshot(session)
            self.complete = True

    observer = Collector(with_sources)
    previous = sys.pycache_prefix
    with tempfile.TemporaryDirectory() as cache:
        try:
            sys.pycache_prefix = cache
            result = pytest.main(["--collect-only", *args], plugins=[observer])
        finally:
            sys.pycache_prefix = previous
    if result != pytest.ExitCode.OK:
        return int(result)
    if not observer.complete:
        raise ValueError("Incomplete collection: pytest did not reach the selected test inventory")
    nodes = observer.checked(required)
    rows = fingerprint(nodes, observer.paths, observer.initial) if with_sources else nodes
    data = json.dumps(rows, indent=2) + "\n"
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(data)
    return 0


def read(path: Path) -> dict[str, str | None]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(rows, list) and rows and isinstance(rows[0], list):
        if not all(
            isinstance(row, list) and len(row) == 2 and isinstance(row[1], str) and re.fullmatch("[0-9a-f]{64}", row[1])
            for row in rows
        ):
            raise ValueError("Expected pairs of node ID and test file SHA-256")
        validate([node for node, _ in rows])
        return dict(rows)
    return dict.fromkeys(validate(rows))


def compare(full: Path, parts: list[Path]) -> dict[str, object]:
    """Report each way a set of disjoint selections can differ from the full collection."""
    reference = read(full)
    expected = reference.keys()
    bound = None not in reference.values()
    counts: Counter[str] = Counter()
    changed: set[str] = set()
    for part in parts:
        if part.samefile(full):
            raise ValueError(f"Job and reference must be separate captures: {part}")
        selected = read(part)
        if bound != (None not in selected.values()):
            raise ValueError("Use --with-sources for every collection or none")
        counts.update(selected.keys())
        changed.update(node for node in expected & selected.keys() if reference[node] != selected[node])
    missing = expected - counts.keys()
    extra = counts.keys() - expected
    repeated = {node for node, count in counts.items() if count > 1}
    return {
        "ok": not (missing or extra or repeated or changed),
        **({"changed_sources": sorted(changed)} if bound else {}),
        "expected": len(expected),
        "selected": counts.total(),
        "missing": sorted(missing),
        "unexpected": sorted(extra),
        "overlap": sorted(repeated),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    actions = parser.add_subparsers(dest="action", required=True)
    for action, help_text in (
        ("reference", "Collect an unfiltered reference and reject deselection"),
        ("capture", "Collect one job with its intended filters"),
    ):
        collect = actions.add_parser(action, help=help_text, allow_abbrev=False)
        if action == "reference":
            collect.add_argument(
                "--require",
                action="append",
                default=[],
                metavar="NODEID",
                help="Require a known case. Repeat before output.",
            )
        collect.add_argument(
            "--with-sources", action="store_true", help="Include the SHA-256 of each selected test file"
        )
        collect.add_argument("output", type=Path)
        collect.add_argument("pytest_args", nargs=argparse.REMAINDER, help="pytest selection arguments after --")
    check = actions.add_parser("check", help="Compare one or more selection files against the reference")
    check.add_argument("full", type=Path)
    check.add_argument("parts", type=Path, nargs="+")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.action in ("reference", "capture"):
            return capture(
                args.output,
                args.pytest_args,
                required=args.require if args.action == "reference" else None,
                with_sources=args.with_sources,
            )
        report = compare(args.full, args.parts)
    except (ImportError, OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
