"""Bounded pytest observations for one draft in an already isolated development trial.

This plugin neither launches tests nor grades a submission. Use a fresh pytest
process and an independently qualified runner. Never expose the grader to it.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest

_LIMIT = 12
_ERRORS = frozenset(
    {
        "AssertionError",
        "AttributeError",
        "Failed",
        "ImportError",
        "IndexError",
        "KeyError",
        "ModuleNotFoundError",
        "NameError",
        "RuntimeError",
        "TypeError",
        "ValueError",
        "ZeroDivisionError",
    }
)


class DraftFeedback:
    """Summarize one serial pytest invocation without copying any free-form test output."""

    def __init__(self, draft: Path, *, track_items: bool = False) -> None:
        if not __debug__:
            raise ValueError("Python optimization can remove assertions from the observed draft or its helpers")
        self.draft = draft.resolve(strict=True)
        self._draft_sha256 = hashlib.sha256(self.draft.read_bytes()).hexdigest() if track_items else None
        self._items: list[list[str]] | None = [] if track_items else None
        self._indices: dict[str, int] = {}
        self._next_item = 1
        self._order_changed = False
        self._counts: Counter[str] = Counter()
        self._examples: list[dict[str, Any]] = []
        self._deselected = 0
        self._finished = False

    def pytest_deselected(self, items: list[Any]) -> None:
        self._deselected += len(items)

    def pytest_collectreport(self, report: Any) -> None:
        if report.failed:
            self._counts["collection.failed"] += 1
        elif report.skipped:
            self._counts["collection.skipped"] += 1

    def pytest_collection_finish(self, session: Any) -> None:
        for index, item in enumerate(session.items, 1):
            if Path(str(item.fspath)).resolve() != self.draft or item.nodeid in self._indices:
                raise ValueError("Expected distinct tests from one draft")
            self._indices[item.nodeid] = index
            if self._items is not None:
                self._items.append([])
        self._finished = True

    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_runtest_makereport(self, item: Any, call: Any) -> Generator[None, Any, None]:
        result = yield
        report = result.get_result()
        phase = report.when
        outcome = report.outcome
        if phase not in ("setup", "call", "teardown") or outcome not in ("passed", "failed", "skipped"):
            raise ValueError("Unsupported pytest event")
        if hasattr(report, "wasxfail"):
            outcome = "xpassed" if report.passed else "xfailed"
        event = f"{phase}.{outcome}"
        self._counts[event] += 1
        if self._items is not None:
            index = self._indices[item.nodeid]
            # A plugin can reschedule items even after collection finishes.
            if index != self._next_item:
                self._order_changed = True
            if phase == "teardown":
                self._next_item += 1
            self._items[index - 1].append(event)
        if outcome != "failed" or len(self._examples) >= _LIMIT:
            return

        failure = call.excinfo
        kind = failure.typename if failure else None
        line = None
        if failure:
            for frame in failure.traceback:
                if Path(str(frame.path)).resolve() == self.draft:
                    line = frame.lineno + 1
        self._examples.append(
            {
                "item": self._indices[item.nodeid],
                "phase": phase,
                "error": kind if kind in _ERRORS else "Other",
                "line": line,
            }
        )

    def summary(self, exit_code: int) -> dict[str, Any]:
        """Keep exit, collection and each execution phase separate, including partial runs."""
        failures = sum(self._counts[f"{phase}.failed"] for phase in ("setup", "call", "teardown"))
        report: dict[str, Any] = {
            "exit_code": int(exit_code),
            "collection_finished": self._finished,
            "selected": len(self._indices),
            "deselected": self._deselected,
            "events": dict(sorted(self._counts.items())),
            "failures": list(self._examples),
            "omitted_failures": failures - len(self._examples),
        }
        if self._items is not None:
            if hashlib.sha256(self.draft.read_bytes()).hexdigest() != self._draft_sha256:
                raise ValueError("The tracked draft changed during observation")
            report["draft_sha256"] = self._draft_sha256
            if self._order_changed:
                report["execution_order_changed"] = True
            report["items"] = [
                [hashlib.sha256(nodeid.encode()).hexdigest(), list(events)]
                for nodeid, events in zip(self._indices, self._items, strict=True)
            ]
        return report
