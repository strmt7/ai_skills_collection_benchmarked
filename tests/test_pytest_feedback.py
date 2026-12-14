"""Run only authored fixtures in disposable child interpreters, never archived predictions."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import _pytest_feedback
import pytest

_DRIVER = """
import json, runpy, sys
from pathlib import Path
import pytest

draft = Path("test_draft.py")
plugin = runpy.run_path(sys.argv[1])["DraftFeedback"](draft)
status = pytest.main(["-q", "-p", "no:cacheprovider", "--confcutdir=.", str(draft), *sys.argv[2:]], plugins=[plugin])
Path("events.json").write_text(json.dumps(plugin.summary(status)), encoding="utf-8")
raise SystemExit(status)
"""


def _observe(tmp_path: Path, source: str, *args: str) -> dict:
    (tmp_path / "test_draft.py").write_text(source, encoding="utf-8")
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-c", _DRIVER, _pytest_feedback.__file__, *args],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        timeout=30,
        check=False,
    )
    text = (tmp_path / "events.json").read_text(encoding="utf-8")
    assert "private" not in text and "test_draft" not in text and str(tmp_path) not in text
    report = json.loads(text)
    assert report["collection_finished"] and report["exit_code"] == result.returncode
    return report


def test_runtime_signals_are_separate_and_exclude_messages(tmp_path: Path):
    row = _observe(
        tmp_path,
        """import pytest
def test_private():
    print('private output')
    raise AssertionError('private explanation')

@pytest.fixture
def broken():
    yield
    raise RuntimeError('private teardown')

def test_second(broken):
    assert 2 + 3 == 5

def test_missing(private_fixture):
    pass
""",
    )
    assert row["selected"] == 3 and row["exit_code"] == 1
    assert row["events"] == {
        "setup.passed": 2,
        "call.passed": 1,
        "call.failed": 1,
        "setup.failed": 1,
        "teardown.passed": 2,
        "teardown.failed": 1,
    }
    assert row["failures"] == [
        {"item": 1, "phase": "call", "error": "AssertionError", "line": 4},
        {"item": 2, "phase": "teardown", "error": "RuntimeError", "line": 9},
        {"item": 3, "phase": "setup", "error": "Other", "line": None},
    ]


def test_skips_expected_failures_and_deselection_are_visible(tmp_path: Path):
    row = _observe(
        tmp_path,
        """import pytest
@pytest.mark.skip(reason='private')
def test_disabled(): pass
@pytest.mark.xfail(reason='private')
def test_known(): assert False
@pytest.mark.xfail(reason='private', strict=False)
def test_new(): pass
def test_normal(): pass
def test_exclude(): pass
""",
        "-k",
        "not exclude",
    )
    assert (row["selected"], row["deselected"], row["exit_code"]) == (4, 1, 0)
    assert row["events"]["call.passed"] == row["events"]["setup.skipped"] == 1
    assert row["events"]["call.xfailed"] == row["events"]["call.xpassed"] == 1
    assert not row["failures"]


@pytest.mark.parametrize(
    ("draft", "exit_code", "events"),
    [
        ("# empty", 5, {}),
        ("def test_broken(", 2, {"collection.failed": 1}),
        ("import pytest\npytest.skip('private',allow_module_level=True)", 5, {"collection.skipped": 1}),
    ],
)
def test_collection_outcomes(tmp_path: Path, draft: str, exit_code: int, events: dict):
    row = _observe(tmp_path, draft)
    assert (row["selected"], row["exit_code"], row["events"]) == (0, exit_code, events)


def test_failed_examples_are_bounded_without_truncating_counts(tmp_path: Path):
    row = _observe(
        tmp_path,
        """import pytest
class privateError(Exception): pass
@pytest.mark.parametrize("value", range(31))
def test_example(value):
    raise privateError(value)
""",
    )
    assert row["selected"] == row["events"]["call.failed"] == 31
    assert len(row["failures"]) == 12 and row["omitted_failures"] == 19
    assert all(r["error"] == "Other" and r["line"] == 5 for r in row["failures"])
