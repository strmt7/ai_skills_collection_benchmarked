"""Exercise the maintained Python examples against real iterators and pytest sessions."""

from __future__ import annotations

import gc
import hashlib
import os
import py_compile
import runpy
import subprocess
import sys
import threading
import weakref
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from itertools import product, repeat
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[1] / "included/improved/skills"
GUARD = SKILLS / "pytest-required-cases/scripts/require_cases.py"
ordered_window = runpy.run_path(str(SKILLS / "python-ordered-work/scripts/ordered_window.py"))["ordered_window"]


def test_ordered_groups_match_independent_boundaries_and_accept_unhashable_values() -> None:
    example = runpy.run_path(str(SKILLS / "python-ordered-work/examples/run_lengths.py"))
    runs = example["runs"]
    assert example["check"](runs) == 127
    for length in range(6):
        for source in product(("a", "b", "c"), repeat=length):
            starts = [i for i in range(length) if i == 0 or source[i] != source[i - 1]]
            ends = starts[1:] + [length] if starts else []
            expected = [(source[i], j - i) for i, j in zip(starts, ends, strict=True)]
            assert list(runs(iter(source))) == expected
    values = [[1], [1], [2], [1]]
    assert list(runs(iter(values))) == [([1], 2), ([2], 1), ([1], 1)]


def test_ordered_group_checks_reject_plausible_mistakes() -> None:
    example = runpy.run_path(str(SKILLS / "python-ordered-work/examples/run_lengths.py"))
    check = example["check"]
    runs = example["runs"]
    with pytest.raises(AssertionError, match="split run"):
        check(lambda source: ((value, 1) for value in source))
    with pytest.raises(AssertionError, match="changed sequence"):
        check(lambda source: runs(sorted(source)))
    with pytest.raises(AssertionError, match="invalid count"):
        check(lambda source: ((value, True) for value in source))
    with pytest.raises(AssertionError, match="invalid shape"):
        check(lambda source: repeat((0, 1)))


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


@pytest.mark.parametrize(("workers", "window"), [(1, 1), (1, 2), (2, 4)])
@pytest.mark.parametrize("take", [1, 5, 17])
def test_window_limits_source_advances_before_each_delivery(workers: int, window: int, take: int) -> None:
    delivered: list[int] = []
    pulls: list[int] = []

    def source() -> Iterator[int]:
        for position in range(17):
            pulls.append(position)
            # A refill just before returning a result can exceed the limit
            # even if a check just after next() would see no excess.
            assert len(pulls) - len(delivered) <= window
            yield position // 2

    with ordered_window(int, source(), workers=workers, window=window) as stream:
        for _ in range(take):
            delivered.append(next(stream))
        consumed = len(pulls)
    assert len(pulls) == consumed
    assert delivered == [i // 2 for i in range(take)]


def test_window_releases_completed_input_while_the_consumer_pauses() -> None:
    released = threading.Event()

    class Payload:
        pass

    def produce(_: int) -> Payload:
        item = Payload()
        weakref.finalize(item, released.set)
        return item

    with ordered_window(type, map(produce, range(1)), workers=1, window=1) as stream:
        assert next(stream) is Payload
        # The worker may still be dropping its reference after publishing the result.
        assert released.wait(5)


@pytest.mark.parametrize("failure", ["worker", "source"])
def test_saved_failure_releases_unconsumed_results(failure: str) -> None:
    released = threading.Event()
    ready = threading.Event()

    class Payload:
        pass

    def work(index: int) -> Payload:
        if index == 0:
            raise LookupError("worker")
        value = Payload()
        weakref.finalize(value, released.set)
        ready.set()
        return value

    def source() -> Iterator[int]:
        if failure == "worker":
            yield 0
        yield 1
        assert ready.wait(5)
        if failure == "source":
            raise LookupError("source")

    with (
        pytest.raises(LookupError, match=failure) as saved,
        ordered_window(work, source(), workers=1, window=3) as stream,
    ):
        next(stream)
    gc.collect()
    assert released.is_set()
    assert saved.value.__traceback__ is not None


def test_saved_source_failure_does_not_keep_the_worker_owner() -> None:
    class Client:
        def fetch(self, value: int) -> int:
            return value

    def broken() -> Iterator[int]:
        yield 1
        raise LookupError("producer failed")

    client = Client()
    owner = weakref.ref(client)
    with (
        pytest.raises(LookupError, match="producer failed") as saved,
        ordered_window(client.fetch, broken(), workers=1, window=2) as stream,
    ):
        next(stream)
    del client
    gc.collect()
    assert owner() is None
    assert saved.value.__traceback__ is not None


@pytest.fixture
def third_cancelled(monkeypatch: pytest.MonkeyPatch) -> threading.Event:
    cancelled = threading.Event()

    class Pool(ThreadPoolExecutor):
        def submit(self, fn, /, *args, **kwargs):
            future = super().submit(fn, *args, **kwargs)
            if args == (2,):
                future.add_done_callback(lambda done: cancelled.set() if done.cancelled() else None)
            return future

    monkeypatch.setitem(ordered_window.__wrapped__.__globals__, "ThreadPoolExecutor", Pool)
    return cancelled


def test_early_exit_keeps_the_producer_alive_until_started_calls_finish(third_cancelled: threading.Event) -> None:
    started = threading.Event()
    closed = threading.Event()
    observed: list[tuple[bool, bool]] = []

    def source() -> Iterator[int]:
        try:
            yield from range(4)
        finally:
            closed.set()

    def work(value: int) -> int:
        if value == 1:
            started.set()
            observed.append((third_cancelled.wait(5), closed.is_set()))
        return value

    with ordered_window(work, source(), workers=1, window=3) as stream:
        assert next(stream) == 0
        assert started.wait(5)
    gc.collect()
    assert observed == [(True, False)]
    assert closed.is_set()


@pytest.mark.parametrize("stop", ["source", "worker", "close"])
def test_closed_stream_cancels_the_queue_before_context_exit(stop: str, third_cancelled: threading.Event) -> None:
    started = threading.Event()
    release = threading.Event()
    ran: list[int] = []

    def work(value: int) -> int:
        ran.append(value)
        if value == 0 and stop == "worker":
            raise LookupError("worker")
        if value == 1:
            started.set()
            assert release.wait(5)
        return value

    def inputs() -> Iterator[int]:
        yield 0
        yield 1
        assert started.wait(5)
        yield 2
        if stop == "source":
            raise LookupError("source")

    with ordered_window(work, inputs(), workers=1, window=4) as stream:
        try:
            if stop == "close":
                assert next(stream) == 0
                stream.close()
            else:
                with pytest.raises(LookupError, match=stop):
                    next(stream)
            assert third_cancelled.is_set()
            assert list(stream) == []
        finally:
            release.set()
    assert ran == [0, 1]


@pytest.mark.parametrize("stop", ["close", "worker", "source"])
def test_closed_stream_releases_queued_inputs_while_a_worker_is_busy(stop: str) -> None:
    started = threading.Event()
    release = threading.Event()
    finished = threading.Event()

    class Payload:
        pass

    queued: list[weakref.ReferenceType[Payload]] = []

    def produce(index: int) -> int | Payload:
        if index < 2:
            return index
        assert started.wait(10)
        if index == 3:
            raise LookupError("source")
        payload = Payload()
        queued.append(weakref.ref(payload))
        return payload

    def work(value: int | Payload) -> int:
        assert isinstance(value, int), "cancelled input reached the worker"
        if value == 0 and stop == "worker":
            raise LookupError("worker")
        if value == 1:
            started.set()
            try:
                assert release.wait(10)
            finally:
                finished.set()
        return value

    inputs = map(produce, range(4 if stop == "source" else 3))
    with ordered_window(work, inputs, workers=1, window=4) as stream:
        try:
            if stop == "close":
                assert next(stream) == 0
                stream.close()
            else:
                with pytest.raises(LookupError, match=stop):
                    next(stream)
            gc.collect()
            assert not finished.is_set()
            assert len(queued) == 1 and queued[0]() is None
        finally:
            release.set()
    assert finished.is_set()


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


@pytest.mark.parametrize("distribution", ["-n1", "--dist=load --tx=popen"])
def test_required_cases_reject_distributed_collection_before_import(tmp_path: Path, distribution: str) -> None:
    (tmp_path / "pytest.ini").write_text(f"[pytest]\naddopts = {distribution}\n", encoding="utf-8")
    (tmp_path / "test_demo.py").write_text(
        "from pathlib import Path\nPath('collected').touch()\ndef test_ok(): pass\n", encoding="utf-8"
    )
    target = ["test_demo.py::test_ok"]
    result = _run_guard(tmp_path, target, "-p", "xdist.plugin")
    assert result.returncode == pytest.ExitCode.USAGE_ERROR
    assert "serial" in result.stderr and not (tmp_path / "collected").exists()
    retry = _run_guard(tmp_path, target, "-p", "xdist.plugin", "-n0")
    assert retry.returncode == 0, retry.stderr
    assert (tmp_path / "collected").is_file()


@pytest.mark.parametrize("module", ["orders", "test_orders"])
@pytest.mark.parametrize("mode", ["plain", "rewrite"])
def test_required_cases_run_current_source_with_a_timestamp_collision(tmp_path: Path, module: str, mode: str) -> None:
    (tmp_path / "pytest.ini").write_bytes(b"[pytest]\n")
    (tmp_path / "orders.py").write_bytes(b"def total(): return 7\n")
    (tmp_path / "test_orders.py").write_bytes(
        b"from orders import total\n\ndef test_total():\n    assert total() == 7\n"
    )
    source = tmp_path / f"{module}.py"
    original = source.read_bytes()
    timestamp = 1_700_000_000
    os.utime(source, (timestamp, timestamp))
    bytecode = tmp_path / "__pycache__" / f"{module}.{sys.implementation.cache_tag}.pyc"
    py_compile.compile(
        str(source), cfile=str(bytecode), doraise=True, invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP
    )
    cached = bytecode.read_bytes()
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYTEST_")}
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    for value, code in ((b"8", 1), (b"7", 0)):
        source.write_bytes(original.replace(b"7", value))
        os.utime(source, (timestamp, timestamp))
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                str(GUARD),
                "test_orders.py::test_total",
                "--",
                "-q",
                "-p",
                "no:cacheprovider",
                f"--assert={mode}",
            ],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            timeout=45,
            check=False,
        )
        assert result.returncode == code, result.stdout + result.stderr
        assert ("AssertionError" if code else "1 passed") in result.stdout
        assert bytecode.read_bytes() == cached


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


def _run_guard(tmp_path: Path, args: list[str], *options: str) -> subprocess.CompletedProcess[str]:
    if not (tmp_path / "pytest.ini").exists():
        (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYTEST_")}
    return subprocess.run(
        [sys.executable, "-I", "-B", str(GUARD), *args, "--", "-q", "-p", "no:cacheprovider", *options],
        cwd=tmp_path,
        env={**env, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
        capture_output=True,
        text=True,
        timeout=45,
        check=False,
    )


def test_witness_preserves_exit_and_binds_the_failure_to_unchanged_test_bytes(tmp_path):
    source = tmp_path / "test_balance.py"
    source.write_bytes(b"from bank import balance\ndef test_balance():\n    assert balance() == 0\n")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    args = ["--witness", "test_balance.py::test_balance"]
    for body, code, detail in [
        ("return 0", 0, "passed"),
        ("return 1", 1, "assertion line=3"),
        ("assert False", 1, None),
        ("raise ValueError()", 1, None),
    ]:
        (tmp_path / "bank.py").write_text(f"def balance(): {body}\n", encoding="utf-8")
        result = _run_guard(tmp_path, args)
        assert result.returncode == code, result.stderr
        lines = [line for line in result.stderr.splitlines() if line.startswith("Witness ")]
        assert lines == ([f"Witness {args[1]} sha256={digest} {detail}"] if detail else [])


@pytest.mark.parametrize(
    "source",
    [
        "import pytest\n@pytest.mark.xfail\ndef test_a(): assert False",
        "def test_a(): raise AssertionError('manual')",
        "def test_a(): raise AssertionError('manual'); assert True",
        "def helper(): assert False\ndef test_a(): helper()",
        "def test_a():\n    def nested(): assert False\n    nested()",
        "from pathlib import Path\ndef test_a(): Path(__file__).unlink()",
        "def teardown_function(): assert False\ndef test_a(): assert False",
        "def test_a(): open(__file__, 'a').write('# changed')",
    ],
)
def test_witness_rejects_ambiguous_evidence(tmp_path, source):
    (tmp_path / "test_a.py").write_text(source + "\n", encoding="utf-8")
    result = _run_guard(tmp_path, ["--witness", "test_a.py::test_a"])
    assert result.returncode == 1, result.stderr
    assert "Witness " not in result.stderr


@pytest.mark.parametrize("mode", [[], ["--whole-file"], ["--witness"]])
@pytest.mark.parametrize("change", ["callable", "replacement"])
def test_required_case_rejects_passing_substitute_with_same_id(tmp_path, mode, change):
    (tmp_path / "test_demo.py").write_bytes(b"def test_required(): assert False\n")
    edit = (
        "item.obj = substitute"
        if change == "callable"
        else "items[0] = pytest.Function.from_parent(item.parent, name=item.name, callobj=substitute)"
    )
    (tmp_path / "conftest.py").write_text(
        f"import pytest\ndef substitute(): pass\ndef pytest_collection_modifyitems(items):\n    item, = items\n    {edit}\n",
        encoding="utf-8",
    )
    result = _run_guard(tmp_path, [*mode, "test_demo.py::test_required"])
    assert result.returncode == 1, result.stdout + result.stderr
    assert "changed after collection" in result.stderr and "Witness " not in result.stderr


def test_witness_accepts_direct_parameterized_method_failure(tmp_path):
    (tmp_path / "test_demo.py").write_bytes(
        b"import pytest\nclass TestJob:\n    @pytest.mark.parametrize('n', [0])\n"
        b"    def test_count(self, n):\n        assert n > 0\n"
    )
    result = _run_guard(tmp_path, ["--witness", "test_demo.py::TestJob::test_count[0]"])
    assert result.returncode == 1 and "assertion line=5" in result.stderr


@pytest.mark.parametrize(
    "hook,detail",
    [
        ("def pytest_runtest_call(item): item.obj = lambda: None", "changed after collection"),
        (
            "def pytest_runtest_protocol(item):\n"
            "    for phase in ('setup', 'call', 'teardown'):\n"
            "        report = pytest.TestReport(item.nodeid, item.location, {}, 'passed', None, phase)\n"
            "        item.ihook.pytest_runtest_logreport(report=report)\n"
            "    return True",
            "without a verified call",
        ),
    ],
)
def test_witness_rejects_unverified_call_despite_passing_reports(tmp_path, hook, detail):
    (tmp_path / "test_demo.py").write_bytes(b"def test_required(): assert False\n")
    (tmp_path / "conftest.py").write_text(f"import pytest\n{hook}\n", encoding="utf-8")
    result = _run_guard(tmp_path, ["--witness", "test_demo.py::test_required"])
    assert "1 passed" in result.stdout, result.stdout + result.stderr
    assert result.returncode == 1 and detail in result.stderr
    assert "Witness " not in result.stderr


@pytest.mark.parametrize(
    ("sibling", "options", "detail"),
    [
        ("assert False", [], "call=failed"),
        ("pytest.skip('unavailable')", [], "call=skipped"),
        ("pytest.xfail('known issue')", [], "call=xfail-marked"),
        ("pass", ["-k", "required"], "no reports"),
    ],
)
def test_whole_file_checks_siblings_even_if_target_passes(tmp_path, sibling, options, detail):
    (tmp_path / "test_jobs.py").write_text(
        f"import pytest\ndef test_required(): pass\ndef test_neighbor(): {sibling}\n", encoding="utf-8"
    )
    targets = ["test_jobs.py::test_required"]
    assert _run_guard(tmp_path, targets, *options).returncode == 0
    result = _run_guard(tmp_path, ["--whole-file", *targets], *options)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "test_jobs.py::test_neighbor" in result.stderr and detail in result.stderr


def test_whole_file_requires_native_subtests_and_rejects_skipped_modules(tmp_path):
    source = tmp_path / "test_jobs.py"
    source.write_bytes(
        b"def test_required(): pass\ndef test_batch(subtests):\n    with subtests.test(msg='empty'): assert True\n"
    )
    args = ["--whole-file", "test_jobs.py::test_required"]
    parent = "test_jobs.py::test_batch"
    undeclared = _run_guard(tmp_path, args)
    assert undeclared.returncode == 1 and parent in undeclared.stderr
    declared = _run_guard(tmp_path, [*args, parent, "--expect-label", parent, "empty"])
    assert declared.returncode == 0, declared.stderr
    source.write_bytes(b"import pytest\npytest.skip('unavailable', allow_module_level=True)\n")
    skipped = _run_guard(tmp_path, args)
    assert skipped.returncode != 0 and "collection skipped" in skipped.stderr


def test_whole_file_keeps_required_ids_and_runs_each_file_once(tmp_path):
    (tmp_path / "test_jobs.py").write_text(
        "import pytest\n@pytest.mark.parametrize('i',[1,2])\ndef test_job(i): pass\ndef test_neighbor(): pass\n",
        encoding="utf-8",
    )
    (tmp_path / "test_other.py").write_bytes(b"def test_other(): pass\n")
    args = ["--whole-file", "test_jobs.py::test_job[1]", "test_jobs.py::test_job[2]", "test_other.py::test_other"]
    result = _run_guard(tmp_path, args)
    assert result.returncode == 0 and "4 passed" in result.stdout, result.stderr
    missing = _run_guard(tmp_path, [*args, "test_jobs.py::test_removed"])
    assert missing.returncode == 1 and "test_removed: no reports" in missing.stderr
    (tmp_path / "conftest.py").write_bytes(b"def pytest_collection_modifyitems(items): items.pop(2)\n")
    dropped = _run_guard(tmp_path, args)
    assert dropped.returncode == 1 and "test_neighbor: no reports" in dropped.stderr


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
    (tmp_path / "test_demo.py").write_text(CASES, encoding="utf-8")
    nodes = [f"test_demo.py::test_{name}" for name in targets]
    result = _run_guard(tmp_path, nodes, *options)
    output = result.stdout + result.stderr
    assert result.returncode == code, output
    assert detail in output, output


@pytest.mark.parametrize(
    ("action", "expected", "status", "detail"),
    [
        ("pass", 2, 0, ""),
        ("pass", None, 1, "expected 0 passing subtests"),
        ("pass", 1, 1, "passed=2"),
        ("pass", 3, 1, "passed=2"),
        ("empty", 2, 1, "no subtest reports"),
        ("pytest.skip('unavailable')", 2, 1, "skipped=1"),
        ("pytest.xfail('pending')", 2, 1, "xfail-marked=1"),
        ("assert False", 2, 1, "failed=1"),
    ],
)
def test_required_subtests(tmp_path: Path, action: str, expected: int | None, status: int, detail: str) -> None:
    node = "test_demo.py::test_accounts"
    body = "pass" if action == "empty" else action
    size = 0 if action == "empty" else 2
    (tmp_path / "test_demo.py").write_text(
        "import pytest\ndef test_accounts(subtests):\n"
        f"    for i in range({size}):\n"
        "        with subtests.test(i=i):\n"
        f"            if i: {body}\n",
        encoding="utf-8",
    )
    options = [] if expected is None else ["--expect-subtests", node, str(expected)]
    result = _run_guard(tmp_path, [node, *options])
    assert result.returncode == status, result.stdout + result.stderr
    if status:
        assert detail in result.stderr
    else:
        assert "Required case incomplete" not in result.stderr


@pytest.mark.parametrize(
    ("labels", "missing"),
    [
        (["closed", "open"], ""),
        (["open", "open"], "closed"),
        (["pending", "closed"], "open"),
        ([None, "closed"], "open"),
        (["Open", "closed"], "open"),
    ],
)
def test_required_subtest_labels(tmp_path: Path, labels: list[str | None], missing: str) -> None:
    node = "test_demo.py::test_accounts"
    (tmp_path / "test_demo.py").write_text(
        "def test_accounts(subtests):\n"
        f"    for account in {labels!r}:\n"
        "        with subtests.test(msg=account): assert account != 'invalid'\n",
        encoding="utf-8",
    )
    if labels == ["open", "open"]:
        assert _run_guard(tmp_path, [node, "--expect-subtests", node, "2"]).returncode == 0
    result = _run_guard(tmp_path, [node, "--expect-label", node, "open", "--expect-label", node, "closed"])
    assert result.returncode == int(bool(missing)), result.stdout + result.stderr
    if missing:
        assert f"missing subtest labels: {missing!r}" in result.stderr


@pytest.mark.parametrize(("extra", "detail"), [("pass", "passed=2"), ("pytest.skip()", "skipped=1")])
def test_subtest_label_requires_exactly_one_pass(tmp_path: Path, extra: str, detail: str) -> None:
    node = "test_demo.py::test_state"
    (tmp_path / "test_demo.py").write_text(
        "import pytest\ndef test_state(subtests):\n"
        "    with subtests.test(msg='open'): pass\n"
        f"    with subtests.test(msg='open'): {extra}\n",
        encoding="utf-8",
    )
    result = _run_guard(tmp_path, [node, "--expect-label", node, "open"])
    assert result.returncode == 1
    assert detail in result.stderr


def test_subtest_labels_are_scoped_to_the_parent(tmp_path: Path) -> None:
    (tmp_path / "test_demo.py").write_text(
        "import pytest\n@pytest.mark.parametrize('name', ['open', 'closed'])\n"
        "def test_accounts(name, subtests):\n"
        "    with subtests.test(msg=name): assert name\n",
        encoding="utf-8",
    )
    first, second = (f"test_demo.py::test_accounts[{name}]" for name in ("open", "closed"))
    args = [first, second, "--expect-label", first, "closed", "--expect-label", second, "open"]
    result = _run_guard(tmp_path, args)
    assert result.returncode == 1
    assert result.stderr.count("missing subtest labels") == 2


@pytest.mark.parametrize(
    "extra",
    [
        ["--expect-label", "a::case", "open"],
        ["--expect-label", "a::case", "  "],
        ["--expect-label", "other::case", "closed"],
        ["--expect-subtests", "a::case", "1"],
    ],
)
def test_subtest_label_declarations_are_unambiguous(extra: list[str]) -> None:
    main = runpy.run_path(str(GUARD))["main"]
    with pytest.raises(SystemExit) as exc:
        main(["a::case", "--expect-label", "a::case", "open", *extra])
    assert exc.value.code == 2


def test_subtest_counts_cannot_move_between_parent_ids(tmp_path: Path) -> None:
    (tmp_path / "test_demo.py").write_text(
        "import pytest\n@pytest.mark.parametrize('size', [1, 2])\n"
        "def test_accounts(size, subtests):\n"
        "    for i in range(size):\n"
        "        with subtests.test(i=i): assert i < size\n",
        encoding="utf-8",
    )
    one, two = (f"test_demo.py::test_accounts[{n}]" for n in (1, 2))
    args = [one, two, "--expect-subtests", one, "1", "--expect-subtests", two, "2"]
    assert _run_guard(tmp_path, args).returncode == 0
    args[4], args[7] = args[7], args[4]
    mismatch = _run_guard(tmp_path, args)
    assert mismatch.returncode == 1
    assert one in mismatch.stderr and two in mismatch.stderr
    assert _run_guard(tmp_path, [*args, "--expect-subtests", one, "1"]).returncode == 2


@pytest.mark.parametrize("bad", [["other::case", "1"], ["a::case", "0"], ["a::case", "bad"], ["a::case", "-1"]])
def test_subtest_count_must_be_positive_and_bound_to_a_target(bad: list[str]) -> None:
    main = runpy.run_path(str(GUARD))["main"]
    with pytest.raises(SystemExit) as exc:
        main(["a::case", "--expect-subtests", *bad])
    assert exc.value.code == 2


@pytest.mark.parametrize(
    ("flags", "assertions", "status"),
    [([], "plain", 1), ([], "rewrite", 1), (["-O"], "plain", 2), (["-O"], "rewrite", 2), (["-OO"], "rewrite", 2)],
)
def test_required_checks_keep_helper_assertions(tmp_path: Path, flags: list[str], assertions: str, status: int) -> None:
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (tmp_path / "checks.py").write_text(
        'def verify(total):\n    assert total == 4, "wrong product"\n', encoding="utf-8"
    )
    (tmp_path / "test_product.py").write_text(
        'from pathlib import Path\nfrom checks import verify\nPath("collected").touch()\ndef test_amount(): verify(5)\n',
        encoding="utf-8",
    )
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYTEST_")}
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            *flags,
            str(GUARD),
            "test_product.py::test_amount",
            "--",
            "-q",
            "-p",
            "no:cacheprovider",
            f"--assert={assertions}",
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=45,
        check=False,
    )
    output = result.stdout + result.stderr
    assert result.returncode == status, output
    assert (tmp_path / "collected").exists() is (not flags)
    assert ("Python optimization" if flags else "wrong product") in output
