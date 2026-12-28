# Muse with the revised Python guide

![Outcomes by task and request order](comparison.svg)

The guided condition solved **one more HumanEval+ task and two more
MBPP+ tasks in both request orders**. One MBPP+ answer regressed when
the guide came first. The ordinary MBPP tests alone favored the
unguided condition. Keep this guide experimental.

These are results for 12 new development tasks per dataset. Each task ran
twice per condition. A repeated success gives information about the same
task. It does not increase the number of independent tasks.

## What passed?

Success required passing the base and additional publisher tests after
[EvalPlus](https://arxiv.org/abs/2305.01210) extraction. Wins favor the
guide. The order and period views describe the same 96 answers.

| Dataset | View | Without guide | With guide | Change in points | Wins / ties / losses |
| --- | --- | ---: | ---: | ---: | ---: |
| HumanEval+ | Without first | 11/12 (91.7%) | 12/12 (100%) | +8.33 | 1 / 11 / 0 |
| HumanEval+ | With first | 11/12 (91.7%) | 12/12 (100%) | +8.33 | 1 / 11 / 0 |
| HumanEval+ | First period | 11/12 (91.7%) | 12/12 (100%) | +8.33 | 1 / 11 / 0 |
| HumanEval+ | Second period | 11/12 (91.7%) | 12/12 (100%) | +8.33 | 1 / 11 / 0 |
| MBPP+ | Without first | 6/12 (50.0%) | 8/12 (66.7%) | +16.67 | 2 / 10 / 0 |
| MBPP+ | With first | 6/12 (50.0%) | 7/12 (58.3%) | +8.33 | 2 / 9 / 1 |
| MBPP+ | First period | 6/12 (50.0%) | 8/12 (66.7%) | +16.67 | 2 / 10 / 0 |
| MBPP+ | Second period | 6/12 (50.0%) | 7/12 (58.3%) | +8.33 | 2 / 9 / 1 |

Averaging both comparisons within each task gave **+8.33 percentage
points on HumanEval+** and **+12.50 on MBPP+**. The guided-first minus
unguided-first difference in gains was zero and −8.33 points respectively.
Only one full-suite outcome changed between periods for the same condition,
a guided MBPP+ pass that became a failure. The fixed schedule cannot isolate
a causal effect of request order.

Extraction changed no pass decisions. Base tests gave the same HumanEval
results. On MBPP the baseline passed 12/12 in both periods. Guided answers
passed 12/12 in the first period and 10/12 in the second, averaging
**−8.33 points**. The additional tests rejected 19 MBPP answers that
passed the base tests. Both views matter when deciding whether to adopt a guide.

## What was measured?

The [frozen protocol](../../../../benchmarks/agent-effectiveness/development/muse-python-revised/README.md)
and [study record](../revised-python-controller/review.json) preceded inference.
Each pair used the same Muse deployment, settings, complete programming
request and output budget. Only the guided condition received the linked,
[installed instructions](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/c7c9085720717f29214dfbb47d21c15985a1d6b0/included/improved/skills/python-ordered-work/SKILL.md).
No tools or earlier answers were supplied. Discovery was tested separately.
The full library recommended nothing on all 24 requests. These gains
therefore apply to **explicit delivery**.

Every response had a unique ID, including six readiness controls. The
audit checked against 151 earlier records. Cached tokens were nonzero for
25 of 48 unguided answers and 35 of 48 guided answers. The counters do
not reveal cached content. No server reset was verified. Timing, sampling
and shared service state may have influenced the observations.

Each row below covers 24 answers and excludes readiness and queue waits
between requests. Seconds are observed request durations.

| Dataset | Guide | Prompt tokens | Generated tokens | Truncations | Seconds |
| --- | --- | ---: | ---: | ---: | ---: |
| HumanEval+ | Without | 7,040 | 28,535 | 0 | 635.0 |
| HumanEval+ | With | 29,408 | 26,529 | 0 | 663.2 |
| MBPP+ | Without | 5,904 | 38,954 | 0 | 1,197.1 |
| MBPP+ | With | 28,272 | 38,737 | 0 | 1,224.6 |

The [earlier guide](../python-order-results/README.md) used different
tasks. Comparing the two studies cannot determine which guide is better.
The small samples support further independent testing. They establish
neither statistical significance nor a general capability gain.
All 24 tasks are excluded from confirmation.

## Reproduce the report

```console
python tools/report_muse_python_order.py --revised --check --json
```

The [anonymous measurements](measurements.csv) record each block, slot
and source position. The next four binary fields indicate full and base
passes after extraction, then full and base passes on the original output.
The remaining fields give truncation, prompt tokens, generated tokens and
elapsed milliseconds. The command reconstructs all four comparisons and
checks the chart and [review digests](review.json). Original replies,
execution records and model configuration remain private. Public replay
checks the arithmetic and record consistency. It cannot authenticate the
underlying model responses.
