# How many skill previews should I read?

Start with the three default results. Check that the suggestions cover each
part of the request. The first page often contained a useful match, but it
contained every labeled skill for only 1,553 of 4,096 requests.

| Results inspected | At least one match | All labeled skills | Mean recall |
| ---: | ---: | ---: | ---: |
| 1 | 3,486 | 1,073 | 50.60% |
| 3 | 3,801 | 1,553 | 63.94% |
| 5 | 3,892 | 1,711 | 67.68% |
| 6 | 3,916 | 1,756 | 68.71% |
| 9 | 3,962 | 1,877 | 71.10% |

The second page supplied a first match for 115 requests and completed the
set for 203. The third page supplied a first match for another 46 and
completed the set for 121. These counts overlap. Mean recall gives each
request equal weight and measures the fraction of its labels found.

## What changed when instructions were available?

With just names and descriptions, the same ranker returned a relevant
skill in the first three for 2,903 requests. Including instructions gave
920 requests a first-page hit. Another 22 had a hit only with summaries.
The [paired counts](scores.json) cover every cutoff above.

The study used 10,123 external skills and SkillRet training requests with
positive labels. It measures retrieval on that corpus. It cannot establish
how often to abstain, which skills are necessary, token savings, or better
model performance. No official test data or model calls were used.

## A local example

In the maintained catalog preview, “Keep repeated inputs in order” placed
`python-ordered-work` at rank 15. “Python ordered concurrency with bounded
read-ahead and duplicate inputs” placed it first. These examples illustrate
how to make a task specific. The second query was written after inspecting
the first result. Neither belongs to the SkillRet comparison.

## Reproduce

Run from the repository root with Python 3.11 or later.

```sh
python -I -B artifacts/research/2026-12-20/retrieval-depth/verify.py
```

This checks [recorded hits](hits.tsv) and recomputes the table. Each row
contains a 16-character query ID hash prefix, the label count and two
sequences of hits in rank order. A dash means no results. Empty lists stay
in the denominator. The rows retain no query text or skill instructions.

To repeat both rankings, append `--data PATH` pointing to the directory
containing `queries/train.jsonl`, `skills/train.jsonl` and `qrels/train.jsonl`
from the [pinned training data](https://huggingface.co/datasets/anonymous-ed-benchmark/SKILLRET/tree/2952a620e1ed7cd7037934d96ac918f44da03e1e/data).
The script checks file and ranker digests. It compares positions of relevant
results through rank nine. Reordering two irrelevant skills can leave the
record unchanged.

For each original ID, keep the query with the lowest SHA-256 of its ID.
Sort groups by the SHA-256 of `skill-discovery-v1/` followed by the original
ID. Keep the first occurrence of each nonblank normalized text (NFKC, case
folding and whitespace collapse) and exclude requests over 4,096 characters.
Take the final 4,096 eligible groups. The [roster test](../../../../tests/test_package_ranking.py)
checks for overlap with 18,944 query IDs across the pilot, transfer,
installed search, body pair and window studies. No IDs overlap. The skill
pool is shared.

Both runs use the same search implementation. The summary control supplies
empty instruction bodies. Each index retains only terms and adjacent pairs
needed for these queries, with full field lengths. Relevance labels enter
after both rankings. This is a development comparison with no claim of
independence between related requests.
