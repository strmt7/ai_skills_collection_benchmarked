# Do the generated tests run as delivered?

**None of the 32 submissions passed intact.** Across two comparisons the
publisher rebuilt 30 passing suites by keeping successful fragments.
Ten complete files failed during collection. The other 22 each contained
both passing and failing tests. The comparisons share four tasks and eight
identical submissions, leaving 24 distinct files.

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
python tools/validate_intact_test_runs.py --check --json
```

The first command verifies the original model and grader records. Its
`intact_file_execution` field stays null because the original studies did
not run whole files. The second verifies the follow-up. See `studies` for
totals and `attempts` for each file's phase counts and failure locations.
The [observer](../tools/_pytest_feedback.py) retains up to 12 failure examples
per run. A category such as `TypeError` alone cannot tell you whether the
test, its fixture or the implementation is wrong.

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

For the next comparison, test a focused edit against rewriting the entire
file. Keep the same starting file, failure information and resource limits.
Check whether the edit preserves existing behavior and detects independent
defects. [CoverUp](https://arxiv.org/abs/2403.16218) describes related work
on iterative test generation.
