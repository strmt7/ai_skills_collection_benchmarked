"""Run only authored fixtures in disposable child interpreters, never archived predictions."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import _pytest_feedback
import pytest
import validate_intact_test_runs as intact

_DRIVER = """
import json, runpy, sys
from pathlib import Path
import pytest

draft = Path("test_draft.py")
plugin = runpy.run_path(sys.argv[1])["DraftFeedback"](draft, track_items=sys.argv[2] == "True")
status = pytest.main(["-q", "-p", "no:cacheprovider", "--confcutdir=.", str(draft), *sys.argv[3:]], plugins=[plugin])
Path("events.json").write_text(json.dumps(plugin.summary(status)), encoding="utf-8")
raise SystemExit(status)
"""


def _observe(tmp_path: Path, source: str, *args: str, track: bool = False) -> dict:
    (tmp_path / "test_draft.py").write_text(source, encoding="utf-8")
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-c", _DRIVER, _pytest_feedback.__file__, str(track), *args],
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
    if track:
        report["outcome"] = intact.classify(report, result.returncode, intact._terminal_counts(result.stdout))
    else:
        assert "items" not in report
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


def _node(name: str) -> str:
    return hashlib.sha256(f"test_draft.py::{name}".encode()).hexdigest()


def test_equal_pass_counts_can_hide_a_regression(tmp_path: Path):
    original = """import pytest
@pytest.mark.parametrize("value", [1, 2], ids=["private-a", "private-b"])
def test_pair(value):
    assert value == 1
def test_same(): pass
"""
    before = _observe(tmp_path, original, track=True)
    revised = original.replace("value == 1", "value == 2").replace("def test_same(): pass", "")
    after = _observe(tmp_path, "def test_same(): pass\n" + revised, track=True)
    assert before["events"] == after["events"]
    assert intact.compare_items(before, after) == {
        "added": [],
        "removed": [],
        "lost_passes": [_node("test_pair[private-a]")],
        "new_call_failures": [_node("test_pair[private-a]")],
        "repaired_calls": [_node("test_pair[private-b]")],
        "retained_passes": 1,
        "phase_changes": {
            _node("test_pair[private-a]"): {"before": before["items"][0][1], "after": after["items"][1][1]},
            _node("test_pair[private-b]"): {"before": before["items"][1][1], "after": after["items"][2][1]},
        },
    }
    changes: tuple[dict[str, object], ...] = (
        {"items": None},
        {"items": [None, *before["items"][1:]]},
        {"items": [[before["items"][0][0], [1]], *before["items"][1:]]},
        {"items": before["items"][:-1]},
        {"items": before["items"][:2] + before["items"][:1]},
        {"items": before["items"][::-1], "failures": [{"item": 1, "phase": "call"}]},
        {"items": [[before["items"][0][0], []], *before["items"][1:]]},
        {"items": [[before["items"][0][0], ["call.passed"]], *before["items"][1:]]},
        {"events": {}},
        {"deselected": 1},
        {"outcome": "collection_error"},
    )
    for change in changes:
        with pytest.raises(ValueError):
            intact.compare_items({**before, **change}, after)


def test_lost_passes_include_removals_skips_and_teardown_errors(tmp_path: Path):
    before = _observe(tmp_path, "def test_a(): pass\ndef test_b(): pass\ndef test_c(): pass\n", track=True)
    after = _observe(
        tmp_path,
        """import pytest
@pytest.fixture
def late():
    yield
    raise RuntimeError("private")
def test_c(late): pass
def test_a(): pytest.skip("private")
def test_new(): pass
""",
        track=True,
    )
    result = intact.compare_items(before, after)
    assert result["removed"] == [_node("test_b")]
    assert result["added"] == [_node("test_new")]
    assert result["lost_passes"] == sorted(_node(name) for name in ("test_a", "test_b", "test_c"))
    assert not result["repaired_calls"] and result["retained_passes"] == 0

    changes = result["phase_changes"]
    assert changes[_node("test_b")]["after"] == []
    assert changes[_node("test_new")]["before"] == []
    assert changes[_node("test_a")]["after"][1] == "call.skipped"
    assert changes[_node("test_c")]["after"][-1] == "teardown.failed"


def test_replacing_a_failure_with_an_exclusion_or_fixture_error_is_visible(tmp_path: Path):
    before = _observe(
        tmp_path, "def test_a(): assert False\ndef test_b(): assert False\ndef test_c(): assert False", track=True
    )
    after = _observe(
        tmp_path,
        """import pytest
@pytest.mark.skip(reason="private")
def test_a(): assert False
@pytest.mark.xfail(reason="private")
def test_b(): assert False
def test_c(private_fixture): assert False
""",
        track=True,
    )
    result = intact.compare_items(before, after)
    assert not result["lost_passes"] and not result["repaired_calls"]
    assert result["added"] == result["removed"] == []
    changes = result["phase_changes"]
    assert len(changes) == 3
    assert all(row["before"] == ["setup.passed", "call.failed", "teardown.passed"] for row in changes.values())
    assert changes[_node("test_a")]["after"] == ["setup.skipped", "teardown.passed"]
    assert changes[_node("test_b")]["after"] == ["setup.passed", "call.xfailed", "teardown.passed"]
    assert changes[_node("test_c")]["after"] == ["setup.failed", "teardown.passed"]


def test_a_passing_revision_can_lose_fault_detection(tmp_path: Path):
    # Positive divisor, floor quotient, nonnegative remainder. Only one
    # pair satisfies both the identity and the remainder bounds for -7.
    def run(body: str, *, altered: bool = False) -> dict:
        operation = "lambda n, d: (int(n / d), n % d)" if altered else "divmod"
        (tmp_path / "arithmetic.py").write_text(f"divide = {operation}\n", encoding="utf-8")
        return _observe(tmp_path, "from arithmetic import divide\n" + body, track=True)

    draft = """def test_negative():
    q, r = divide(-7, 3)
    assert 3 * q + r == -7
    assert 0 <= r < 3

def test_exact():
    q, r = divide(6, 3)
    assert (q, r) == (2, 1)
"""
    repair = draft.replace("(2, 1)", "(2, 0)")
    weakened = repair.replace("assert 3 * q + r == -7", "assert isinstance(q, int)")
    original = run(draft)
    assert original["failures"] == [{"item": 2, "phase": "call", "error": "AssertionError", "line": 9}]
    witness = [_node("test_negative")]
    assert intact.fault_detections(original, run(draft, altered=True)) == witness
    for revision, expected in ((repair, witness), (weakened, [])):
        reference = run(revision)
        assert reference["outcome"] == "clean"
        changes = intact.compare_items(original, reference)
        assert not changes["lost_passes"] and changes["repaired_calls"] == [_node("test_exact")]
        assert intact.fault_detections(reference, run(revision, altered=True)) == expected


@pytest.mark.parametrize("hook", ["pytest_collection_modifyitems", "pytest_runtestloop"])
def test_order_effect_cannot_count_as_fault_detection(tmp_path: Path, hook: str):
    # Identical draft, no product change. Only the scheduling hook differs.
    draft = """cache = []

def test_empty():
    assert not cache

def test_write():
    cache.append(1)
"""
    original = _observe(tmp_path, draft, track=True)
    assert original["outcome"] == "clean"
    (tmp_path / "conftest.py").write_text(
        f"import pytest\n@pytest.hookimpl(tryfirst=True)\ndef {hook}(session):\n    session.items.reverse()\n",
        encoding="utf-8",
    )
    reordered = _observe(tmp_path, draft, track=True)
    assert reordered["outcome"] == "failed"
    for pair in ((original, reordered), (reordered, original)):
        with pytest.raises(ValueError, match="order"):
            intact.fault_detections(*pair)


def test_observer_rejects_draft_replaced_during_run(tmp_path: Path):
    draft = tmp_path / "test_draft.py"
    draft.write_bytes(b"def test_a(): assert True\n")
    observer = _pytest_feedback.DraftFeedback(draft, track_items=True)
    assert observer.summary(0)["draft_sha256"] == hashlib.sha256(draft.read_bytes()).hexdigest()
    draft.write_bytes(b"def test_a(): assert False\n")
    with pytest.raises(ValueError, match="draft changed"):
        observer.summary(0)


def test_same_node_id_with_a_changed_assertion_is_not_a_fault_pair(tmp_path: Path):
    good = _observe(tmp_path, "def test_a(): assert 1 == 1\n", track=True)
    edited = _observe(tmp_path, "def test_a(): assert 1 == 2\n", track=True)
    with pytest.raises(ValueError, match="draft"):
        intact.fault_detections(good, edited)
    for invalid in (None, "", "0" * 63, True):
        broken = dict(good, draft_sha256=invalid)
        with pytest.raises(ValueError, match="draft"):
            intact.fault_detections(broken, broken)


def test_equal_fault_counts_can_hide_a_lost_detection(tmp_path: Path):
    def run(index: int, values: tuple[int, int]) -> dict:
        (tmp_path / "bounds.py").write_text(f"values = {values}\n", encoding="utf-8")
        return _observe(
            tmp_path, f"from bounds import values\ndef test_bound(): assert values[{index}] == {index}\n", track=True
        )

    before, after = (run(i, (0, 1)) for i in range(2))
    faults = [{"lower": run(i, (1, 1)), "upper": run(i, (0, 0))} for i in range(2)]
    changes = intact.compare_faults(before, faults[0], after, faults[1])
    assert changes["lost_faults"] == ["lower"]
    assert changes["gained_faults"] == ["upper"]
    assert changes["witnesses"] == {
        "lower": {"before": [_node("test_bound")], "after": []},
        "upper": {"before": [], "after": [_node("test_bound")]},
    }
    for left, right in (({}, {}), (faults[0], {"upper": faults[1]["upper"]}), ({" ": before}, {" ": after})):
        with pytest.raises(ValueError, match="fault"):
            intact.compare_faults(before, left, after, right)


def test_invalid_fault_pairs_are_unmeasured(tmp_path: Path):
    draft = "from subject import *\n"
    subject = tmp_path / "subject.py"
    subject.write_text("def test_a(): pass\n", encoding="utf-8")
    good = _observe(tmp_path, draft, track=True)
    for source in (
        "def test_other(): assert False\n",
        "def test_a(missing_fixture): pass\n",
        "import pytest\ndef test_a(): pytest.skip('absent')\n",
        "def test_a(\n",
    ):
        subject.write_text(source, encoding="utf-8")
        invalid = _observe(tmp_path, draft, track=True)
        assert invalid["draft_sha256"] == good["draft_sha256"]
        if "test_other" in source:
            assert invalid["items"][0][0] == _node("test_other")
        for left, right in ((good, invalid), (invalid, good)):
            with pytest.raises(ValueError):
                intact.fault_detections(left, right)


def test_one_corrected_fault_can_leave_a_suite_failing(tmp_path: Path):
    # Both endpoints were swapped. Each repair corrects one endpoint only.
    tests = {
        "first": "def test_first(): assert first((2, 5)) == 2\n",
        "last": "def test_last(): assert last((2, 5)) == 5\n",
    }

    def run(body: str, corrected: str | None) -> dict:
        left, right = (0 if corrected == "first" else 1), (1 if corrected == "last" else 0)
        code = f"def first(x): return x[{left}]\ndef last(x): return x[{right}]\n"
        (tmp_path / "endpoints.py").write_text(code, encoding="utf-8")
        return _observe(tmp_path, "from endpoints import first, last\n" + body, track=True)

    for name, body in [*tests.items(), ("both", "".join(tests.values()))]:
        faulty = run(body, None)
        assert faulty["outcome"] == "failed"
        for corrected in tests:
            reference = run(body, corrected)
            expected = [_node("test_" + corrected)] if name in (corrected, "both") else []
            assert intact.fault_detections(reference, faulty) == expected
            if name == "both":
                assert reference["outcome"] == "failed"


@pytest.mark.parametrize("flag", ["-O", "-OO"])
def test_optimized_python_cannot_produce_feedback(tmp_path: Path, flag: str) -> None:
    (tmp_path / "test_draft.py").write_text(
        'from pathlib import Path\nPath("collected").touch()\ndef test_amount(): assert 5 == 4\n', encoding="utf-8"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-B", flag, "-c", _DRIVER, _pytest_feedback.__file__, "True", "--assert=plain"],
        cwd=tmp_path,
        env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert result.returncode != 0 and b"Python optimization" in result.stderr
    assert not (tmp_path / "collected").exists()
    assert not (tmp_path / "events.json").exists()
