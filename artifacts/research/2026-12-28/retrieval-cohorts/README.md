# How many requests had we seen before?

Only **24 of 62** requests in the [catalog comparison](../skillret-transfer/README.md)
fell outside the request families used in nine earlier training rosters.
The original results still describe those 62 searches. Treating them
as independent replication would overstate the evidence.

| Earlier use | Requests | First | Top 3 | Top 5 |
| --- | ---: | ---: | ---: | ---: |
| Same request ID | 35 | 18 | 18 | 21 |
| Related request only | 3 | 1 | 1 | 1 |
| No link found | 24 | 9 | 12 | 15 |
| All | 62 | 28 | 31 | 37 |

Among requests with no link the labeled guide ranked first for 37.5% and within
five for 62.5%. The groups are small and differ in composition. These
rates cannot tell us whether earlier use helped or hurt. All requests
came from a training split. Only five original guide texts matched.
The overlap check says nothing about a model's training data or answers.

## Keeping future comparisons separate

The [selector](../../../../tools/_retrieval_cohorts.py) connects requests
that share a publisher `original_id` or the same ordered tokens after
the ranker's normalization. It follows chains through other variants,
including requests too long for the search command. If no tokens survive,
only equivalent normalized text or shared family identity links the row.
A repeated ID or an ambiguous historical hash stops selection.

The 35,328 prior IDs excluded 40,371 of 63,259 training rows. Adding the
catalog comparison brings the exclusion to 40,403. Choosing the lowest
SHA-256 request ID among usable members of each remaining group leaves
**20,050 candidates**. Different groups can still share topics, wording,
documents and labels. Check for additional related tasks before drawing
inferences. Keep this pool separate from model confirmation.

## Reproduce

Use the [catalog study's pinned data](../skillret-transfer/README.md#reproduce)
and a checkout with its source revision available. From the repository root run

```sh
python -I -B artifacts/research/2026-12-28/retrieval-cohorts/verify.py --data DATA
```

This retrospective check reads the published training labels to identify
the earlier catalog sample. It verifies all three input hashes, the original
ordered ranking digest and the [subgroup counts](results.json).
Use `--export-ids PATH` with a new file outside the checkout for a separate
experiment. The file contains only sorted SHA-256 request IDs, one per line.
Check its digest against `remaining_representatives` before selecting tasks.
Give the ranker only the selected inputs and guide documents. Freeze
predictions before grading. Add every subsequent assignment, including
interrupted runs, to the exclusion set before drawing another sample.
