# Does a generated test exercise the supplied implementation?

A test can pass against its own replacement implementation. To check for this,
the TestEval controller can observe calls to the supplied method while running
the test against the public reference. This diagnostic is separate from the
publisher metrics and the checks against deliberately altered programs.

## What happened after feedback

The revised TDD guide showed no fault-detection advantage. Against each
control it recorded nine ties, three unresolved comparisons and no wins
or losses. It used 57% more tokens than default and 15% more than Karpathy.

All six passing replies also passed against both changed programs. None
had an observed call to the supplied method in the test body. A separate
Python syntax tree check found a class named `Solution` in five of these
six replies. That check identifies a possible substitute but cannot tell
which implementation ran.

| Guidance | Initial passes | Final passes | Call observed | Call unknown | Both changes caught | Unresolved | Total tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Default | 3 | 2 | 0 | 1 | 0 | 1 | 39,445 |
| Karpathy | 2 | 2 | 0 | 1 | 0 | 1 | 53,934 |
| Revised TDD | 3 | 2 | 0 | 3 | 0 | 3 | 61,928 |

Each row covers the same 12 public development tasks. Passes refer to the
unchanged reference. The call columns describe all final replies. A reply
counts as observed if the runner saw a call in any case. Otherwise it counts
as unknown if any case lacks evidence or the report is unavailable. A call
does not prove that the test used the result. Catching both changes
requires passing the reference and failing on both altered programs.
The unresolved column counts replies without a conclusive fault score.
Tokens include prompts and generated text on both turns, including repeated context.

## TestEval publisher results

The publisher measures the final replies separately. Each percentage is
the mean over measured replies. The output limit column counts replies
that exhausted the generation budget.

| Guidance | Measured | Syntax | Executable | Lines | Branches | Output limit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Default | 12 | 100.0% | 8.3% | 0.8% | 0.0% | 1 |
| Karpathy | 12 | 100.0% | 8.3% | 2.0% | 0.0% | 1 |
| Revised TDD | 12 | 75.0% | 8.3% | 1.3% | 0.0% | 3 |

The [first-turn results](recognized-skill-benchmarks.md#how-did-the-revised-guide-perform-on-fresh-tasks)
use the same grader. Publisher execution alone does not establish that
an assertion would catch a changed result.

## Study design

We first replayed all 72 saved replies from the [two public pilots](recognized-skill-benchmarks.md#did-the-tdd-guide-improve-generated-tests).
All reference statuses matched the original results. No test-body call was
observed for 59 replies. Call evidence was inconclusive for 13. Among the
11 reference passes, ten had no observed call and one had inconclusive evidence.

In the second pilot alone, the first turn had nine replies with no observed
call under default guidance and ten each under Karpathy and revised TDD.
The other seven were inconclusive. The two turns together cost 18,563 input
and 20,882 output tokens for default, 33,077 and 20,857 for Karpathy, and
39,200 and 22,728 for revised TDD.

For each of the 36 replies in the second pilot, the controller reconstructed
the original exchange, including the exact assistant text. It appended one
user message with reference feedback and requested a complete final test.
The local Qwen3.5:9b model had the same settings, 1,536-token output limit
and no tools. The controller delivered each new reply unchanged and graded
it without selecting the better turn. It withheld the altered programs
and all grader results other than the public reference feedback.

The first requests specified a single response. This separate continuation
measures a second opportunity on exposed tasks. It cannot isolate the effect
of feedback from the effect of another attempt or predict gains for an
interactive coding agent.

## Reproduce the comparison

From the repository root, recompute both turn summaries, paired outcomes
and total costs using the published observations.

```text
python tools/summarize_testeval_pilot.py artifacts/research/2026-12-26/testeval-feedback/observations.json --first-turn artifacts/research/2026-12-26/testeval-followup/observations.json
```

The command verifies schedule, task plan identities and distinct request
digests. The [study settings](../artifacts/research/2026-12-26/testeval-feedback/plan.json),
[call records](../artifacts/research/2026-12-26/testeval-feedback/calls.json)
and [verification scope](../artifacts/research/2026-12-26/testeval-feedback/review.json)
describe what was measured. Checking the actual message sequence requires
the retained private transcripts.

## Observe a new reference run

Use the [verified TestEval cache and runtime](benchmark-execution-plan.md#capture-and-grade-public-testeval-submissions).
The controller accepts a `tests.json` array containing exactly one original
Python reply. Supply its independently recorded SHA-256 and a new output
directory under `.venv`. Use `--followup` only for the second pilot.

```powershell
python tools/observe_testeval_reference.py --task-id 1582 --followup --tests $tests --tests-sha256 $testsDigest --assets $assets --runtime $runtime --output $output --prompt
```

Only `prompt` is intended for the next turn. Keep the receipt and native
files with the controller. To reconstruct the feedback without Docker or
model access, supply the recorded capture digest and the same public assets.

```powershell
python tools/observe_testeval_reference.py --task-id 1582 --followup --tests-sha256 $testsDigest --assets $assets --output $output --check $captureDigest --prompt
```

The observer records entry into the original Python code object during
each pytest call on the test thread. Multiple entries count once per case.
Imports, fixture setup, teardown and other threads or processes are outside
its scope. The diagnostic runs in the test process and is not tamper-proof.
Unknown and incomplete observations stay distinct from zero observed calls.
A successful command means observation or replay completed, even when the
test failed. No command on this page launches a model.

## Rehearse a file-based test session

Use the 12 exposed follow-up tasks for practice. The controller gives the
worker one component, a task description and an editable pytest file. The
controller keeps the dataset, runtime, grader and evidence private. A folder
alone does not isolate a worker.

Prepare the [verified assets and runtime](benchmark-execution-plan.md#capture-and-grade-public-testeval-submissions)
with the follow-up selection. Set `$worker` to an unused directory outside the
checkout and asset cache, with an existing parent. Run these commands on the
controller.

```powershell
python tools/testeval_workspace.py prepare --task-id 1582 --assets $assets --workspace $worker
```

Give the isolated worker only those three files. It can read `under_test.py`,
edit `test_subject_01.py` below the supplied import and run the test command
in `task.txt`. Stop the worker and all writers before the controller reads
the files. Never execute submitted code on the controller.

```powershell
$attempt = ".venv/testeval/attempt-01"
python tools/testeval_workspace.py run --task-id 1582 --assets $assets --workspace $worker --runtime $runtime --output $attempt
```

The controller rejects changes to either fixed file, extra entries and
edits to the supplied import. It saves the exact test body in `tests.json`
and runs the reconstructed module against the public reference in isolation.
Keep `capture_sha256` independently. Only the bounded `feedback` object may
go back to the worker. Use a new output directory for each revision.
To check a previous attempt after an edit, use the saved digest. Replay
needs neither the worker nor Docker.

```powershell
python tools/testeval_workspace.py replay --task-id 1582 --assets $assets --output $attempt --check $captureDigest
```

This rehearsal checks file transfer and public test execution. It does
not attest to what an agent saw, seal a submission or score fault detection.
Keep all revisions in order. Never select the best revision after grading.

### Compare two public attempts

On the controller, check each consecutive pair against the capture digests
you saved at execution time. This comparison works offline.

```powershell
python tools/testeval_workspace.py compare --task-id 1582 --assets $assets `
    --before $firstAttempt $firstDigest --after $nextAttempt $nextDigest
```

Read `added`, `removed` and `reordered` together. The order check considers
only cases present in both attempts. A rename counts as a removal and an
addition. `lost_passes` includes removed passing cases. A lost observation
means the earlier case called the target and that call was no longer
confirmed for the same case. A removed test or interrupted observation
can also cause this.

Each entry in `changes` counts a transition in the JUnit outcome, pytest
call phase and target observation, in that order. For example,
`failure/failed/observed -> skipped/no_call/unknown` means the failing
test now skips before its body runs. The command returns zero when both
inventories were verified, even if the comparison reveals a regression.
It omits case names and logs. Keep these diagnostics on the controller.

## Seal and grade the final tested file

This controller procedure is for custodians of the original 12 follow-up
assignments. It requires the archived task plan, private altered programs,
verified assets, Windows native collector and isolated grading runtime.
Use the public rehearsal above when you have only the public assets.

**Before editing**, run `start` instead of `prepare`. Use a new external
worker folder and a new private packet directory under `.venv`. The example
uses the original plan for task 1582. The controller checks the plan against
all three published observations for that task. It keeps the original
assignment and records a separate plan for the new three-file workspace.

```powershell
python tools/grade_testeval_workspace.py start --plan $originalPlan --assets $assets --workspace $worker --packet $packet
```

Save the returned `plan_sha256` independently. Give the worker access only
to its workspace. Use the public `run` command above for each attempt, keeping
each capture separate. After the last edit, stop the worker and its children,
run the final public check and retain that attempt's `capture_sha256`. Keep
failed attempts and follow the attempt limit fixed before the study.

**After the session**, use the matching plan and final capture digests. Give
`--output` a new private directory under `.venv`. Never send the grade, altered
programs or receipt to the worker.

```powershell
python tools/grade_testeval_workspace.py finish --packet $packet --plan-sha256 $planDigest `
    --assets $assets --workspace $worker --attempt $attempt --capture-sha256 $captureDigest `
    --defects $defects --runtime $runtime --output $output
```

The controller checks that the only edit was to the test module, transfers
the exact tested body in `tests.json` and runs the publisher and independent
grader. Save `receipt_sha256` outside the evidence directory. To restore the
archive and recompute the result offline, run

```powershell
python tools/grade_testeval_workspace.py verify --packet $packet --assets $assets --attempt $attempt `
    --output $output --check $receiptDigest
```

An exit code of zero means all measurements completed and both reference
runs agreed on status, ordered case identities, outcomes and pytest call
phases. A failed test can meet those conditions. Timings and diagnostic
text can differ. The private grader lacks the public target-call observer,
so agreement cannot establish that the test exercised the method.
A missing stage or disagreement returns `complete: false` and a nonzero exit
code. Invalid evidence returns `ok: false`. These checks cannot prove a worker
stopped, followed the intended interaction sequence or improved because of a skill.
