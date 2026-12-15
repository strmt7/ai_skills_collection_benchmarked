# Finding a skill in an installed library

[Offline lookup](../../../../docs/installation.md#find-a-skill-in-an-extracted-library)
returns three suggestions by default. In this development comparison, searching
the instructions as well as the name and description retrieved **61.1%** of
the relevant skills per request on average. Searching the metadata alone
retrieved **44.1%**. The first three results contained every relevant skill
for only 36.0% of requests. Check the proposed skill before using it.

## Comparison

We used the [SkillRet training split](https://huggingface.co/datasets/anonymous-ed-benchmark/SKILLRET/tree/2952a620e1ed7cd7037934d96ac918f44da03e1e/data).
Both methods used the same [ranking code](../../../../tools/_package_ranking.py),
candidate pool, relevance labels and 2,048 queries. The only difference was
whether we supplied the skill body to the second scoring field. In the
metadata condition that field contained the heading alone. In the full
condition we used the same body fallback as the
[earlier study](../../2026-12-14/skillret-discovery/REPRODUCE.md).

| Results considered | Search inputs | Ranking quality (nDCG) | Mean recall | All relevant skills found |
| ---: | --- | ---: | ---: | ---: |
| 1 | Metadata | 0.5557 | 0.3153 | 14.1% |
| 1 | Metadata and instructions | 0.7993 | 0.4762 | 24.3% |
| 3 | Metadata | 0.4566 | 0.4414 | 23.8% |
| 3 | Metadata and instructions | 0.6430 | 0.6110 | 36.0% |
| 5 | Metadata | 0.4799 | 0.4881 | 27.4% |
| 5 | Metadata and instructions | 0.6641 | 0.6534 | 40.1% |

At three suggestions, ranking quality improved for 810 requests, tied for
1,142 and fell for 96. Mean recall rose by 17.0 percentage points. The
approximate paired 95% interval was +15.5 to +18.4 percentage points, using
the standard error across sampled groups. Related topics and the shared
candidate pool can make groups dependent.

This evaluates document retrieval in an external training corpus. It provides
no official test score, estimate of performance on this collection's 673
skills, or comparison between coding agents. Every query has at least one
relevant skill. The study cannot establish when to abstain. No model was run.

## Reproduce the results

Use the repository root and Python 3.11–3.14. The first command checks the
[summary](results.json) against the [per-query hits](hits.tsv). The second
also rebuilds rankings. Supply a directory containing only the three required
training files at `skills/train.jsonl`, `queries/train.jsonl` and
`qrels/train.jsonl` from the linked revision.

```sh
python artifacts/research/2026-12-15/installed-skill-search/verify.py
python artifacts/research/2026-12-15/installed-skill-search/verify.py --data <training-directory>
```

The replay checks the source hashes and uses the prior study's ordering
of original request groups. It takes zero-based positions 4,608 through
6,655 and rejects overlap with the two earlier samples by identity or query
text. Each TSV row contains the first 16 hexadecimal characters of the
query ID's SHA-256, the count of relevant skills and two five-bit hit masks.
Bit zero is the first result. The masks support independent metric checks.
Only a replay with the input files can check the underlying rankings.
