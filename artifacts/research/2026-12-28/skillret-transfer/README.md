# Which SkillRet labels transfer to this catalog?

Five of the 10,123 SkillRet training documents matched an original
`SKILL.md` in the [673-entry catalog](https://github.com/strmt7/ai_skills_collection_benchmarked/tree/1cd09d56d83345fcb9d0c719667483bb7e9e673f).
The lookup used exact UTF-8 bytes after converting CRLF to LF. Titles
and repository names were insufficient. Matching text alone cannot
establish identical dependencies or provenance.

The default task search returned the labeled guide first for **28 of 62**
requests (45.2%) and within five for **37 of 62** (59.7%).

| Original guide | Requests | First | Top 3 | Top 5 |
| --- | ---: | ---: | ---: | ---: |
| Research lookup | 12 | 7 | 8 | 8 |
| Brand | 13 | 5 | 6 | 8 |
| Design system | 12 | 9 | 9 | 10 |
| Slides | 16 | 5 | 6 | 7 |
| Search first | 9 | 2 | 2 | 4 |
| Total | 62 | 28 | 31 | 37 |

## What the counts mean

We kept every training request with a positive label that mapped to the
original collection. Each had exactly one mapped label. These requests
represent 61 original IDs. For 56 requests, additional positive labels
had no matching guide here. An unlisted result could also be useful.
This sample cannot establish precision, the ability to decline an
unrelated request, or performance across the collection.

This is a development check of original-guide retrieval. The [earlier
ranking comparison](../../2026-12-15/body-pair-ranking/REPRODUCE.md)
searched the external library and used a different query population.
Do not compare the rates directly. No model ran and no guide received
evaluation credit. None of the matched documents identifies the three
maintained guides for clarification, API contracts and support replies.

## Reproduce

Use the repository's [validation environment](../../../../docs/development.md)
with the source revision above available locally. Obtain the pinned
[SkillRet training data](https://huggingface.co/datasets/anonymous-ed-benchmark/SKILLRET/tree/2952a620e1ed7cd7037934d96ac918f44da03e1e/data).
Point `--data` at the directory containing `skills/train.jsonl`,
`queries/train.jsonl` and `qrels/train.jsonl`. From the repository root run

```sh
python -I -B artifacts/research/2026-12-28/skillret-transfer/verify.py --data DATA
```

The replay checks the three input hashes, reads the frozen catalog tree,
runs the repository's current task search and compares the top-five
ranking digest and all counts with [the record](results.json).
No external query text or document is redistributed.
