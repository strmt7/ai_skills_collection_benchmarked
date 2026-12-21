# Finding skills by adjacent words

A request for "connection pool" can match a skill that discusses connections
and pools in unrelated sections. The updated search gives extra credit when
the words occur together, in order, within the instructions. It counts each
distinct pair once per document after word normalization and stop word removal.
It scores the heading separately.

## What changed in the first three results

Each row compares the previous search with the new one on 4,096 different
SkillRet training requests. The second group was reserved until the first
passed the [decision criteria](protocol.md).

| Group | nDCG@3 | Recall@3 | Relevant first | All relevant found | None found |
| --- | --- | --- | --- | --- | --- |
| Development | .6674 → .6961 | .6313 → .6581 | 3,407 → 3,534 | 1,569 → 1,665 | 334 → 238 |
| Replication | .6453 → .6758 | .6095 → .6355 | 3,332 → 3,483 | 1,451 → 1,542 | 382 → 301 |

nDCG rewards placing relevant skills earlier. Recall gives equal weight to
each request and measures the fraction of its relevant skills found.
On replication, nDCG@3 improved for 539 requests, declined for 141 and
stayed the same for 3,416. The mean paired gain was .0306 with an approximate
95% interval of .0264 to .0347. Both rounds passed all eleven checks.
[Detailed results](results.json) include cutoffs 3, 5 and 10 by label count.

Both samples share the same 10,123 documents. Similar topics and overlapping
labels can narrow the estimated intervals. These training results measure
retrieval in an external corpus. They provide no official test score, catalog
activation rate or evidence of better coding outcomes.

## Cost

The reusable index traded memory for ranking quality. On Windows with
CPython 3.14.10, a single build on the training corpus took 7.34 seconds
before and 13.65 seconds after. Process peak working set during construction
rose from 455 to 663 MiB. The two batches of queries together took about
170 and 179 seconds, respectively.

The package command instead retains only matches for a single request.
With 673 original documents already in memory, four fresh processes ran
16 lookups each in previous, current, current, previous order. Their median
lookup times were 328, 304, 320 and 278 ms. Peak working set stayed below
47 MiB in each process before building a separate index to check every
ranking. These observations exclude reading the catalog from disk and
do not establish a speed improvement.

## Check the evidence

From the repository root, recompute the comparisons from [recorded hits](hits.tsv)
with Python 3.11 or later and its standard library.

```sh
python -I -B artifacts/research/2026-12-15/body-pair-ranking/verify.py
```

Rows give the first 16 hexadecimal digits of the hashed request ID, the
number of relevant skills and two decimal masks. Bit zero marks a relevant
first result, bit one a relevant second result and so on. The first 4,096
rows belong to development. The remaining rows belong to replication.

For full replay, obtain the [pinned training files](https://huggingface.co/datasets/anonymous-ed-benchmark/SKILLRET/tree/2952a620e1ed7cd7037934d96ac918f44da03e1e/data).
Keep the original `queries/train.jsonl`, `skills/train.jsonl` and
`qrels/train.jsonl` layout. Pass that parent directory as `--data`.
Run once with the current source, then again with `--ranker` pointing to
an unchanged copy of the [previous source](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/513d6f6223924c2e05d534a9f62de498f3203b26/tools/_package_ranking.py).
The script checks file hashes before using either implementation.

```sh
python -I -B artifacts/research/2026-12-15/body-pair-ranking/verify.py --data DATA
python -I -B artifacts/research/2026-12-15/body-pair-ranking/verify.py --data DATA --ranker PREVIOUS.py
```

The initial comparison used separate processes to project request text,
rank documents and score the frozen lists. The replay rebuilds the same
requests, checks the ordered top ten for the selected method by digest,
then opens relevance judgments to verify every mask. Only the original
two-method prediction files have the combined pre-scoring hashes.
