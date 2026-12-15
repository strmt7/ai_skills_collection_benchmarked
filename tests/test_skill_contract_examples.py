"""Exercise the maintained Python examples against real iterators and pytest sessions."""

from __future__ import annotations

import os
import runpy
import subprocess
import sys
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[1] / "included/improved/skills"
GUARD = SKILLS / "pytest-required-cases/scripts/require_cases.py"
ordered_window = runpy.run_path(str(SKILLS / "python-ordered-work/scripts/ordered_window.py"))["ordered_window"]


def test_window_is_lazy_bounded_and_preserves_input_order_and_duplicates() -> None:
    seen: list[int] = []
    second = threading.Event()
    calls: list[threading.Thread] = []

    def inputs() -> Iterator[int]:
        for n in (3, 1, 1, 8, 2):
            seen.append(n)
            yield n

    def work(n: int) -> int:
        calls.append(threading.current_thread())
        if n == 3:
            assert second.wait(10)
        else:
            second.set()
        return n * 2

    with ordered_window(work, inputs(), workers=2, window=2) as stream:
        assert not seen
        assert next(stream) == 6
        assert seen == [3, 1]
        assert next(stream) == 2
        assert seen == [3, 1, 1]
        assert list(stream) == [2, 16, 4]
    assert len(calls) == 5
    assert all(not thread.is_alive() for thread in calls)


def test_window_exit_and_empty_input() -> None:
    source = iter(range(50))
    with ordered_window(str, source, workers=1, window=3) as stream:
        assert next(stream) == "0"
    assert list(stream) == []
    assert next(source) == 3
    with ordered_window(str, (), workers=1, window=1) as stream:
        assert list(stream) == []


@pytest.mark.parametrize(("workers", "window"), [(0, 1), (2, 1), (True, 1), (1, 1.5)])
def test_invalid_window(workers: int, window: object) -> None:
    with pytest.raises(ValueError, match="workers"), ordered_window(str, [1], workers=workers, window=window):
        pytest.fail("invalid dimensions were accepted")


def test_failures_are_propagated() -> None:
    def source() -> Iterator[int]:
        yield 1
        raise LookupError("source")

    with ordered_window(str, source(), workers=1, window=1) as stream:
        assert next(stream) == "1"
        with pytest.raises(LookupError, match="source"):
            next(stream)
    with ordered_window(int, ["1", "broken"], workers=1, window=2) as stream:
        assert next(stream) == 1
        with pytest.raises(ValueError, match="broken"):
            next(stream)


CASES = """
import pytest

@pytest.mark.parametrize("item", ["left", "right"])
def test_value(item):
    assert item

@pytest.mark.skip(reason="unavailable")
def test_skip():
    pass

@pytest.mark.xfail(reason="known defect")
def test_expected():
    assert False

@pytest.mark.xfail(reason="fixed?")
def test_surprise():
    pass

@pytest.fixture
def resource():
    yield
    raise ValueError("cleanup failed")

def test_cleanup(resource):
    pass

def test_broken():
    assert False
"""


@pytest.mark.parametrize(
    ("targets", "options", "code", "detail"),
    [
        (["value[left]", "value[right]"], [], 0, "2 passed"),
        (["skip"], [], 1, "setup=skipped"),
        (["expected"], [], 1, "call=xfail-marked"),
        (["surprise"], [], 1, "call=xfail-marked"),
        (["value[left]", "value[right]"], ["-k", "right"], 1, "test_value[left]: no reports"),
        (["value[left]"], ["--collect-only"], 1, "no reports"),
        (["cleanup"], [], 1, "teardown=failed"),
        (["broken"], [], 1, "call=failed"),
        (["absent"], [], 4, "no reports"),
        (["surprise"], ["--runxfail"], 4, "--runxfail"),
        (["skip", "skip"], [], 2, "distinct"),
    ],
)
def test_required_cases(tmp_path: Path, targets: list[str], options: list[str], code: int, detail: str) -> None:
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (tmp_path / "test_demo.py").write_text(CASES, encoding="utf-8")
    nodes = [f"test_demo.py::test_{name}" for name in targets]
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYTEST_")}
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    result = subprocess.run(
        [sys.executable, "-I", "-B", str(GUARD), *nodes, "--", "-q", "-p", "no:cacheprovider", *options],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=45,
        check=False,
    )
    output = result.stdout + result.stderr
    assert result.returncode == code, output
    assert detail in output, output
