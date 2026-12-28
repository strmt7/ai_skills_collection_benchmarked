# Does splitting a request justify a second choice?

Keep automatic selection unchanged. When the best guide was unavailable,
splitting the request increased the fraction of extra suggestions with a
positive label from **20.1% to 47.1%**. It also discarded 524 labeled
suggestions. Neither panel met the [manual review criteria](study.md).

| Extra suggestions | First panel | Second panel | Both | Labeled share, 95% Wilson interval |
| --- | ---: | ---: | ---: | ---: |
| Runner-up with a matching name or description word | 371/1,869 | 376/1,853 | 747/3,722 | 20.1% (18.8–21.4%) |
| Also require separate wins on parts of the request | 112/236 | 111/237 | 223/473 | 47.1% (42.7–51.6%) |

Each cell gives labeled hits divided by extra offers. Both rules required
the runner-up to be available. Neither changed any existing suggestion.
Of the 250 unjudged offers under the split rule, 233 came from groups
without an available labeled guide. Unjudged guides might still help.
These fractions cannot establish precision or task success.

## Why keep the existing behavior?

Only **10 of 103** extra offers had a positive label on requests with
one labeled guide. On requests with multiple labels, **213 of 370** did.
Several sentences can still describe a single goal. At lookup time,
the user and the agent do not know the number of positive labels.

For separate deliverables, use [independent lookups](../../../../docs/installation.md#choose-a-procedure-before-acting).
Keep qualifiers, constraints and negations with their goal. Check the
permissions for each task separately.

## Scope and reproducibility

The two panels used 4,096 distinct requests from the [SkillRet training
split](https://huggingface.co/datasets/anonymous-ed-benchmark/SKILLRET/tree/2952a620e1ed7cd7037934d96ac918f44da03e1e/data).
Of those, 2,582 split into two to seven parts. The [study](study.md)
simulated availability with 12 groups per request. Of 49,152 linked
conditions, 7,763 had an available positive label. The winner rule
produced 3,468 labeled hits and 607 unjudged offers. It left 4,295
conditions with available labels unresolved. The unrestricted extra
choice reduced that number to 3,548 and the split rule to 4,072.

These are simulations on external guides. They do not measure installed
permissions, real user intent, or Muse performance. Requests can share
topics and guides, limiting the interpretation of the intervals.

From the repository root, recompute [the scores](results.json) from
[the ordered outcomes](hits.tsv) with Python 3.11 or later.

```sh
python -I -B artifacts/research/2026-12-28/split-requests/verify.py
```

For full replay add `--roster PATH --data DATA`. Use the 20,050-ID file
from the [overlap audit](../retrieval-cohorts/README.md) and its pinned
training files. The verifier checks the full ordered prediction digest
before joining labels. To reserve the remaining **15,954 IDs**, use
`--roster PATH --export-remaining NEW_FILE`. This operation needs no
training files. Use the resulting list outside the checkout for the next
development study and subtract any subsequent assignments before use.

Each row records the request hash prefix, number of labels, number of
groups with labels, usable part count (zero when outside the range),
then the winner and both additional decisions. `H` means a labeled hit,
`U` an unjudged offer with a label available, `N` an unjudged offer
without a label available and `.` no offer. The additional columns
describe alternatives. Never sum them.
