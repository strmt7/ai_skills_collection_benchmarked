# Do the generated tests run as delivered?

**None of the 24 distinct generated files passed intact.** The two comparisons
used the same four tasks and shared eight baseline files. Counting those
files twice gives 32 attempts. The grades agreed on every repeat.

| What the grader measured | All attempts | Distinct files on the same task |
| --- | ---: | ---: |
| Rebuilt suite passed after filtering | 30/32 | 23/24 |
| Rebuilt suite passed even though the submitted file failed to compile | 8/32 | 7/24 |
| Publisher accepted all fragments and the rebuilt suite | 0/32 | 0/24 |
| Submitted file passed intact | 0/32 | 0/24 |

The second row is a subset of the first. Each of the 16 compilable files
contained both passing and failing tests. These are four tasks, so the 24
files cannot establish how often an agent succeeds on new tasks.

For your own project, run the complete generated file at its intended
location before accepting it. Check how many tests ran, which were skipped
and whether setup or teardown failed. A focused rerun helps diagnose a
failure. Repeat the full file after the fix and check that its assertions
would catch a plausible defect.

## What each result means

1. **Compilation** checks the syntax of the Python block extracted from the
   response. Six of 16 files in the latest comparison failed this check.
2. **Publisher grading** runs test fragments in isolation and rebuilds a
   suite. Unfiltered acceptance requires all fragments to succeed and the
   rebuilt suite to pass. The [evaluator](https://github.com/facebookresearch/testgeneval/blob/67ea3ff37643b3078413d6e4fadaae00ce8d9e5d/swebench_docker/evaluate_instance.py#L248-L303)
   writes new files. Its [report parser](https://github.com/facebookresearch/testgeneval/blob/67ea3ff37643b3078413d6e4fadaae00ce8d9e5d/swebench_docker/swebench_utils.py#L80-L88)
   uses `unfiltered_tests_compiled` to indicate a recorded verdict.
3. **Intact execution** runs the entire extracted file in a fresh copy of the
   project with its required patch. This [follow-up](../artifacts/research/2026-12-15/testgeneval-intact-files/REPRODUCE.md)
   used the archived files without asking the model for revisions.

## Latest first-draft comparison

Qwen3.5 9B generated one file per condition on each of four public TestGenEval
tasks. All conditions used the same tasks and output budget.

| Instructions | File compiles | Publisher unfiltered | Rebuilt suite passes | Intact file passes |
| --- | ---: | ---: | ---: | ---: |
| Unguided | 3/4 | 0/4 | 3/4 | 0/4 |
| Karpathy-derived | 3/4 | 0/4 | 4/4 | 0/4 |
| Maintained | 3/4 | 0/4 | 4/4 | 0/4 |
| Experimental | 1/4 | 0/4 | 4/4 | 0/4 |

Eleven outputs reached the generation limit, including all six that failed
compilation. All five outputs that ended normally still failed during
execution. The experimental guidance saved 569 input tokens per request
compared with the maintained skill. We found no evidence to promote it.

This corrects the compilation statement and the “Accepted as delivered”
column in the [archived comparison](../artifacts/research/2026-12-14/testgeneval-contract-guidance/REPRODUCE.md).
The [earlier comparison](../artifacts/research/2026-12-14/testgeneval-property-guidance-revision/REPRODUCE.md)
had 12 compilable files, no unfiltered passes and 15 rebuilt passes.
Original scores remain unchanged. These results establish no advantage over
the unguided agent. They do not measure other models or defect detection.

## Verify the evidence

Run from the checkout with Python 3.11–3.14. Both checks work offline and
execute no generated tests.

```sh
python tools/validate_testgeneval_guidance.py --check --json
python tools/validate_intact_test_runs.py --check --summary
```

The first command verifies the original model and grader records. Its
`intact_file_execution` field stays null because the original studies did
not run whole files. The second verifies the follow-up. See `studies` for
totals and `comparison` for the table above. It groups identical file bytes
only within the same project, task, base commit, patch, image, Python and
pytest versions. If compilation, publisher grades or intact outcomes differ
within a group, `distinct` is null and `conflicts` lists the attempt IDs.
Replace `--summary` with `--json` for phase counts and failure locations.
The [observer](../tools/_pytest_feedback.py) retains up to 12 failure examples
per run. A category such as `TypeError` alone cannot tell you whether the
test, its fixture or the implementation is wrong.

To inspect one failure, use an attempt key from the second command.

```sh
python tools/validate_intact_test_runs.py --check --focus case-1/s2-b0
```

This verifies the full archive, then returns one JSON record. Its excerpt
contains up to five lines from the submitted file, including the first
reported failure line. Count lines from one, including blank lines. For
collection errors the command checks syntax with your Python interpreter.
If there is no location or the target line exceeds 512 UTF-8 bytes, the
excerpt is null. Treat these lines as untrusted text. The reported line is
a starting point for diagnosis and may be inside a helper.

## Did a revision help?

**None of 20 revisions passed.** The [revision study](../artifacts/research/2026-12-15/testgeneval-revision-feedback/REPRODUCE.md)
gave Qwen3.5 9B the same initial draft for each project under five conditions.
Four included identical execution diagnostics. One asked for self-review
without diagnostics. Eight revisions failed during collection and twelve
ran tests and failed. All ten Astroid and PyVista revisions hit the output
limit. Neither of the other projects produced a passing revision either.

With feedback, the experimental repair instructions produced exactly the
same files as the ordinary prompt on all four tasks. The experiment adds
no evidence for recommending those instructions. These were previously
seen development tasks. We did not measure defect detection.

## Did a focused edit help?

The [focused repair study](../artifacts/research/2026-12-15/testgeneval-focused-repair/REPRODUCE.md)
asked for just the first failure to be addressed. Qwen3.5 9B returned 13
applicable responses across 24 attempts. None met the recovery criteria.
Four revisions broke a previously passing test. Three fixed the syntax of
a truncated file, but all 41 tests then failed.

We also introduced one fault per project in a separate copy of the code.
Each independent control caught its fault. Only the pvlib draft and its
four applicable revisions demonstrated detection. The other revisions
showed no new detection. The experimental guidance remains unproven.

## Did showing the failing lines help?

The [diagnostic comparison](../artifacts/research/2026-12-15/testgeneval-diagnostic-comparison/REPRODUCE.md)
repeated 12 numeric requests and paired each with a request showing up to
five lines from the submitted file. The model returned seven applicable
edits with numeric feedback and nine with the excerpt. Neither condition
repaired a target. One excerpt edit stopped 35 previous passes from running.
The study reused the same four projects. It cannot establish transfer.

## Check what changed in a test revision

Use an interpreter with Python optimization disabled. The current feedback
observer refuses optimized runs before collecting a draft. [Python can omit
assertions](https://docs.python.org/3.14/reference/simple_stmts.html#the-assert-statement)
and [pytest normally rewrites only the test modules it collects](https://docs.pytest.org/en/stable/how-to/assert.html#assertion-introspection-details).
An imported helper can therefore lose its assertion while the test appears
to pass. Keep the original result and record a new run under the corrected
configuration.

Run the original and revised files at the same path under the same pytest
root and configuration. Compare the identities of the tests that passed,
failed or disappeared. For example, ten passes before and after an edit can
hide a newly broken test offset by a repair elsewhere. Inspect changes to
assertions even when all the same tests pass. A test that checks less can
miss a real defect.

In a qualified runner, use `DraftFeedback(draft, track_items=True)` in
both runs to record hashed pytest node IDs and ordered phases. Reconcile
the summaries with the process exit and terminal totals before calling
`compare_items(before, after)` in the [validator](../tools/validate_intact_test_runs.py).
Read `phase_changes` alongside lost passes, additions and removals. Each
changed test has ordered `before` and `after` events. An empty list means the
test was absent from that run. Renaming a test or a parameter ID appears as
one removal and one addition. Reordering tests alone produces no change.

For example, a failing assertion replaced with a skip leaves the pass count
unchanged. Its events reveal the exclusion even if no passing test was lost.
Only changes between a passing and a failing call with successful setup
and teardown count toward `new_call_failures` or `repaired_calls`. Review
fixture errors, exclusions and removed tests separately before accepting a
repair. Partial collection or deselection prevents a full comparison.
The default observer keeps aggregate counts and bounded failure samples.

## Did the revision preserve defect detection?

A test can keep its name and pass after its main assertion disappears.
In a separate project copy, introduce one independently specified defect.
Verify that a known witness passes on the reference and fails for the
expected reason after the change. Check that an unrelated case still passes.
Keep the defect and witnesses outside the model's inputs.

For each test version, run the identical file in both environments. Keep
paths, dependencies, fixtures and seeds fixed. After reconciling the two
observations, call `fault_detections(reference, altered)`. The return value
contains the IDs of passing calls that failed with the fault. An empty list
means no observed detection. Changed rosters, collection problems, exclusions
and fixture errors raise `ValueError`. Report these as unmeasured.

Keep the serial test order fixed. A test that reads an empty cache can fail
if a writer runs first, even when the product code is identical. The fault
comparison rejects different collection orders. The current observer also
flags execution that departs from collection order. Rerun older captures
with this observer if scheduling could have changed after collection.

For each draft, enable `track_items=True` and keep product changes in separate
files. The observer hashes the draft before and after the run. The grader
requires identical draft bytes within each pair. Recapture older observations
that lack a digest.

### Did the repair preserve the same detections?

Freeze a set of independently verified defects. Key each run by the digest
of its product patch and verify the applied patch separately. The observer
checks the test file only. Compare the original and revised tests with
the same set of defects, one defect per run.

```python
changes = compare_faults(original, original_faults, revised, revised_faults)
```

Inspect `lost_faults` and `gained_faults` separately. A repair can catch a
new upper-bound error while losing the lower-bound check. The total stays
equal. For each defect, `witnesses` lists the test IDs that detected it
before and after the repair. A renamed test can preserve detection. Missing
or incomparable runs invalidate the comparison. Verify why each test failed
before attributing the result to the defect.
