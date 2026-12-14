# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.5.5", "pyopencl==2026.1.5"]
# ///
"""Compare a float64 vector transform on NumPy and an explicitly selected OpenCL GPU."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time

KERNEL = """
#pragma OPENCL EXTENSION cl_khr_fp64 : enable
__kernel void transform(__global const double *x, __global double *y) {
    const size_t i = get_global_id(0);
    y[i] = sin(x[i]) * exp(-x[i]);
}
"""


def devices(cl):
    """Enumerate GPU devices without a prompt or implicit CPU fallback."""
    return [d for p in cl.get_platforms() for d in p.get_devices(cl.device_type.GPU)]


def describe(device):
    return {
        "platform": device.platform.name,
        "name": device.name,
        "driver": device.driver_version,
        "fp64": "cl_khr_fp64" in device.extensions.split(),
    }


def measure(inputs, numpy_call, opencl_call, verify, pairs):
    """Time both calls on the same input. Exclude verification and event queries."""
    order = (("numpy", numpy_call), ("opencl", opencl_call))
    rows = []
    for i in range(pairs + 2):
        # Each vector runs first on each backend once per four pairs.
        x = inputs[(0, 1, 1, 0)[i % 4]]
        row = {"first": order[0][0]}
        for name, run in order:
            start = time.perf_counter_ns()
            event = run(x)
            elapsed = time.perf_counter_ns() - start
            if elapsed <= 0:
                raise ValueError("Increase --size beyond the timer resolution")
            row[name + "_ns"] = elapsed
            if name == "opencl":
                row["kernel_ns"] = event.profile.end - event.profile.start
                if row["kernel_ns"] < 0:
                    raise ValueError("Inconsistent device timestamps")
            del event
        row["max_absolute_error"] = verify()
        rows.append(row)
        order = order[::-1]
    return dict(
        warmup=rows[:2],
        pairs=rows[2:],
        median_ratio=statistics.median(r["numpy_ns"] / r["opencl_ns"] for r in rows[2:]),
    )


def compare(cl, device, size, pairs):
    """Time a warmed pipeline from host input through completion on the host."""
    if not describe(device)["fp64"]:
        raise ValueError("This example requires cl_khr_fp64")
    if not 1 <= size <= 1_048_576 or not 2 <= pairs <= 30 or pairs % 2:
        raise ValueError("Use 1..1048576 elements and an even number of pairs from 2 to 30")

    import numpy as np

    inputs = np.random.default_rng(42).uniform(-2, 2, (2, size))
    cpu, gpu, scratch = np.empty((3, size))
    start = time.perf_counter_ns()
    context = cl.Context([device])
    program = cl.Program(context, KERNEL).build()
    kernel = cl.Kernel(program, "transform")
    source = cl.Buffer(context, cl.mem_flags.READ_ONLY, cpu.nbytes)
    target = cl.Buffer(context, cl.mem_flags.WRITE_ONLY, gpu.nbytes)
    with cl.CommandQueue(context, properties=cl.command_queue_properties.PROFILING_ENABLE) as queue:
        setup_ns = time.perf_counter_ns() - start

        def numpy_call(x):
            np.sin(x, out=cpu)
            np.negative(x, out=scratch)
            np.exp(scratch, out=scratch)
            np.multiply(cpu, scratch, out=cpu)

        def opencl_call(x):
            upload = cl.enqueue_copy(queue, source, x, is_blocking=False)
            event = kernel(queue, x.shape, None, source, target, wait_for=[upload])
            cl.enqueue_copy(queue, gpu, target, wait_for=[event], is_blocking=True)
            return event

        def verify():
            if not np.allclose(cpu, gpu, rtol=1e-12, atol=1e-12, equal_nan=False):
                raise ValueError("Result differs from NumPy")
            np.subtract(cpu, gpu, out=scratch)
            np.abs(scratch, out=scratch)
            return float(scratch.max())

        summary = measure(inputs, numpy_call, opencl_call, verify, pairs)
    return dict(
        device=describe(device),
        size=size,
        setup_ns=setup_ns,
        **summary,
        versions=dict(numpy=np.__version__, pyopencl=cl.VERSION_TEXT),
    )


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="List GPUs in selection order, starting at zero")
    parser.add_argument("--device", type=int, help="GPU index, required if multiple GPUs are present")
    parser.add_argument("--size", type=int, default=262144)
    parser.add_argument("--pairs", type=int, default=12)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        import pyopencl as cl
    except ImportError as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 1
    try:
        available = devices(cl)
        if args.list:
            print(json.dumps([describe(d) for d in available]))
            return 0
        if not available:
            raise ValueError("No OpenCL GPU. Check the installed vendor runtime.")
        index = 0 if args.device is None and len(available) == 1 else args.device
        if index is None or not 0 <= index < len(available):
            raise ValueError("Select an available GPU using --list and --device")
        print(json.dumps(compare(cl, available[index], args.size, args.pairs), allow_nan=False))
        return 0
    except (cl.Error, ImportError, RuntimeError, ValueError, MemoryError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
