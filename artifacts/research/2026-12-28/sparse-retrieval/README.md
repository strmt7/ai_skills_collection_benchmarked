# Should the next available guide be offered?

Keep strict recommendations. When the best match was unavailable, a
second choice sometimes recovered a labeled guide. Even with extra
evidence from the name or description, fewer than one in four added
suggestions had a relevance label. An unjudged offer may still be useful.

For an installed library, use [the explanation](../../../../docs/installation.md#choose-a-procedure-before-acting)
to see why the top guide was withheld. Browse other matches separately
if the cost of checking them is acceptable.

## What we measured

The earlier [half-library test](../../2026-12-27/skill-routing/README.md)
left about half the guides available. Here, only 11 of 130 maintained
guides fit the four actions in the [discovery replay](../installed-task-batches/README.md)
when run on [the updated collection](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/5f5f897aacc0a0c8945a0801701cde577d114c67).
To approximate that fraction, we partitioned the 10,123 external
[SkillRet](https://arxiv.org/abs/2605.05726) training skills into 12 groups
of 784 to 892 by ID hash. For each of 4,096 requests we treated each
group in turn as available. These are **4,096 requests**, with 49,152
linked conditions. In 7,807 conditions at least one labeled guide was
available.

Each row below counts offers. The first row counts the top result if
available and matched in the name or description. The other rows count
**additional** offers when that winner was unavailable. The pair rule
requires the runner-up to match an adjacent pair of normalized task
words that the winner did not match in those fields. It is a subset of
the second row. The last column is a subset of the unjudged offers.

| Rule | Hits | Unjudged | Labeled share of offers | Offers with no label available |
|---|---:|---:|---:|---:|
| Winner | 3,480 | 591 | 85.48% | 511 |
| Add runner-up | 761 | 2,921 | 20.67% | 2,668 |
| Add runner-up only with a new pair | 456 | 1,406 | 24.49% | 1,283 |

| Panel | Winner hits / offers | Extra runner-up hits / offers | Extra pair hits / offers |
|---|---:|---:|---:|
| First 2,048 | 1,729 / 2,036 | 381 / 1,843 | 228 / 918 |
| Next 2,048 | 1,751 / 2,035 | 380 / 1,839 | 228 / 944 |

Both panels showed the same tradeoff. Requiring a new pair increased
the share labeled and missed many hits. Neither panel met the
[decision rule](study.md) of more labeled than unjudged additions.
The design was recorded locally before scoring. It was not externally
registered. No model was called. Artificial availability does not capture
correlations between tasks, tools, permissions and technologies. These
are retrieval diagnostics on training data. They cannot establish how
well a guide improves task completion.

## Reproduce the SkillRet results

From the checkout root with Python 3.11 or later, run

```sh
python -I -B artifacts/research/2026-12-28/sparse-retrieval/verify.py
```

This checks the [ordered rows](hits.tsv) and recomputes all counts.
Append `--data DIRECTORY` for full replay with the [pinned training files](../../2026-12-20/retrieval-depth/README.md#reproduce).
The verifier checks both panels' predictions together before reading labels.
Selection excludes 31,232 earlier requests by original group and normalized
text. Related requests and skills may still overlap.

Each row contains a query ID hash prefix, the number of groups with
labels, and three outcomes in table order. `H` means a labeled hit,
`U` an unjudged offer with a label available, `N` an unjudged offer
without any label available and `.` no offer.

## What blocked the maintained guides?

In a separate replay, 52 of 80 earlier coding prompts ranked a guide
without a procedure declaration first. Of those 52, just three ranked
a coding guide first and one ranked a testing guide first. The other
48 fell into six categories, including 16 cloud and SDK guides and 13
communication and support guides. A category mismatch alone cannot
establish irrelevance. Review the intended task before extending
a guide's declared actions.

| Development inputs | Prompts | No declaration | Missing actions | No scope | No topic | Offered |
|---|---:|---:|---:|---:|---:|---:|
| EvalPlus first | 24 | 12 | 3 | 6 | 3 | 0 |
| EvalPlus transfer | 24 | 19 | 0 | 2 | 2 | 1 |
| BigCodeBench | 32 | 21 | 1 | 4 | 3 | 3 |

The [earlier replay](../installed-task-batches/README.md) counted 53
missing declarations on another revision. This version has 15 guides
with declarations. The four allowed actions are reading code, editing
code, reading tests and running tests. Neither replay has independent
relevance judgments. No model requests or grades enter this check.

To verify these counts, use this study's revision and the same five
dataset directories and dependencies as the [earlier replay](../installed-task-batches/README.md#reproduce-the-counts).
From the checkout root, run

```powershell
python -I -B artifacts/research/2026-12-28/sparse-retrieval/library.py `
  --evalplus $evalplus --bigcodebench $bigcodebench --ifeval $ifeval `
  --aime25 $aime25 --aime26 $aime26
```

This checks all 180 previous decisions, including the 100 noncoding
prompts. It verifies the 80 coding explanations against the unrestricted
winner and a separate eligibility check, then compares the category totals
with the [record](review.json).
