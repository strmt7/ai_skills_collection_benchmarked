# Which guide should come first?

**Keep the current ranking and review alternatives manually.** On
4,096 [SkillRet](https://arxiv.org/abs/2605.05726) training requests,
the existing ranker returned a labeled guide first 3,513 times. Combining
ranks instead of scores lost 572 net hits. Giving each field the same
peak score lost 299. Both alternatives also reduced coverage at three.

| First guide has a positive label | Panel 1 | Panel 2 | Overall | Gained / lost vs default |
| --- | ---: | ---: | ---: | ---: |
| Default | 1,765 | 1,748 | 85.77% | — |
| Reciprocal rank fusion | 1,463 | 1,478 | 71.80% | 46 / 618 |
| Linear combination | 1,622 | 1,592 | 78.47% | 28 / 327 |

The [protocol](study.md) compares the name and description with the
full document and its adjacent instruction words. It adapts
[reciprocal rank fusion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion)
and [score normalization](https://www.elastic.co/search-labs/blog/linear-retriever-hybrid-search)
to two overlapping lexical views. No embeddings or model calls participate.
The default covered every labeled skill in the first three results for
1,604 requests. Reciprocal fusion covered 1,364 and linear fusion 1,514.

## Can agreement rescue a missing recommendation?

We simulated twelve different availability groups per request. There
were 7,758 cases with a labeled skill available. Ordinary recommendations
abstained on 4,183 of them, including cases where the top match was
unavailable. The following counts are **additional** offers. The two
alternatives overlap and cannot be added.

| Runner-up rule | Added previews | Labeled | Unjudged | Abstentions left where a label was available |
| --- | ---: | ---: | ---: | ---: |
| Available and matches a scope word | 3,742 | 771 | 2,971 | 3,180 |
| Also wins both alternative rankings | 216 | 52 | 164 | 4,113 |

Of those 164 unjudged previews, 146 had no labeled guide in their group.
Requiring the same agreement for ordinary winners would also remove
774 labeled suggestions. Neither panel passed either advancement screen.
An unjudged offer may still be useful. The groups simulate availability,
not actual permissions. These training labels do not measure installed
guide relevance, performance on the official test set or gains for Muse.

## Replay

From the repository root, use the [pinned training files](../../2026-12-20/retrieval-depth/README.md)
and [15,954-ID export](../../2026-12-28/split-requests/README.md) outside
the checkout. Run with Python 3.11 or later.

```sh
python -I -B artifacts/research/2026-12-29/retrieval-fusion/verify.py --roster ROSTER --data DATA
```

The protocol and assignment were frozen locally. The replay verifies
the full ordered predictions against their digest before loading labels.
Compare [all paired counts](results.json) including both panels and the
union. Each request contributes twelve linked availability conditions.
Documents and topics can recur across requests.

Use `--roster ROSTER --export-remaining NEW_FILE` without `--data` to
export 11,858 remaining request digests. Remove any later assignments
before drawing new development panels. Keep all training data outside
model confirmation.
