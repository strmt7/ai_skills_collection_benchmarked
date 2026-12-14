# What the generated tests actually passed

**We do not know how many complete files passed.** In the latest study,
10 of 16 extracted Python files compiled. The publisher accepted zero
predictions under its unfiltered rule and 15 rebuilt suites passed.
Five of those passing suites came from files that failed compilation.

This corrects the compilation statement and the “Accepted as delivered”
column in the [archived study](../artifacts/research/2026-12-14/testgeneval-contract-guidance/REPRODUCE.md).
The original files, grades and decision to retain the maintained skill
remain unchanged.

## Three different checks

1. **File compilation** checks the entire Python block extracted from the model
   response. It can catch an unfinished expression. It cannot verify imports,
   discovery, assertions or runtime behavior.
2. **Publisher acceptance** checks whether every extracted test fragment
   succeeded in isolation and the rebuilt suite passed. The
   [full-generation evaluator](https://github.com/facebookresearch/testgeneval/blob/67ea3ff37643b3078413d6e4fadaae00ce8d9e5d/swebench_docker/evaluate_instance.py#L248-L303)
   writes new files before calling the runner. Its
   [report parser](https://github.com/facebookresearch/testgeneval/blob/67ea3ff37643b3078413d6e4fadaae00ce8d9e5d/swebench_docker/swebench_utils.py#L80-L88)
   sets `unfiltered_tests_compiled` when either unfiltered verdict appears.
   That flag does not test the original file's syntax.
3. **Intact execution** requires running the exact submitted file, including
   its setup and interactions between tests. Neither study measured this.
   The audit reports `null` for that result.

## Latest development comparison

Qwen3.5 9B generated one file per condition on each of four public
TestGenEval tasks. All conditions used the same tasks and output budget.
The experimental instructions saved 569 input tokens per request compared
with the maintained skill. They produced one compilable file in four attempts.

| Instructions | File compiles | Publisher unfiltered | Rebuilt suite passes | Output limit reached |
| --- | ---: | ---: | ---: | ---: |
| Unguided | 3/4 | 0/4 | 3/4 | 2/4 |
| Karpathy-derived | 3/4 | 0/4 | 4/4 | 3/4 |
| Maintained | 3/4 | 0/4 | 4/4 | 3/4 |
| Experimental | 1/4 | 0/4 | 4/4 | 3/4 |

Eleven responses reached the output limit. Six failed compilation. The
other five compiled, as did all five responses that ended normally.
Each file had at least one failing fragment. Extending the output limit
alone would leave other failure modes unresolved.

The [earlier study](../artifacts/research/2026-12-14/testgeneval-property-guidance-revision/REPRODUCE.md)
used the same four tasks. Twelve of 16 files compiled, none passed the
publisher's unfiltered rule and 15 rebuilt suites passed. Repeated tasks
and shared baseline predictions do not increase the independent sample size.
Neither study establishes an advantage over an unguided agent.

### What the logs show

| Study | Isolated passes | Isolated failures | Collection errors | Rebuilt suites run |
| --- | ---: | ---: | ---: | ---: |
| Earlier | 600 | 192 | 4 | 15 |
| Latest | 533 | 208 | 6 | 15 |

One prediction in each study had no surviving fragments. The publisher
recorded a failure without running a rebuilt suite. Each row describes
invocations, not unique tests. Longer files can contribute many more
invocations. The results cannot support a comparison of model accuracy
per fragment or a diagnosis of the cause of each failed assertion.

## Reproduce the audit

From a checkout, use the [development environment](development.md).

```powershell
.\dev.ps1 python tools/validate_testgeneval_guidance.py --check --json
```

On Linux, use `python3` in place of `.\dev.ps1 python`. The audit works
offline. It re-extracts each prediction, compares its digest with the archived
record and compiles it without executing it. It reconciles the recorded
pytest session summaries and exit codes with both publisher verdicts.
Look under `studies[].diagnostics` for each case and condition.
The [verification record](../artifacts/research/2026-12-15/testgeneval-file-integrity/review.json)
identifies the versions and evidence used.

## Using execution feedback in a future comparison

A useful next experiment is to test a small complete draft before expanding
it. [CoverUp](https://arxiv.org/abs/2403.16218) motivates evaluating feedback
alongside code context. Its coverage results do not establish that this
intervention helps on our tasks.

For each frozen draft, compare a self-review with a revision informed by one
execution. Match the task, model, input and output limits, time and tool
budget. Keep the public project separate from hidden tests and the grader.
Preserve the exact initial and revised bytes. Report compilation, collection,
intact execution, independent defect detection and cost separately. Keep every
scheduled attempt in the comparison, including missing and interrupted runs.

The [pytest feedback collector](../tools/_pytest_feedback.py) has passed
authored fixture checks only. It needs an independently qualified environment
before use with model-generated tests. Inside that environment, create one
`DraftFeedback` for the staged file, pass it to a fresh serial pytest process
as a plugin, then call `summary` with the actual exit code. Record the
runner's exit and file digest independently. Keep the grader isolated.
The collector reports phase counts, selected and deselected items, and up to
12 failure locations with coarse exception categories. Its output is for
drafting assistance only. It cannot certify a passing run.
