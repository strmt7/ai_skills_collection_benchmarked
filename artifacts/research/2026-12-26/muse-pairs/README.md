# Muse with and without guidance

**Public development samples · 26 December 2026**

**No measured gain.** All 40 task outcomes tied. Across the 80 scored
requests, total input and generated tokens rose from 47,660 without
guidance to 69,608 with guidance (+46.1%). The coding guide added 49.5%
on the Python sample. The experimental guide added 37.4% on the other
tasks. Input increased by 11,056 tokens and generation by 10,892 tokens.
Generation length can vary across runs.

Each row compares the same tasks on one local Muse deployment. A win is a
new success with the guide, a loss is a new failure, and a tie is the same
outcome. The two conditions differ only by a directly supplied skill.

![Success rates for the same Muse deployment by task and condition](comparison.svg)

| Task | Without skills | With a skill | Change (pp) | Wins / losses / ties |
|---|---:|---:|---:|---:|
| HumanEval+ | 12/12 (100.00%) | 12/12 (100.00%) | +0.00 | 0 / 0 / 12 |
| MBPP+ | 11/12 (91.67%) | 11/12 (91.67%) | +0.00 | 0 / 0 / 12 |
| GSM8K | 4/4 (100.00%) | 4/4 (100.00%) | +0.00 | 0 / 0 / 4 |
| BBH deduction | 4/4 (100.00%) | 4/4 (100.00%) | +0.00 | 0 / 0 / 4 |
| BBH arithmetic | 4/4 (100.00%) | 4/4 (100.00%) | +0.00 | 0 / 0 / 4 |
| BBH object tracking | 4/4 (100.00%) | 4/4 (100.00%) | +0.00 | 0 / 0 / 4 |

## Delivery check

The first two rows above use the publisher extractor. Here are the other
prespecified views of those same Python submissions. The extended score
requires both base and additional tests to pass.

| Task | Without skills | With a skill | Change (pp) | Wins / losses / ties |
|---|---:|---:|---:|---:|
| HumanEval · extracted base | 12/12 (100.00%) | 12/12 (100.00%) | +0.00 | 0 / 0 / 12 |
| HumanEval · raw base | 12/12 (100.00%) | 12/12 (100.00%) | +0.00 | 0 / 0 / 12 |
| HumanEval · raw extended | 12/12 (100.00%) | 12/12 (100.00%) | +0.00 | 0 / 0 / 12 |
| MBPP · extracted base | 11/12 (91.67%) | 11/12 (91.67%) | +0.00 | 0 / 0 / 12 |
| MBPP · raw base | 12/12 (100.00%) | 12/12 (100.00%) | +0.00 | 0 / 0 / 12 |
| MBPP · raw extended | 12/12 (100.00%) | 12/12 (100.00%) | +0.00 | 0 / 0 / 12 |

On the same MBPP item in both conditions, extraction removed one of
two top-level functions. The remaining function still referenced the
removed name. Both submitted modules passed unchanged. We retained the
extracted grades and did not ask for replacements.

## Resource use

Each cell shows **without / with**. Token counts are totals. Mean elapsed
seconds measure the local request, excluding offline grading. The shared
machine makes timing unsuitable for a speed claim.

| Task | Input tokens | Generated tokens | Mean seconds | Truncated |
|---|---:|---:|---:|---:|
| HumanEval+ | 3,956 / 8,108 | 16,635 / 18,796 | 15.7 / 16.2 | 0 / 0 |
| MBPP+ | 2,671 / 6,823 | 10,904 / 17,335 | 12.9 / 19.9 | 0 / 0 |
| GSM8K | 900 / 1,588 | 2,151 / 3,267 | 6.2 / 6.7 | 0 / 0 |
| BBH deduction | 1,225 / 1,913 | 2,264 / 2,956 | 5.9 / 6.8 | 0 / 0 |
| BBH arithmetic | 692 / 1,380 | 1,065 / 1,586 | 2.8 / 3.8 | 0 / 0 |
| BBH object tracking | 1,435 / 2,123 | 3,762 / 3,733 | 6.3 / 7.3 | 0 / 0 |

## Scope and reproducibility

All 40 assigned pairs were measured. These are small, exposed subsets with
one response per condition. A four-task sample changes by 25 percentage
points per answer. Base and extended scores use the same completions.
No overall index, general skill ranking or release claim follows.

The unguided answers already passed every raw Python and reasoning check.
These items offer little room to detect a gain. Keep the two guides opt-in.
Before changing either, test a separately chosen task family with independent
constraints or multi-step edits. Do not select only items Muse previously
missed or adjust the guide for the extractor.

The [method and sources](../../../../docs/muse-benchmarks.md) identify
the two guides, dataset revisions, selection rules and private replay steps.
The [measurements](measurements.csv) record anonymous outcomes in assignment
order. Pair numbers are local to each task family. In the CSV, pass is the
primary outcome, base is the extracted base result, and the raw columns
refer to unchanged programs. Non-programming rows have no code splits.
The [review](review.json) binds these files to the controllers and plans.
Recompute the chart and totals from the repository root with

```powershell
python tools/muse_scorecard.py --check --json
```

This verifies the arithmetic and rendering. Full replay of the native
observations requires the private captures. No prompts, responses or
host configuration are distributed.
