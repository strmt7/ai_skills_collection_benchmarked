# When focused search hides relevant skills

Start with ordinary task search. Use focused mode only as a second view when you know the terms the author uses. A result list can look plausible even if it has dropped every relevant skill.

Across 8,192 external SkillRet training requests, the first three default results included a relevant skill for 7,653 requests. Focused search found one for 4,446. It gained 53 requests and lost 3,260. Only 333 focused lists were empty. Checking for an empty list alone would miss most failures.

| Search | First result relevant | Recall at 3 | nDCG at 3 | All relevant skills in first 3 |
| --- | ---: | ---: | ---: | ---: |
| Default | 7,017 | 64.68% | 0.6860 | 3,207 |
| Focused | 4,243 | 35.72% | 0.3896 | 1,810 |

Recall averages the fraction of relevant skills retrieved for each request. nDCG gives earlier relevant results more credit. The [full results](scores.json) also cover five results and both 4,096-request groups.

## Scope

This is a development comparison on the [previously studied training groups](../../2026-12-15/body-pair-ranking/REPRODUCE.md). All requests have a relevant answer. The study cannot measure rejection of unrelated tasks, coding performance, or generalization to unseen requests. No skill was executed. We kept both search modes unchanged. See the [design](study.md).

## Reproduce

From the repository root with Python 3.11 or later, run the following command.

```sh
python -I -B artifacts/research/2026-12-18/focused-retrieval/verify.py
```

This checks the stored [outcomes](hits.tsv) against the published roster and default relevance masks, then recomputes both sets of metrics. Each mask uses bit zero for rank one through bit nine for rank ten. The last two columns count returned items up to ten. The input columns contain hashed IDs only.

To recompute the rankings, obtain the three pinned training files described in the earlier study and add `--data PATH` pointing to their common parent. Use the same repository revision as the study. The full replay reads 10,123 skill records and checks input digests before ranking. It builds one reusable index limited to the union of query terms and pairs. Full field lengths are retained. The labels are joined after ranking. The optional filter applies before truncation.
