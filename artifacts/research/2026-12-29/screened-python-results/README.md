# Does the revised guide help on different Python tasks?

**The earlier improvement did not hold across both datasets.** Giving
Muse the same installed guide explicitly changed one HumanEval+ answer
from fail to pass. On MBPP+ a repeated win and a repeated loss cancelled
out. Keep the guide experimental. Do not expand automatic delivery.

![Two request orders for each task](comparison.svg)

## What passed?

The [screened study](../screened-python/README.md) used 12 previously
unassigned tasks per dataset. Each task ran twice per condition, once
in each order. The primary metric requires both original and extra
tests after publisher extraction. Each rate covers 24 answers from 12
tasks. The final column omits each task in turn, including both orders.

| Tests | Without guide | Explicit guide | Change in points | Range after one omission |
| --- | ---: | ---: | ---: | ---: |
| HumanEval+ | 23/24 (95.83%) | 24/24 (100%) | +4.17 | 0.00 to +4.55 |
| MBPP+ | 20/24 (83.33%) | 20/24 (83.33%) | 0.00 | −9.09 to +9.09 |
| HumanEval base | 24/24 (100%) | 24/24 (100%) | 0.00 | 0.00 to 0.00 |
| MBPP base | 24/24 (100%) | 22/24 (91.67%) | −8.33 | −9.09 to 0.00 |

HumanEval+ tied when the baseline went first. The win came when the
guide went first. All four MBPP+ changes were on two tasks. Both
conditions returned byte-identical copies of their own earlier module
on the repeated loss. The two guided failures had a valid Python parse,
the expected function name and matching positional arity. Neither
extraction nor changing the order recovered a pass. These observations
do not identify the cause. The [earlier sample](../../2026-12-28/revised-python-results/README.md)
also lost 8.33 points on MBPP base tests, on different tasks.

## Would the installed library have offered this guide?

**The library offered no guide on any of the 24 requests.** We replayed the [installed search procedure](../../2026-12-28/prompt-procedure/README.md)
on every complete unguided request at the study revision, with only
`read-prompt` available. The [allocation](../../../../benchmarks/agent-effectiveness/development/muse-python-screened/allocation.json)
gives the task IDs. In each pinned publisher archive select these IDs
in their recorded order. Include the normal function-writing prefix.
The installed CLI and direct search agreed.

Of 130 installed guides, nine were eligible. The first unfiltered match
lacked a procedure declaration 13 times and needed unavailable actions
11 times. The study guide appeared in the unfiltered top five on five
requests. Browsing eligible guides separately put it first on 22. This
does not establish that the agent should choose it. Muse never received these
search results. Selection and delivery are separate experiments.

## Verify the evidence

```sh
python tools/report_muse_python_order.py --screened --check --json
```

The report reconstructs both orders and periods, all four metrics,
truncation, token counts, elapsed time and task sensitivity from
[measurements](measurements.csv). The [evidence](evidence.json)
binds the controller, block plans, isolation summary and receipt hashes.
Public replay cannot independently inspect private transcripts.

All 102 completions had distinct identities across this study and the
253 earlier records checked. Each request contained a single user message
and no tools. The guided message added the installed wrapper and linked
instructions. During this run every submission observed an idle queue.
A nonzero cache count appeared on 70 of 96 task responses. None reported
a fully cached prompt. A fresh request cannot establish a server reset
or rule out training exposure. Twenty-five of the 48 within-condition
repeats returned the same answer bytes.

The isolated evaluator closed all 124 workers. No answer was truncated
and no grade timed out. Extraction changed no pass decision. Both
conditions used the same output budget. The guide added 932 input tokens
per request. The study is descriptive. It contributes zero confirmation
tasks. Do not tune against these prompts, programs or grader cases.
