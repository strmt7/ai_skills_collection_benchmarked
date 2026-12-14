"""Exercise the portable OpenCL example's measurement contract without a driver."""

from __future__ import annotations

import json
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1] / "included/improved/skills/gpu-workload-evaluation/scripts/compare_opencl.py"
)


@pytest.fixture
def probe() -> dict[str, Any]:
    return runpy.run_path(str(SCRIPT))


def test_balanced_pairs_exclude_warmup_and_validation(probe: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    elapsed = 0
    calls: list[tuple[str, int]] = []
    errors = iter(range(6))
    durations = iter([1000, 1000, 10, 30, 20, 200])
    event = SimpleNamespace(profile=SimpleNamespace(start=7, end=9))

    def numpy_call(vector: int) -> None:
        nonlocal elapsed
        calls.append(("numpy", vector))
        elapsed += next(durations)

    def opencl_call(vector: int) -> SimpleNamespace:
        nonlocal elapsed
        calls.append(("opencl", vector))
        elapsed += 10
        return event

    def verify() -> int:
        nonlocal elapsed
        elapsed += 500
        return next(errors)

    monkeypatch.setitem(probe["measure"].__globals__, "time", SimpleNamespace(perf_counter_ns=lambda: elapsed))
    result = probe["measure"]([0, 1], numpy_call, opencl_call, verify, 4)
    warmup, pairs = result["warmup"], result["pairs"]
    assert len(warmup) == 2 and len(pairs) == 4
    assert [row["max_absolute_error"] for row in warmup + pairs] == list(range(6))
    assert all(row["kernel_ns"] == 2 and row["opencl_ns"] == 10 for row in pairs)
    assert [row["numpy_ns"] for row in pairs] == [10, 30, 20, 200]
    assert result["median_ratio"] == 2.5
    assert [row["first"] for row in pairs] == ["numpy", "opencl"] * 2
    assert sorted(calls[4::2]) == [("numpy", 0), ("numpy", 1), ("opencl", 0), ("opencl", 1)]
    for (first, left), (second, right) in zip(calls[::2], calls[1::2], strict=True):
        assert first != second and left == right


def test_reject_incorrect_pair_before_reporting(probe: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    checks = 0

    def verify() -> float:
        nonlocal checks
        checks += 1
        if checks == 3:
            raise ValueError("mismatch")
        return 0.0

    event = SimpleNamespace(profile=SimpleNamespace(start=1, end=2))
    clock = SimpleNamespace(perf_counter_ns=iter(range(50)).__next__)
    monkeypatch.setitem(probe["measure"].__globals__, "time", clock)
    with pytest.raises(ValueError, match="mismatch"):
        probe["measure"]([0, 1], lambda _: None, lambda _: event, verify, 4)
    assert checks == 3


@pytest.mark.parametrize(("count", "reason"), [(0, "No OpenCL GPU"), (2, "Select an available GPU")])
def test_no_implicit_device(
    probe: dict[str, Any], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], count: int, reason: str
) -> None:
    platform = SimpleNamespace(get_devices=lambda kind: [object()] * count if kind == "gpu" else [object()])
    cl = SimpleNamespace(get_platforms=lambda: [platform], device_type=SimpleNamespace(GPU="gpu"), Error=RuntimeError)
    monkeypatch.setitem(sys.modules, "pyopencl", cl)
    assert probe["main"]([]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and reason in json.loads(captured.err)["error"]


def test_require_fp64_extension_before_allocation(probe: dict[str, Any]) -> None:
    device = SimpleNamespace(
        name="GPU", platform=SimpleNamespace(name="OpenCL"), driver_version="1", extensions="cl_khr_fp64_other"
    )
    with pytest.raises(ValueError, match="cl_khr_fp64"):
        probe["compare"](None, device, 257, 12)
