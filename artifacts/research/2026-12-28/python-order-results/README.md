# Does the installed Python guide help on repeat attempts?

**The only guided win did not repeat.** HumanEval+ tied in both orders.
On MBPP+ the guide passed nine tasks in both orders. Unguided Muse
passed eight when it went first and nine when it went second.
Keep this guide experimental.

The extended tests caught 16 failures that passed the base tests.
Raw and extracted answers had the same pass status in all 96 cases.
The next study should test whether the guide improves correctness on
new tasks beyond the supplied examples.

![Matched task outcomes by request order](comparison.svg)

## What changed

Muse answered each of 24 development tasks four times with the same
settings. Each period contains a pair of responses per task. The first
condition swaps in the second period. The two order rows and two period
rows describe the **same observations**. Each row has 12 distinct tasks.
A pass requires both base and additional EvalPlus tests after extraction.
Wins and losses refer to the guide. Changes are in percentage points.

| Dataset | View | Without guide | With guide | Change | Wins / ties / losses |
| --- | --- | ---: | ---: | ---: | ---: |
| HumanEval+ | Without guide first | 11/12 (91.7%) | 11/12 (91.7%) | 0.00 | 0 / 12 / 0 |
| HumanEval+ | With guide first | 11/12 (91.7%) | 11/12 (91.7%) | 0.00 | 0 / 12 / 0 |
| HumanEval+ | Period one | 11/12 (91.7%) | 11/12 (91.7%) | 0.00 | 0 / 12 / 0 |
| HumanEval+ | Period two | 11/12 (91.7%) | 11/12 (91.7%) | 0.00 | 0 / 12 / 0 |
| MBPP+ | Without guide first | 8/12 (66.7%) | 9/12 (75.0%) | +8.33 | 1 / 11 / 0 |
| MBPP+ | With guide first | 9/12 (75.0%) | 9/12 (75.0%) | 0.00 | 0 / 12 / 0 |
| MBPP+ | Period one | 8/12 (66.7%) | 9/12 (75.0%) | +8.33 | 1 / 11 / 0 |
| MBPP+ | Period two | 9/12 (75.0%) | 9/12 (75.0%) | 0.00 | 0 / 12 / 0 |

The mean gives each task equal weight across its two comparisons.
The order contrast subtracts the change when the unguided answer came
first from the change when the guided answer came first. A status change
means the same condition passed in just one period.

| Dataset | Mean change | Order contrast | Changed without guide | Changed with guide |
| --- | ---: | ---: | ---: | ---: |
| HumanEval+ | 0.00 | 0.00 | 0/12 | 0/12 |
| MBPP+ | +4.17 | -8.33 | 1/12 | 0/12 |

## Usage and interpretation

Each row sums 24 answers. Truncations stay in the comparison. Times are
observed request durations on a shared service. They exclude the six
readiness controls and time spent waiting between requests.

| Dataset | Guide | Prompt tokens | Generated tokens | Truncations | Seconds |
| --- | --- | ---: | ---: | ---: | ---: |
| HumanEval+ | Without | 7,124 | 31,939 | 0 | 634.7 |
| HumanEval+ | With | 18,260 | 34,723 | 0 | 744.0 |
| MBPP+ | Without | 5,344 | 20,158 | 0 | 463.4 |
| MBPP+ | With | 16,480 | 26,091 | 0 | 570.3 |

The [protocol](../../../../benchmarks/agent-effectiveness/development/muse-python-order/README.md)
and [six plans](../python-order-controller/review.json) preceded inference.
All 102 responses had distinct IDs, including the readiness controls.
The runner sent fresh single messages and no prior answers. Only the
guided requests contained the original installed guide. The service
did not attest to clearing internal state. Cache observations are in
the [review](review.json). Both conditions reported nonzero cached
tokens on 40 of 48 answers. The counters do not identify their content.
The fixed order cannot distinguish effects
of sequence, time and sampling. No causal or significance claim follows.

These repeats add **zero** independent tasks. They measure explicit use
of the [original guide](../../2026-12-27/muse-python-transfer/README.md).
They cannot establish automatic selection, the performance of a revised
guide or improvement on new tasks.

## Reproduce the comparison

Run from the repository root with the validation environment.

```console
python tools/report_muse_python_order.py --check --json
```

This replays the [anonymous measurements](measurements.csv), verifies
the chart and reports results before and after extraction on both the
base tests and the full test suite. Each row records a block, slot and
position in the original 48-request schedule. The four pass indicators
and truncation use 1 for yes. The final fields record prompt tokens,
generated tokens and elapsed milliseconds.

Public replay checks the arithmetic and assignment against the frozen
schedule. Independent regrading requires the private transcripts and
[publisher runtime](../../../../docs/muse-benchmarks.md#repeat-the-installed-python-comparison-in-both-orders).
