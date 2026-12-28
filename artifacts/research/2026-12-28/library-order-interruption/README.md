# BigCodeBench order diagnostic stopped before grading

**No score.** The host reached the shared memory limit while the 36th
study request was outstanding. The client cancelled its request and
exited. The [frozen protocol](../../../../benchmarks/agent-effectiveness/development/muse-library-functions/order.md)
allows one attempt per assignment. Keep the entire run out of scoring.

| Evidence | Count |
|---|---:|
| Planned task requests | 64 |
| Completed task requests | 35 |
| Attempt with no captured reply | 1 |
| Never attempted | 28 |
| Complete pairs before the interruption | 17 |
| Graded submissions | 0 |

The separate readiness control succeeded. It is excluded from all six
rows. One additional pair had just one reply. The service may have
processed an unanswered request. No server reset was requested or
verified. The controller ended and the shared service remained available.

## What this establishes

The [original development result](../muse-library-results/README.md)
still has all six changed verdicts in the guided-first group. This
interruption leaves the order question open. No task from either run
can count as independent confirmation. Do not select the completed
pairs, retry the missing request or combine answers across runs.

## Verify the interruption

First confirm the collector has exited. An outstanding request in a live
run can have the same file layout. With the original assets, frozen
request folder and private reply folder, run from the checkout root

```powershell
python tools/audit_muse_isolation.py --study bigcodebench-order --assets $assets `
  --directory $paired --responses $responses --interrupted --json
```

Compare the output, excluding the command's `ok` field, with the
[interruption record](interruption.json). The check binds all scheduled
requests, the readiness control, every completed reply and the one
unanswered attempt. It rejects missing earlier records, retries and later
attempts. It cannot infer why the client stopped. The memory limit was
observed separately in the controller. The ordinary audit must fail.

Plan any future study before collection. Reserve a quiet period and
qualify available memory for concurrent workloads. If uninterrupted
sessions are impractical, define independent collection blocks up front,
retain every failed block and specify how missing observations affect
the decision. Do not change the rules of this attempt after the fact.
