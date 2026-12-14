# Windows benchmark process limits

The Windows runner now stops a subject when its Job Object reports
active-process exhaustion. It retains the scheduled attempt, process
record and available transcript. Grading requires an uninterrupted run
even when the CLI produced a successful exit before the final resource
check. Ordinary command exit codes remain part of the task evidence.

A scripted Codex CLI 0.177.4 control reached the active-process limit
with one yielded shell and a second launch under a four-process budget.
Windows issued its process-limit notification. The runner stopped and
reported exit 124 with zero owned processes left. The foreground
control at four and the yielded control at 32 completed. A separate
32-process control completed 24 serial commands. These controls
made zero model calls. Windows delivers job notifications on a
best-effort basis.
[Windows job notifications](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_associate_completion_port) ·
[Native control records](native-controls.json)

The fresh qualification passed 21 context checks and all 11 formal
Black controls. At the public entrypoint, the original grader passed
all 19 cases on the reference edit. The unchanged submission passed
zero and the altered boundary implementation passed 11.

## Matched development rerun

The official Codex CLI ran the same three Qwen3.5 9B conditions on
SWE-Skills-Bench's Black task through local Ollama. Task, grader,
instruction bytes, model settings and assignment order match the
earlier comparison. The Windows process monitor was active in all three
conditions.

| Guidance | Publisher cases passed | Outcome | Shell calls completed | Agent seconds |
| --- | ---: | --- | ---: | ---: |
| No added guidance | Unscored | Windows process limit | 0/15 | 211.6 |
| Maintained property-testing | Unscored | Time limit | 0/13 | 480.1 |
| Karpathy | Unscored | Windows process limit | 0/15 | 300.0 |

The retained observations cover one public development task. Infrastructure interruptions limit the comparison.
The study retained 2 native Windows process-limit observations
and 0 original publisher grades. The task requires all 19 cases
to pass. CLI usage is recorded when the turn completes. The shell column shows
completed calls out of recorded calls. All owned subjects
stopped, and the temporary Ollama alias was removed.
[Original comparison](../black-native-qwen35-comparison/REPRODUCE.md) ·
[Rerun observations](observations.json)

## Replay the evidence

From the repository root, replay the recorded process outcomes and any
native grader results.

```text
python artifacts/research/2026-12-14/windows-agent-process-limit/replay.py
```

On Windows, run the launcher, collection and grading contract tests
with the managed runtime. The tests include a real process-limit
notification and a nonzero child exit that leaves the job healthy.

```powershell
.\dev.ps1 python -m pytest -q -n 0 tests/test_windows_trial_process.py tests/test_native_trial_runner.py tests/test_trial_execution_evidence.py
```

[Native runner guide](../../../../docs/native-benchmark-controller.md) ·
[Evidence inventory](review.json)
