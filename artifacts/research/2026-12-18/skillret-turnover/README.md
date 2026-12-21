# Which relevant guides changed?

Across 4,392 synthetic SKILLRET queries, the collection found a relevant
guide missed by full-text BM25 on 1,345 queries at five results. It lost
at least one relevant guide on 38 queries. A query can appear in both groups.
Eleven queries kept the same recall while exchanging relevant guides.
On four queries, earlier relevant results improved nDCG despite a loss.

Each row counts all 7,187 labeled query–guide pairs exactly once.

| Results considered | Both | Only collection | Only BM25 | Neither |
| ---: | ---: | ---: | ---: | ---: |
| 5 | 3,416 | 1,547 | 38 | 2,186 |
| 10 | 3,892 | 1,516 | 29 | 1,750 |
| 15 | 4,144 | 1,473 | 33 | 1,537 |

These are exploratory counts from the [original comparison](../skillret-test/README.md).
A query with three labeled guides contributes three pairs. The original
recall metric gives each query equal weight. Neither analysis measures
whether an agent uses a guide or solves the task.

## Check the counts

Run `python -I -B verify.py` from this directory with Python 3.11 or later.
The verifier checks the frozen inputs and counts the overlap at each cutoff.
To reproduce the identities from source, follow the original comparison's
instructions to generate both prediction files. Then run
`python -I -B verify.py --replay DIR` with that directory. It must contain
`bm25.json`, `collection.json` and `data/qrels/test.jsonl`. The command verifies
all three digests and compares every reconstructed hit and identity.

Each line of [labels.txt](labels.txt) corresponds to the same line of
[hits.tsv](../skillret-test/hits.tsv). The two columns follow BM25 and
collection order. Within a query, sort the relevant skill IDs lexicographically
and number them from one. Each column lists those numbers in hit order
through rank 15. A dash means no hits. For example, `21 1` means BM25
found the second guide then the first, while the collection found only
the first. The same number on another line may identify a different guide.
