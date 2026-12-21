# Does a more varied shortlist help?

Keep the current default. Diversifying the first three results helped more
requests find every labeled skill, but some requests lost their only match.
The search command is unchanged.

| Labels per request | Requests | Complete before | Complete after | Gained | Lost |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1,321 | 1,173 | 1,169 | 17 | 21 |
| 2 | 1,344 | 343 | 404 | 77 | 16 |
| 3 | 1,431 | 37 | 82 | 47 | 2 |
| All | 4,096 | 1,553 | 1,655 | 141 | 39 |

A gain means only the candidate retrieved every label. A loss means only
the baseline did. Across requests with multiple labels, complete coverage
rose from 380 to 486. Mean recall across all requests rose from 63.94% to
65.81%. Two safeguards failed at rank three. Single-label coverage fell by
four requests and the number with any match fell from 3,801 to 3,800.

## How the alternative works

Start with the 50 highest scoring skills. For each skill, collect the
distinct query terms found in its full text. Keep the first result.
At each subsequent position divide each remaining score by one plus its
largest Jaccard similarity to any selected set. Similarity is the number
of shared terms divided by the number in either set, or zero for two
empty sets. Break ties in the original order. Stop after nine results.

This exploratory comparison reuses the [SkillRet training panel](../../2026-12-20/retrieval-depth/README.md)
and its 10,123 external skills. It measures label retrieval. Agent task
success and performance on unseen requests remain unmeasured.

## Reproduce

From the repository root, recompute [all results](scores.json) at ranks
1, 3, 6 and 9 with Python 3.11 or later. Each line in [candidate.txt](candidate.txt)
has nine bits in the original panel order. A one marks a labeled result.

```sh
python -I -B artifacts/research/2026-12-21/skillret-diversity/verify.py
```

For a full replay, append `--data DIRECTORY` using the pinned training
files described in the linked study. The verifier checks the ranking code,
training inputs and the ordered prediction digest before reading relevance
labels. It then checks both sets of hit masks against those labels.
No raw queries or skill text are included in this report.
