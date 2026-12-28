# Muse results by request order

These [development comparisons](muse-benchmarks.md) group each pair by the
condition scheduled first. Read across a row to compare both answers on
the same tasks. The two tables use **different tasks** within each study.
A difference between tables cannot isolate an effect of request order.

A win means only the guided answer passed. A loss means only the
unguided answer passed. The change is in percentage points. A zero
change can include both wins and losses.

## Without skills first

| Study | Without skills | With skill | Change | Wins | Losses | Ties |
|---|---:|---:|---:|---:|---:|---:|
| HumanEval+ | 6/6 (100.00%) | 6/6 (100.00%) | 0.00 | 0 | 0 | 6 |
| MBPP+ | 6/6 (100.00%) | 6/6 (100.00%) | 0.00 | 0 | 0 | 6 |
| GSM8K | 2/2 (100.00%) | 2/2 (100.00%) | 0.00 | 0 | 0 | 2 |
| BBH deduction | 2/2 (100.00%) | 2/2 (100.00%) | 0.00 | 0 | 0 | 2 |
| BBH arithmetic | 2/2 (100.00%) | 2/2 (100.00%) | 0.00 | 0 | 0 | 2 |
| BBH object tracking | 2/2 (100.00%) | 2/2 (100.00%) | 0.00 | 0 | 0 | 2 |
| IFEval · pilot | 5/6 (83.33%) | 5/6 (83.33%) | 0.00 | 0 | 0 | 6 |
| IFEval · follow-up | 11/14 (78.57%) | 10/14 (71.43%) | -7.14 | 0 | 1 | 13 |
| AIME 2025 | 4/15 (26.67%) | 7/15 (46.67%) | +20.00 | 4 | 1 | 10 |
| AIME 2026 | 6/15 (40.00%) | 6/15 (40.00%) | 0.00 | 1 | 1 | 13 |
| HumanEval+ · transfer | 6/6 (100.00%) | 6/6 (100.00%) | 0.00 | 0 | 0 | 6 |
| MBPP+ · transfer | 5/6 (83.33%) | 6/6 (100.00%) | +16.67 | 1 | 0 | 5 |
| NumPy or pandas | 5/8 (62.50%) | 5/8 (62.50%) | 0.00 | 0 | 0 | 8 |
| Other libraries | 7/8 (87.50%) | 7/8 (87.50%) | 0.00 | 0 | 0 | 8 |

## With skill first

| Study | Without skills | With skill | Change | Wins | Losses | Ties |
|---|---:|---:|---:|---:|---:|---:|
| HumanEval+ | 6/6 (100.00%) | 6/6 (100.00%) | 0.00 | 0 | 0 | 6 |
| MBPP+ | 5/6 (83.33%) | 5/6 (83.33%) | 0.00 | 0 | 0 | 6 |
| GSM8K | 2/2 (100.00%) | 2/2 (100.00%) | 0.00 | 0 | 0 | 2 |
| BBH deduction | 2/2 (100.00%) | 2/2 (100.00%) | 0.00 | 0 | 0 | 2 |
| BBH arithmetic | 2/2 (100.00%) | 2/2 (100.00%) | 0.00 | 0 | 0 | 2 |
| BBH object tracking | 2/2 (100.00%) | 2/2 (100.00%) | 0.00 | 0 | 0 | 2 |
| IFEval · pilot | 5/6 (83.33%) | 4/6 (66.67%) | -16.67 | 0 | 1 | 5 |
| IFEval · follow-up | 12/14 (85.71%) | 13/14 (92.86%) | +7.14 | 1 | 0 | 13 |
| AIME 2025 | 6/15 (40.00%) | 10/15 (66.67%) | +26.67 | 5 | 1 | 9 |
| AIME 2026 | 10/15 (66.67%) | 10/15 (66.67%) | 0.00 | 1 | 1 | 13 |
| HumanEval+ · transfer | 5/6 (83.33%) | 5/6 (83.33%) | 0.00 | 0 | 0 | 6 |
| MBPP+ · transfer | 3/6 (50.00%) | 3/6 (50.00%) | 0.00 | 0 | 0 | 6 |
| NumPy or pandas | 3/8 (37.50%) | 6/8 (75.00%) | +37.50 | 3 | 0 | 5 |
| Other libraries | 6/8 (75.00%) | 7/8 (87.50%) | +12.50 | 2 | 1 | 5 |

The transfer rows use the installed Python guide. The last two rows
use that guide on BigCodeBench Complete. The interrupted repeat is
excluded. AIME uses exact match and formatting can affect the result.
The IFEval rows score whole prompts. Keep studies separate.

Recheck the [source measurements](skill-effectiveness.md) and this table
with `python tools/muse_scorecard.py --order --check --json`.
