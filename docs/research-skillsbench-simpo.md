# SkillsBench SimPO development-task review

SkillsBench v1.1 pins the public `simpo-code-reproduction` task at
`55bfe69`. Its verifier loads the initial archive, deletes it and invokes the
test program. It checks the new file's existence and modification time, then
compares values from the initial archive.
[Task](https://github.com/benchflow-ai/skillsbench/tree/55bfe693f2a19f6b2f29aca3f54fe98b9d994668/tasks/simpo-code-reproduction) · [Verifier](https://github.com/benchflow-ai/skillsbench/blob/55bfe693f2a19f6b2f29aca3f54fe98b9d994668/tasks/simpo-code-reproduction/verifier/test_outputs.py)

A Linux component control accepted correct initial data followed by correct
data, wrong values or a wrong key. It rejected incorrect initial data, missing
regenerated output and a simulated subprocess failure. The reproducer checks
both pinned source hashes, uses temporary paths, and simulates the subprocess
and environment-info file. It rejects changed sources and optimized Python.
Use its `--help` for input requirements.
[Reproducer](../artifacts/research/2026-10-30/skillsbench-simpo-regeneration/reproduce.py) · [Python 3.10 with NumPy 1.24.2](../artifacts/research/2026-10-30/skillsbench-simpo-regeneration/linux-py310-result.json) · [Python 3.12 with NumPy 2.4.4](../artifacts/research/2026-10-30/skillsbench-simpo-regeneration/linux-py312-result.json)

The control tests a verifier behavior on public development data. It simulates
subprocess execution, supplies no model score and gives no frequency estimate for real
submissions. Preserve the upstream verifier and predeclare any corrected rule
in a separate evaluation protocol.

## Separate snapshot comparison control

The comparison checks the pinned reference digest and requires one finite,
real floating-point loss vector of exactly 100 elements. Wrong keys, shapes,
values or nonfinite data fail. Missing input and invalid references yield an
unavailable result.
[Comparator](../benchmarks/component-controls/simpo-postrun/compare.py) · [Synthetic cases](../artifacts/research/2026-11-02/simpo-postrun-comparison/qualification.json)

Both rules use `rtol=1e-5` and `atol=1e-6`. The control places the reference on
the right of `numpy.allclose`, where the original initial comparison places
the generated values. Relative tolerance depends on that operand.
[NumPy allclose](https://numpy.org/doc/stable/reference/generated/numpy.allclose.html)

The control compares supplied snapshots from an exposed development task.
Generation, freshness, scientific validity and agent performance require
separate evidence.
Run the comparison with Python 3.13 and the hashes in the
[Linux](../benchmarks/component-controls/simpo-postrun/requirements-linux.txt) or
[Windows](../benchmarks/component-controls/simpo-postrun/requirements-windows.txt)
component lock. In a dedicated Linux environment with `uv`, install the pinned
comparison and test dependencies, then pass the separately obtained reference NPZ.

```sh
uv pip sync --require-hashes --only-binary :all: benchmarks/component-controls/simpo-postrun/requirements-linux.txt
python benchmarks/component-controls/simpo-postrun/reproduce.py --reference path/to/loss.npz
```

Use the Windows lock on Windows. Install NumPy before invoking `--help`.
The command prints five synthetic comparison outcomes and the reference digest.

A separate development-task candidate calibrates acceptance cases against the
frozen verifier and two repairs with a simulated subprocess.
[Development task](../benchmarks/agent-effectiveness/development/simpo-verifier-v1/TASK.md)
