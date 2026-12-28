# BigCodeBench development study

**Grader qualified. No Muse score yet.** The installed Python guide
previously gained one pass on [24 EvalPlus tasks](../../2026-12-27/muse-python-transfer/README.md).
This study asks whether that same text helps with library calls. It
measures direct delivery. Discovery and tool use need separate studies.

## What was checked

The [protocol](../../../../benchmarks/agent-effectiveness/development/muse-library-functions/README.md)
fixes 32 assignments from the [Full v0.1.4 source](https://huggingface.co/datasets/bigcode/bigcodebench/tree/b74c0d0bf70d2c0bc459be537895cca163007f1a).
The [selection code](../../../../tools/_bigcodebench.py) reads only IDs,
Complete prompts and library metadata before selecting. Sixteen tasks
use NumPy or pandas and 16 use other libraries. These filtered tasks do
not represent all 1,140 [BigCodeBench problems](https://arxiv.org/abs/2406.15877).

| Offline check | Result |
|---|---:|
| Original reference accepted | 32 of 32 |
| Empty module rejected | 32 of 32 |
| Distinct test methods counted within their original classes | 205 |
| Frozen requests independently reconstructed | 64 of 64 |

Each control ran in a separate disposable offline container. The
[publisher evaluator](https://github.com/bigcode-project/bigcodebench)
ran uncalibrated. The method count comes from the source. It does not
show how many tests ran before each failure. The empty module checks
basic rejection only. Even valid tests can miss a wrong answer.

## Reproduce the checks

Use a private working directory for data, model settings and evidence.
Place `v0.1.4-00000-of-00001.parquet` and the exact
[wheel files](../../../../benchmarks/agent-effectiveness/development/muse-library-functions/wheels.json)
in `$assets`. PyArrow reads the source. Wheels are inputs to the isolated
Linux evaluator only. The lock includes Pillow 13.0.0, which has an
unresolved project audit finding. Keep the release hold and qualify a
replacement environment separately once a compatible fix is available.

Use an approved runtime manifest and new private control and grade
directories under the checkout's ignored `.venv`. The control run
executes publisher code. Review the [runtime](../../../../tools/_bigcodebench_runtime.py)
and confirm capacity before running. The check and freeze commands
perform no container execution or inference.

```powershell
$study = @("tools/muse_bigcodebench.py", "--assets", $assets, "--controls", $controls)
python @study qualify --runtime $runtime
python @study check
python tools/verify_muse_inputs.py --study bigcodebench --assets $assets --json
python @study freeze --directory $paired --model-file $modelFile
```

Stop on any nonzero exit. Check the [review](review.json) for the frozen
plan and control digests. A different control digest requires investigation
even if the totals match. Never replace a failed task.

## After collection

Only use the authorized on-demand Muse profile. Check capacity before
loading and throughout the run. Collect the readiness control and 64
independent requests in order. Separate messages cannot prove server
memory erasure. Audit the entire run before grading.

```powershell
python tools/audit_muse_isolation.py --study bigcodebench --assets $assets `
  --directory $paired --responses $responses --json
$grade = @("--directory", $paired, "--responses", $responses, "--results", $grades)
python @study grade @grade --runtime $runtime
python @study replay @grade
```

A missing response, incomplete container run or failed replay leaves the
study unresolved. Keep partial evidence private and report the gap. A
publisher timeout on a submitted module counts as a failed solution.
Report both groups separately and retain all failures and truncations.
All 32 tasks are reserved for development regardless of outcome.
