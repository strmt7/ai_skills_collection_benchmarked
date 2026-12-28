# Which Python mistakes did the two answers share?

The [installed Python comparison](../../2026-12-27/muse-python-transfer/README.md)
had 24 pairs. Nineteen passed all tests in both conditions. This diagnostic
covers both answers on **all five remaining tasks**. The official scores
stay fixed. No new answers were requested.

| Task behavior | Original cases passed by both | Extended cases missed by both | Difference observed in both answers |
|---|---:|---:|---|
| Parsing text | 4/4 | 8/117 | Both assumed balanced delimiters. The reference also accepted malformed input. |
| Counting a prefix | 3/3 | 7/121 | When a stopping condition never occurred, both returned a count. The reference returned the final index. |
| Selecting words | 3/3 | 90/107 | Both searched across entries. The reference required a particular pattern within an entry. |
| Numeric filtering | 7/7 | 2/999 | Both excluded booleans. The reference counted a true value as a number. |

The two conditions failed the **same case indices** for each of these
four tasks. The descriptions and examples did not settle all of these
choices. Agreement alone cannot establish that either implementation
matches the user's intent. The 107 misses are clustered within four
tasks. Treating them as 107 independent trials would give one wording
decision on a single task disproportionate weight.

On the fifth task the unguided answer named a standard library import
that does not exist in the target interpreter. The evaluator returned
no individual case flags for that answer. The guided answer passed all
3 original and 109 extended cases. The task counts as one guided win.
There are no paired case comparisons for that task. The result cannot
tell us whether the guide caused the difference.

## What to change

For a task with project access, verify uncertain APIs in the target
environment before relying on them. If two interpretations produce
different results, look for a contract, a caller or an independent test
that distinguishes them. If the ambiguity matters and the interaction
permits it, ask for clarification. With a fixed response format, preserve
it and follow the strongest evidence available.

These findings do not justify adding rules for particular benchmark
inputs. Keep all development tasks excluded from confirmation. Compare
any new guidance on different tasks. Keep the same tools and verification
opportunities on both sides.

## How to verify

[EvalPlus](https://arxiv.org/abs/2305.01210) adds cases beyond the original
tests. [Richter and Papadakis](https://arxiv.org/abs/2607.01953) discuss why
consistent answers to an underspecified request can still be wrong.
This comparison has one answer per condition. It cannot measure the
distribution of answers to repeated prompts.

The [case report](cases.json) contains aggregate counts. The
[replay tool](../../../../tools/replay_muse_cases.py) binds the full study
to its original plan, audited replies, extracted modules, grade index and
summary. It uses the pinned EvalPlus evaluator with early stopping disabled.
It requires every replayed split to agree with the official verdict.
A failed split with no observations stays unobserved. Partial traces,
timeouts and mismatched verdicts stop the diagnostic.

For independent verification with the private study records, set
`$assets`, `$paired`, `$responses` and `$grades` to the original input,
plan, reply and grade directories. Set `$cases` to the separate case
capture directory. Verification reads the native records without
executing submissions.

```powershell
$replay = @("tools/replay_muse_cases.py", "--assets", $assets, "--directory", $paired,
    "--responses", $responses, "--results", $grades, "--cases", $cases)
python @replay --check
```

For a new isolated replay, use a fresh private destination under the
checkout's ignored `.venv` and replace `--check` with `--runtime $runtime`
for the approved container runtime. Confirm host capacity first. The
five references must pass and the five empty modules must fail before
the ten archived submissions run. Each run uses its own offline container.
Recheck the saved output and retain failures. Keep all case flags, private
paths and program text outside Git. The aggregate alone cannot reproduce
private execution.
