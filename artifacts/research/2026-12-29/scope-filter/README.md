# When a language mention is a poor filter

Start with ordinary search. Use `--require-scope` only to inspect a
specific constraint. Do not infer the constraint from a word in the request.

In an installed library, a C++ build request ranked a Makefile reviewer
above the generator. Requiring C++ in the name or description surfaced the
generator. This single diagnostic prompted a broader check. It is not a
labeled benchmark task.

## What happens if every language mention becomes mandatory?

We screened the two [SkillRet training panels](../../2026-12-26/retrieval-tradeoffs/README.md)
again. Among 8,192 requests, 1,645 contained exactly one distinct word from
a fixed list of eleven language names. The table counts requests with at
least one labeled guide among the first three results.

| Panel | Selected | Ordinary | Filtered | Gained a hit | Lost every hit |
| --- | ---: | ---: | ---: | ---: | ---: |
| Exploration | 801 | 739 | 256 | 9 | 492 |
| Second panel | 844 | 779 | 297 | 5 | 487 |

Every filtered list contained a result. An empty-list fallback would
have recovered none of the losses. A language can be incidental, and a
useful guide might address another part of the task. Even names like
“Go” can be ordinary words. A catalog label may omit a valid alternative.

## Follow-up with four previews

After seeing those losses we kept the first three results fixed. We
compared the ordinary fourth result with the first filtered result
outside the initial three. This is exploratory reuse of the same tasks.

| Panel | Ordinary four, any | Three plus one, any | Ordinary four, complete | Three plus one, complete |
| --- | ---: | ---: | ---: | ---: |
| Exploration | 750 | 746 | 300 | 285 |
| Second panel | 791 | 784 | 306 | 300 |

Compared with four ordinary previews, the extra filtered preview gained
a first hit on six requests but lost all hits on 17. Try ordinary paging
first. Keep the filter for deliberate inspection of a specific term.

## Replay and limits

Run from the repository root with Python 3.11 or newer and the
[original SkillRet training inputs](../../2026-12-20/retrieval-depth/README.md).

```sh
python -B artifacts/research/2026-12-29/scope-filter/verify.py --data /path/to/training
```

The [replay](verify.py) verifies the panel reader, input digests, request
order and original first-nine hit patterns. It builds the ordinary and
filtered lists independently from all 10,123 external skills and checks
that each filtered order equals the original order restricted to matching
names and descriptions. Selection uses the same tokenizer as lookup. The
[results](results.json) include all exclusion counts, the eleven names,
mean recall and complete coverage. A complete hit requires every labeled
guide. The second panel retains the earlier study's “confirmation” key.
Both are development data here. Neither measures this collection's
relevance or model task performance.
