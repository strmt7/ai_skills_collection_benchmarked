# Run the diagnostics

Use these optional checks when you need a small reproducible example of the
measurement or launch pattern. Start in the directory containing the maintained
`SKILL.md`. A package wrapper links to that directory. The commands use uv to
provision Python and the declared script dependencies outside the project.
The first run needs network access or a populated cache. No driver is installed.

## Measure a real OpenCL GPU

The [OpenCL probe](../scripts/compare_opencl.py) requires a working vendor
OpenCL runtime and a device advertising `cl_khr_fp64`. List the available
GPUs first. If several appear, select the intended zero-based index with
`--device`. An empty list or a failed device query means this probe cannot
establish device performance.

```sh
uv run --no-config --no-project --no-env-file --no-build --python 3.13 --script scripts/compare_opencl.py --list
uv run --no-config --no-project --no-env-file --no-build --python 3.13 --script scripts/compare_opencl.py --size 262144 --pairs 12
```

The probe evaluates `sin(x) * exp(-x)` on double-precision vectors in
the range −2 to 2. It reuses allocations on both paths. Each OpenCL call
uploads input, launches one work item per element and waits for readback.
Two warmup pairs precede the measured pairs. Each result must match NumPy
within absolute and relative tolerances of 1e-12. The probe records the
largest absolute difference in each pair as `max_absolute_error`.

- `setup_ns` covers context, program, buffer and queue setup. It excludes
  interpreter startup, imports and enumeration. Check `warmup` for first-use costs.
- `numpy_ns` and `opencl_ns` are elapsed host times. `kernel_ns` uses OpenCL
  event profiling and excludes transfers. All three are in nanoseconds.
- `median_ratio` is the median of paired NumPy time divided by OpenCL time.
  Above one favors OpenCL. Review both orders and repeat across sizes before
  drawing a conclusion. The sample does not measure application peak memory.

Use 1 through 1,048,576 elements and an even number of pairs from 2 through 30.
The probe reports an error instead of silently switching to CPU OpenCL.
See [PyOpenCL events](https://documen.tician.de/pyopencl/runtime_queue.html)
and [buffer transfers](https://documen.tician.de/pyopencl/runtime_memory.html).

## Check CUDA logic without a GPU

The [CUDA example](../scripts/check_cuda.py) enables the CPU simulator for
its own process. It checks conversion before allocation, noncontiguous inputs,
empty vectors, invalid inputs and sizes around a block boundary. Converting
to float64 is intentional here. Check loss of integer exactness above 2⁵³
before adapting it to other data.

```sh
uv run --no-config --no-project --no-env-file --no-build --python 3.13 --script scripts/check_cuda.py
```

A successful run prints the checked cases and the number of rejected inputs.
This example requires compatible binary wheels. On Windows a long uv cache path
can exceed a native library’s path limit. For a path-length import error, retry
with a short writable `UV_CACHE_DIR` scoped to the current process. Keep the
original cache intact.

The [simulator](https://nvidia.github.io/numba-cuda/user/simulator.html) uses
the CPU. Validate compilation, device behavior and timings separately on target
hardware. See [Numba CUDA memory management](https://nvidia.github.io/numba-cuda/user/memory.html)
for transfers and allocation.
