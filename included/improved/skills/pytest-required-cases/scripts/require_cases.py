"""Run exact pytest cases and require a clean execution of every target."""

from __future__ import annotations

import argparse
import sys

import pytest


class CaseReports:
    """Observe pytest reports without changing selection, marks or outcomes."""

    def __init__(self, targets: list[str]) -> None:
        self.phases: dict[str, list[str]] = {node: [] for node in targets}

    def pytest_configure(self, config: pytest.Config) -> None:
        if config.getoption("runxfail"):
            raise pytest.UsageError("Required cases cannot run with --runxfail")

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.nodeid in self.phases:
            outcome = "xfail-marked" if hasattr(report, "wasxfail") else report.outcome
            self.phases[report.nodeid].append(f"{report.when}={outcome}")

    def incomplete(self) -> list[str]:
        required = ["setup=passed", "call=passed", "teardown=passed"]
        return [
            f"{node}: {', '.join(phases) or 'no reports'}" for node, phases in self.phases.items() if phases != required
        ]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("nodeids", nargs="+", help="Exact node IDs from collection, relative to the pytest root")
    parser.epilog = "Pass pytest options after --. The requested node IDs are added automatically."
    return parser


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    split = args.index("--") if "--" in args else len(args)
    parser = build_parser()
    targets = parser.parse_args(args[:split]).nodeids
    if len(set(targets)) != len(targets) or any("::" not in node for node in targets):
        parser.error("Provide distinct, fully qualified pytest node IDs")
    observer = CaseReports(targets)
    status = pytest.main([*targets, *args[split + 1 :]], plugins=[observer])
    gaps = observer.incomplete()
    for gap in gaps:
        print(f"Required case incomplete: {gap}", file=sys.stderr)
    return int(status or (pytest.ExitCode.TESTS_FAILED if gaps else pytest.ExitCode.OK))


if __name__ == "__main__":
    raise SystemExit(main())
