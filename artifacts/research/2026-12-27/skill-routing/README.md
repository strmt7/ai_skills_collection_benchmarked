# When should a library skip a suggestion?

Use ordinary search to explore. If adding a weak substitute would be
costly, try `--recommend` with [the actions the agent can take](../../../../docs/installation.md#choose-a-procedure-before-acting).
Review any candidate before using it. In this experiment a stricter
rule skipped many unjudged suggestions and also missed useful guides.

## What changed

We used the [same two panels](../../2026-12-15/body-pair-ranking/hits.tsv)
of 4,096 SkillRet training requests. We divided the 10,123 external
skills into groups of 5,076 and 5,047 by ID hash. Each request was
tested once with each group available. The **16,384 conditions represent
8,192 requests**. Neither panel is unseen. Availability is artificial.
No model was called.

Ordinary action filtering ranks only available guides. The alternative
ranks all guides, then offers the first only if it is available and the
name or description shares a normalized word with the task. This also
changes ranking statistics because the index spans more documents.
See the [study design](study.md).

| Conditions | Filtered hits | Stricter hits | Filtered unjudged | Stricter unjudged | Stricter abstentions | Gains | Losses |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| First panel | 4,081 | 3,507 | 4,111 | 562 | 4,123 | 8 | 582 |
| Second panel | 3,994 | 3,460 | 4,198 | 608 | 4,124 | 4 | 538 |
| Both | 8,075 | 6,967 | 8,309 | 1,170 | 8,247 | 12 | 1,120 |

A hit means the returned skill has a positive label. An unjudged skill
may also help. Ordinary filtering always returned a result here. Gains
and losses count changes in hit status on the same request and group.

- When at least one labeled guide was available, the hit rate fell
  from **69.2% to 59.7%** across 11,663 conditions.
- When none was available, suggestions fell from **4,721 to 352**.
- Among returned suggestions, the labeled share rose from **49.3% to
  85.6%**. That share excludes abstentions. It cannot measure task success.

A follow-up count of the 1,120 losses found 1,065 unavailable winners
(`HX` in the paired rows), 50 body-only matches (`HB`) and five unjudged
substitutes after reranking (`HU`). Of 55 body-only matches, 50 were
labeled hits in the original full-library ranking. The scope test alone
can reject a useful guide. This breakdown was exploratory.

If a hit is worth one unit and skipping costs nothing, the stricter
rule breaks even when an unjudged suggestion costs 1,108 / 7,139, about
0.155 units. This is a hypothetical tradeoff. We did not measure that
cost or the quality of unjudged skills.

## Check against the maintained library

With only source reading and search enabled, the earlier [installation
check](../muse-lookup/routing.md) found one eligible guide. On those
same inputs, the stricter rule declined 60 standalone math problems
(51 unavailable winners and nine body-only matches) and four project
issues (four unavailable winners). This shows why an empty result cannot
be interpreted as proof that no guide would help. The diagnostic used
existing inputs and did not change any Muse study or score.

The Agent Skills guides discuss [near misses when testing activation](https://agentskills.io/skill-creation/optimizing-descriptions)
and [comparisons with an unassisted baseline](https://agentskills.io/skill-creation/evaluating-skills).
A future model comparison should include tasks that need no skill and
keep the empty results in both the assignment log and the denominator.

## Reproduce the SkillRet results

From the repository root with Python 3.11 or later, run

```sh
python -I -B artifacts/research/2026-12-27/skill-routing/verify.py
```

This checks input digests, row consistency against earlier hits and
[all counts](scores.json). Append `--data PATH` for full replay with
the [pinned training files](../../2026-12-20/retrieval-depth/README.md#reproduce)
and the two search files pinned in the verifier. That replay ranks
before reading labels and checks every outcome. Use this study's
revision if the search code has changed.

Each line of [pairs.txt](pairs.txt) follows the earlier roster order.
The first three characters describe group zero, the next three group
one. Each triple gives label availability (`+` or `-`), ordinary result
and stricter result. `H` denotes a labeled hit, `U` an unjudged offer,
`.` no match, `X` an unavailable first result and `B` a body-only match.
The compact rows do not identify which unjudged skill was returned.
