# /// script
# requires-python = ">=3.12,<3.15"
# dependencies = [
#     "numpy==2.5.5",
#     "numba==0.68.1",
#     "numba-cuda==0.30.4",
#     "nvidia-cuda-runtime==13.5.76",
# ]
# ///
"""Check CUDA launch geometry and float64 conversion with the CPU simulator."""

import json
import math
import os
import sys

import numpy as np

if __name__ == "__main__":
    os.environ["NUMBA_ENABLE_CUDASIM"] = "1"

from numba import config, cuda


@cuda.jit
def _transform(source, target):
    index = cuda.grid(1)
    if index < source.size:
        value = source[index]
        target[index] = math.sin(value) * math.exp(-value)


def transform(values):
    """Return sin(x) times exp(-x) on a fresh array. Never overwrite the input."""
    values = np.asarray(values)
    if values.ndim != 1 or values.dtype.kind not in "iuf":
        raise TypeError("Expected a one-dimensional real numeric array")
    source = np.ascontiguousarray(values, dtype=np.float64)
    if not source.size:
        return np.empty_like(source)
    if not np.isfinite(source).all() or source.min() < -math.log(sys.float_info.max):
        raise ValueError("Expected finite values with representable exp(-x)")
    device_input = cuda.to_device(source)
    device_output = cuda.device_array_like(device_input)
    threads = 256
    blocks = (device_input.size + threads - 1) // threads
    _transform[blocks, threads](device_input, device_output)
    return device_output.copy_to_host()


def main():
    if not config.ENABLE_CUDASIM:
        raise RuntimeError("Run as a standalone script with the CUDA simulator")
    inputs = [
        np.array([1, 2], dtype=np.int32),
        np.linspace(-2, 2, 514, dtype=np.float32)[::2],
        np.arange(256, dtype=np.uint16)[::-1],
        np.array([0], dtype=np.int8),
        np.array([-1, 1], dtype=np.float16),
        *(np.linspace(-2, 2, count) for count in (0, 1, 255, 256, 257, 513)),
    ]
    rows = []
    for vector in inputs:
        before = vector.copy()
        result = transform(vector)
        doubles = before.astype(np.float64)
        expected = np.sin(doubles) * np.exp(-doubles)
        np.testing.assert_array_equal(vector, before)
        np.testing.assert_allclose(result, expected, rtol=1e-12, atol=1e-12, equal_nan=False)
        if result.dtype != np.float64 or result.shape != before.shape or np.shares_memory(vector, result):
            raise AssertionError("Output type, shape or ownership differs")
        rows.append(
            dict(
                dtype=str(vector.dtype),
                count=len(vector),
                stride=vector.strides[0],
                max_absolute_error=float(np.max(np.abs(result - expected), initial=0.0)),
            )
        )
    invalid = [
        ([[1]], TypeError),
        ([1j], TypeError),
        (["1"], TypeError),
        ([np.nan], ValueError),
        ([np.inf], ValueError),
        ([-1000.0], ValueError),
    ]
    for value, error in invalid:
        try:
            transform(value)
        except error:
            continue
        raise AssertionError("Invalid input accepted")

    print(json.dumps(dict(valid=rows, rejected=len(invalid), simulator=True), indent=2))


if __name__ == "__main__":
    main()
