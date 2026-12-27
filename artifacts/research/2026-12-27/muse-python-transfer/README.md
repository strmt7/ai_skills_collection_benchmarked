# Did the installed Python guide help Muse?

**One more MBPP+ pass, a tie on HumanEval+.** On 24 new development
tasks, both conditions passed the same 19 and failed the same four.
Only guided Muse passed the remaining task. No task favored the
baseline. These results meet the [screening rule](../../../../benchmarks/agent-effectiveness/development/muse-python-transfer/README.md)
for a larger development study. A single changed verdict cannot
establish a reliable advantage.

![Muse pass rates without and with the installed Python guide and counts of paired outcomes](comparison.svg)

| Task set | Code graded | Without skills | With guide | Change (pp) | Wins / losses / ties | Base passes |
|---|---|---:|---:|---:|---:|---:|
| HumanEval+ | Publisher extraction | 11/12 (91.67%) | 11/12 (91.67%) | +0.00 | 0 / 0 / 12 | 12 / 12 |
| HumanEval+ | Original reply | 11/12 (91.67%) | 11/12 (91.67%) | +0.00 | 0 / 0 / 12 | 12 / 12 |
| MBPP+ | Publisher extraction | 8/12 (66.67%) | 9/12 (75.00%) | +8.33 | 1 / 0 / 11 | 11 / 12 |
| MBPP+ | Original reply | 8/12 (66.67%) | 9/12 (75.00%) | +8.33 | 1 / 0 / 11 | 11 / 12 |

The publisher extractor changed six submissions and **no verdicts**.
No answer hit the output limit. On the one task that improved, the
guided reply also passed the base tests that the baseline failed. On
all four shared failures, both replies passed the base tests and failed
additional tests. A base-only report would hide every shared failure.

Each pass above requires the original and additional tests. A win means
only the guided answer passed. The last column counts passes on the
original tests alone, without and then with the guide. One task changes
a rate by 8.33 percentage points. All 24 pairs have results.

[Anonymous measurements](measurements.csv) · [Paired totals](summary.json) · [Request checks](isolation.json)

### Could the baseline see the guide?

The controller sent one new user message per request. It reconstructed
each message from the task, common output instruction and assigned
condition. It found no guide in the baseline and no prior conversation
in either condition. All 48 replies arrived before grading. No answer
was retried. An unscored readiness check preceded the 48 task replies.

Adding the guide cost 464 input tokens on every task. After a switch
between conditions, the service reported 138 cached tokens on 30
requests and zero on five. These counters do not reveal the cached
content or prove a server reset. Keep the results exploratory.

To check the chart from the public rows without running a model, use
`python tools/muse_scorecard.py --python-transfer --check --json`.
This recomputes pass counts, token totals and the screening decision.
Regrading code requires the original private replies and evaluator.

## What this comparison measures

The [comparison plan](../../../../benchmarks/agent-effectiveness/development/muse-python-transfer/README.md)
was fixed locally before selecting the new assignments. The Python guide
comes from the published package. The first study used the body alone.
This study loads the installed entrypoint and the linked instructions.
The two samples differ in both task selection and delivery. A difference
between studies cannot isolate the effect of packaging.

The controller assigned the guide directly. Muse could neither choose
a different skill nor open the guide's reference files. No task counts
toward final confirmation. Keep this guide experimental. For the next
study, freeze the same package and test another publisher population.
Include all eligible assignments regardless of the baseline result.

## Grader qualification

An initial 2 GiB container limit stopped the publisher reference on the
twelfth assignment after eleven successful pairs of controls. Docker
reported an out-of-memory termination and exit 137. That attempt produced
no grade. The original study retains its 2 GiB limit.

The [publisher evaluator](https://github.com/evalplus/evalplus/blob/v0.3.1/evalplus/eval/__init__.py)
sets a separate memory limit on the candidate process. Before inference
we set one **6 GiB container limit** for the whole new sample, including
the reference computation and runtime. All assignments were rerun under
that limit. The publisher worker, test selection, grading timeouts and
all 48 user messages stayed unchanged.

| Dataset | Tasks | Base cases | Additional cases | References passing both | Invalid submissions failing both |
| --- | ---: | ---: | ---: | ---: | ---: |
| HumanEval+ | 12 | 82 | 7,836 | 12 | 12 |
| MBPP+ | 12 | 37 | 1,316 | 12 | 12 |

These are test inventory counts. The evaluator can stop on the first
failure. The negative control was an empty implementation consisting
of a single Python `pass` statement. It checks rejection of an absent
function. It cannot establish sensitivity to subtle errors.

[Control record](controls.json) · [Frozen request verifier](../../../../tools/verify_muse_inputs.py)

## Reproduce the inputs

Use the [two original archives and pinned grader wheels](../../../../tools/_evalplus_pilot.py),
the [parser wheels](../../../../tools/_evalplus_extraction.py) and a checkout
with the recorded revision in Git history. Set `$assets` to their folder.
The first command needs only the task archives. It rebuilds and extracts
the guide in a fresh temporary directory. The second writes the full
assignment to a new private directory. Use the approved private model
identifier file. Neither command starts a model.

```powershell
$source = '1a775a53cca98aad1520cf370e5a2e2a6c0d44fd'
$plan = '98791f56f429e8fdb9716487fdf7a9254cc9ebc975fa0ecec8bd1148e50947a4'
python tools/verify_muse_inputs.py --study python-transfer --assets $assets --json
python tools/muse_evalplus.py --assets $assets --directory $assigned freeze --installed-transfer --source $source --model-file $modelFile
```

Check the returned plan digest against `$plan` before collection. Follow
the [private collection rules](../../../../docs/muse-benchmarks.md#collect-and-score-privately).
Keep the unscored readiness control in position zero. For every position
retain the original request, response, attempt record and receipt. Preserve
the profile revision, run identity, timestamps and cache counts privately.
Separate request histories do not prove that the service erased cached state.

## Grade a completed run

Use the qualified offline runtime and a new private result directory
under `.venv`. Keep the original responses in `$responses`. The batch
checks every attempt before grading. It checks each response again at
use. An interruption leaves completed receipts intact and produces no
complete index. Preserve the interrupted run. Replaying a grader uses
the original responses in a new directory without requesting new answers.

```powershell
python tools/audit_muse_isolation.py --study python-transfer --assets $assets --directory $assigned --responses $responses --json
python tools/muse_evalplus.py --assets $assets --directory $assigned grade-transfer --plan-sha256 $plan --responses $responses --runtime $runtime --results $grades
python tools/muse_evalplus.py --assets $assets --directory $assigned summarize --plan-sha256 $plan --responses $responses --results $grades --receipts (Join-Path $grades receipts.json)
```

The summary checks the raw response, extracted module and native receipts
for each included grade. Review failed attempts and unresolved pairs before
interpreting the screening decision. Preserve negative results.
