# Which Python comparison can run?

**Only the MBPP+ comparison qualified.** The planned two-suite study
stopped at control testing, before sending a task to Muse. Both datasets
remain in the [original allocation](../../../../benchmarks/agent-effectiveness/development/muse-python-procedure/allocation.json).
The [separate MBPP+ protocol](../../../../benchmarks/agent-effectiveness/development/muse-python-procedure/README.md)
keeps all 24 of its tasks and their assigned versions. No replacement,
post-selection by model performance or change to a publisher test occurred.

| EvalPlus controls | Reference passed both splits | Empty module failed both splits |
| --- | ---: | ---: |
| HumanEval+ | 23/24 | 24/24 |
| MBPP+ | 24/24 | 24/24 |

Each row in [controls.json](controls.json) records a separate isolated
worker. Positions 1–24 follow the HumanEval+ allocation, 25–48 the
MBPP+ allocation. Case counts describe available inputs. The evaluator
can stop on the first failure. All 96 leases closed. These controls
measure grader behavior only.

## Why the HumanEval+ comparison stopped

At position 19, **HumanEval/32**, the publisher reference failed
both the original and extended checks. There are two separate problems.

1. In the [0.3.1 release](https://github.com/evalplus/evalplus/blob/e5d0ed0bab96280b60b637ec7f15b5e4841b0cb2/evalplus/eval/__init__.py#L186-L216)
   a successful polynomial check skips the lines that record success
   and advance progress. The [final check](https://github.com/evalplus/evalplus/blob/e5d0ed0bab96280b60b637ec7f15b5e4841b0cb2/evalplus/eval/__init__.py#L271-L282)
   rejects the incomplete record. The evaluator module in the installed
   wheel matched the release source. [Upstream](https://github.com/evalplus/evalplus/blob/26d6d00bb1fd0fa37f39c99d5290da67891d1c5e/evalplus/eval/__init__.py#L186-L192)
   corrected the bookkeeping after the release.
2. In a separate [diagnostic worker](oracle.py), the same publisher
   reference satisfied the [residual check](https://github.com/evalplus/evalplus/blob/e5d0ed0bab96280b60b637ec7f15b5e4841b0cb2/evalplus/eval/_special_oracle.py#L49-L56)
   on all 100 base inputs. Seven of the 788 extra inputs exceeded
   the publisher tolerance. The [observations](observed.json) include
   the six zero-based positions in [issue 334](https://github.com/evalplus/evalplus/issues/334)
   and position 185. The reason for the extra difference is unknown.
   This worker checks residuals only. It never scores submissions.

Keep the failure and the original tolerance. Requalify all controls
with a separately reviewed publisher revision before another comparison
on these tasks. No inference on the original design is authorized by
the diagnostic.

## Reproduce the checks

1. Keep this directory in its repository tree. From a clean copy of
   [the pre-allocation revision](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/2b627e8c5dd5bf5fdfe7f7fdffc59c424e45d829),
   point `$verify` to [verify.py](verify.py) in the newer tree. Use
   Unicode 16.0.0, PyArrow and the [pinned publisher inputs](../../2026-12-28/publisher-population/README.md#repeat-the-count).
   Later revisions exclude the 48 tasks.

   ```powershell
   python -I -B $verify --evalplus $evalplus --reasoning $reasoning --ifeval $ifeval --bigcodebench $bigcodebench
   ```

2. For the controls, use the [isolated evaluator](../../../../tools/_evalplus_pilot.py)
   with the transfer resource limits and pinned wheels. For each task
   call `grade_task` with the publisher reference (`None`) and an empty
   module (`b""`) in different fresh directories. Reconstruct the staged
   files, check the native grades and require closed leases before comparing
   results. Receipt hashes bind individual runs. To check the residuals
   separately, stage the reference packet for HumanEval/32 with
   [oracle.py](oracle.py) as `worker.py` via `run_worker` under the same
   limits. Never execute publisher or model code on the host.

3. From the newer checkout with the private deployment identifier, verify
   the archive, both reviewed texts, all MBPP+ controls and the 96 planned
   requests. No model or network call is involved.

   ```powershell
   python tools/muse_procedure.py --evalplus $evalplus --model-file $modelFile --json
   ```

   The plan digest is `1aac27f1a456481a6de306182d59d4d501f0acce707159ae9a380a085a46da64`.
   To retain the plan, add `--output` with a fresh private directory
   outside the checkout. Use `--check` with that directory to revalidate it.
   Never commit request bodies, raw answers, model identifiers or host paths.
