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

## Latest development comparison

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

## Next comparison

Compare self-review with one execution-informed revision of the same draft.
Match model, task, input and output limits, time and tool budgets. Preserve
each initial and revised file. Keep hidden grading material separate and
count missing attempts. Report intact execution, independent defect detection
and cost separately. [CoverUp](https://arxiv.org/abs/2403.16218) motivates the
experiment. Whether execution feedback helps on these tasks remains open.
