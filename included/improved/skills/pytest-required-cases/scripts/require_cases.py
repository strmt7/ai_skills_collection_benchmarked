"""Run exact pytest cases and require a clean execution of every target."""

from __future__ import annotations

import argparse
import ast
import hashlib
import sys
import tempfile
from collections import Counter
from collections.abc import Generator
from pathlib import Path

import pytest


class Witness:
    """Identify a direct assertion failure without turning it into a pass."""

    def __init__(self, node: str) -> None:
        self.node = node
        self.path = Path(node.partition("::")[0]).resolve(strict=True)
        source = self.path.read_bytes()
        self.digest = hashlib.sha256(source).hexdigest()
        statements = [item for item in ast.walk(ast.parse(source)) if isinstance(item, ast.stmt)]
        counts = Counter(
            item.lineno for item in statements if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
        )
        self.lines = {item.lineno for item in statements if isinstance(item, ast.Assert) and counts[item.lineno] == 1}
        self.line: int | None = None

    def pytest_runtest_makereport(self, item: pytest.Item, call: pytest.CallInfo[object]) -> None:
        error = call.excinfo
        if item.nodeid != self.node or call.when != "call" or error is None or error.type is not AssertionError:
            return
        frame = error.traceback[-1]
        # A helper in the same source file can also contain a direct assert.
        if not isinstance(item, pytest.Function) or frame.frame.raw.f_code is not getattr(item.obj, "__code__", None):
            return
        line = frame.lineno + 1
        if Path(str(frame.path)).resolve() == self.path and line in self.lines:
            self.line = line

    def report(self, observer: CaseReports, status: int) -> bool:
        try:
            current = hashlib.sha256(self.path.read_bytes()).hexdigest()
        except OSError as exc:
            print(f"Cannot recheck witness source: {exc}", file=sys.stderr)
            return False
        if current != self.digest:
            print("Test file changed during execution", file=sys.stderr)
            return False
        phases = observer.phases[self.node]
        if (
            observer.collection_errors
            or self.node not in observer.called
            or any(observer.subtests.values())
            or len(observer.phases) != 1
        ):
            return False
        if status == pytest.ExitCode.OK and phases == ["setup=passed", "call=passed", "teardown=passed"]:
            detail = "passed"
        elif (
            status == pytest.ExitCode.TESTS_FAILED
            and phases == ["setup=passed", "call=failed", "teardown=passed"]
            and self.line is not None
        ):
            detail = f"assertion line={self.line}"
        else:
            return False
        print(f"Witness {self.node} sha256={self.digest} {detail}", file=sys.stderr)
        return True


class CaseReports:
    """Observe pytest reports without changing selection, marks or outcomes."""

    def __init__(
        self, targets: list[str], expected: dict[str, int], labels: dict[str, set[str]], *, whole_file: bool = False
    ) -> None:
        self.whole_file = whole_file
        self.collection_errors: list[str] = []
        self.origins: dict[str, tuple[pytest.Item, Path, object]] = {}
        self.called: set[str] = set()
        self.phases: dict[str, list[str]] = {node: [] for node in targets}
        self.expected = expected | {node: len(names) for node, names in labels.items()}
        self.missing = {node: names.copy() for node, names in labels.items()}
        self.subtests: dict[str, Counter[str]] = {node: Counter() for node in targets}

    def pytest_configure(self, config: pytest.Config) -> None:
        # The private bytecode cache is local to this interpreter. An xdist
        # worker could import stale code and return a complete passing report.
        if config.getoption("dist", default="no") != "no":
            raise pytest.UsageError("Required cases need serial execution. Disable pytest-xdist with -n0.")
        if config.getoption("runxfail"):
            raise pytest.UsageError("Required cases cannot run with --runxfail")

    def pytest_itemcollected(self, item: pytest.Item) -> None:
        # Record siblings before marker, keyword and plugin deselection.
        # Predeclared targets remain required even if they disappeared.
        if self.whole_file and item.nodeid not in self.phases:
            self.phases[item.nodeid] = []
            self.subtests[item.nodeid] = Counter()
        if item.nodeid in self.phases:
            if item.nodeid in self.origins:
                self.collection_errors.append(f"{item.nodeid}: duplicate collected ID")
            self.origins[item.nodeid] = (item, item.path, item.obj if isinstance(item, pytest.Function) else None)

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_runtest_call(self, item: pytest.Item) -> Generator[None, object, object]:
        node = item.nodeid
        if node not in self.phases:
            return (yield)
        origin = self.origins.pop(node, None)

        def matches() -> bool:
            return (
                origin is not None
                and origin[0] is item
                and item.nodeid == node
                and item.path == origin[1]
                and (not isinstance(item, pytest.Function) or item.obj is origin[2])
            )

        unchanged = matches()
        try:
            return (yield)
        finally:
            if unchanged and matches():
                self.called.add(node)
            else:
                self.collection_errors.append(f"{node}: required item changed after collection or ran twice")

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        if self.whole_file and not report.passed:
            self.collection_errors.append(f"{report.nodeid}: collection {report.outcome}")

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        phases = self.phases.get(report.nodeid)
        if phases is None:
            if self.whole_file:
                self.collection_errors.append(f"{report.nodeid}: unexpected {report.when} report")
            return
        outcome: str = "xfail-marked" if hasattr(report, "wasxfail") else report.outcome
        if isinstance(report, getattr(pytest, "SubtestReport", ())):
            if report.when != "call" or phases != ["setup=passed"]:
                outcome = "out-of-order"
            self.subtests[report.nodeid][outcome] += 1
            if report.nodeid in self.missing:
                # The exact count also rejects extras once every label has appeared.
                message = report.context.msg
                if isinstance(message, str):
                    self.missing[report.nodeid].discard(message)
        else:
            phases.append(f"{report.when}={outcome}")

    def incomplete(self) -> list[str]:
        required = ["setup=passed", "call=passed", "teardown=passed"]
        gaps = []
        for node, phases in self.phases.items():
            if phases != required:
                gaps.append(f"{node}: {', '.join(phases) or 'no reports'}")
            elif node not in self.called:
                gaps.append(f"{node}: passing reports without a verified call")
        for node, counts in self.subtests.items():
            expected = self.expected.get(node, 0)
            if counts.total() != expected or counts["passed"] != expected:
                details = ", ".join(f"{key}={value}" for key, value in sorted(counts.items()))
                gaps.append(f"{node}: expected {expected} passing subtests, {details or 'no subtest reports'}")
        for node, missing in self.missing.items():
            if missing:
                gaps.append(f"{node}: missing subtest labels: {', '.join(map(repr, sorted(missing)))}")
        return self.collection_errors + gaps


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("nodeids", nargs="+", help="Exact node IDs from collection, relative to the pytest root")
    parser.add_argument("--witness", action="store_true", help="Trace one test's digest and direct assertion failure")
    parser.add_argument(
        "--whole-file",
        action="store_true",
        help="Run each named file once and require all collected cases plus every named ID to pass",
    )
    parser.add_argument(
        "--expect-subtests",
        nargs=2,
        action="append",
        default=[],
        metavar=("NODEID", "COUNT"),
        help="Require a positive count of passing native subtests for a selected parent. Repeat per parent.",
    )
    parser.epilog = "Pass pytest options after --. The requested node IDs or their files are added automatically."
    parser.add_argument(
        "--expect-label",
        nargs=2,
        action="append",
        default=[],
        metavar=("NODEID", "MESSAGE"),
        help="Require each native subtest msg exactly once. Repeat per label instead of declaring a count.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    split = args.index("--") if "--" in args else len(args)
    parser = build_parser()
    options = parser.parse_args(args[:split])
    targets = options.nodeids
    if sys.flags.optimize:
        parser.error("Python optimization can remove assertions. Disable -O, -OO and PYTHONOPTIMIZE.")
    if len(set(targets)) != len(targets) or any("::" not in node for node in targets):
        parser.error("Provide distinct, fully qualified pytest node IDs")
    expected: dict[str, int] = {}
    for node, count in options.expect_subtests:
        if node not in targets or node in expected:
            parser.error("Declare subtests once per selected parent")
        try:
            expected[node] = int(count)
        except ValueError:
            parser.error("Expected a positive subtest count")
        if expected[node] < 1:
            parser.error("Expected a positive subtest count")
    labels: dict[str, set[str]] = {}
    for node, message in options.expect_label:
        if node not in targets or node in expected:
            parser.error("Use either labels or a count for each selected parent")
        names = labels.setdefault(node, set())
        if not message.strip() or message in names:
            parser.error("Provide distinct nonblank subtest labels per parent")
        names.add(message)
    selection = targets
    if options.whole_file:
        selection = list(dict.fromkeys(node.partition("::")[0] for node in targets))
        if not all(Path(file).is_file() for file in selection):
            parser.error("--whole-file requires node IDs from existing files relative to the pytest root")
    witness = None
    if options.witness:
        if len(targets) != 1 or options.whole_file or expected or labels:
            parser.error("--witness requires one ordinary test without --whole-file or subtest declarations")
        try:
            witness = Witness(targets[0])
        except (OSError, SyntaxError, ValueError) as exc:
            parser.error(f"Cannot read witness source: {exc}")
    observer = CaseReports(targets, expected, labels, whole_file=options.whole_file or witness is not None)
    # Even -B reads timestamp-valid bytecode. Give collection and imports a
    # fresh cache without deleting or refreshing any caller-owned files.
    previous = sys.pycache_prefix
    with tempfile.TemporaryDirectory() as cache:
        try:
            sys.pycache_prefix = cache
            status = pytest.main(
                [*selection, *args[split + 1 :]], plugins=[observer, witness] if witness else [observer]
            )
        finally:
            sys.pycache_prefix = previous
    gaps = observer.incomplete()
    if witness and not witness.report(observer, status):
        gaps.append("No conclusive single-case evidence")
    for gap in gaps:
        print(f"Required case incomplete: {gap}", file=sys.stderr)
    return int(status or (pytest.ExitCode.TESTS_FAILED if gaps else pytest.ExitCode.OK))


if __name__ == "__main__":
    raise SystemExit(main())
