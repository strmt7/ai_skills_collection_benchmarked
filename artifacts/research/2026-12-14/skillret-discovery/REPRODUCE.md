# Finding skills from a task description

The [task search](../../../../docs/installation.md#find-a-skill-before-exporting) ranked more relevant
skills in the first five results than either lexical baseline in this
development comparison. In **39.4%** of requests it found every labeled
skill in those five results. Review the suggestions before using them.

## Results on 4,096 requests

| Search method | Ranking quality (nDCG@5) | Recall@5 | All relevant skills in top five |
| --- | ---: | ---: | ---: |
| Exact lookup with the entire request | 0.00000 | 0.00000 | 0.00000 |
| Publisher BM25 with names and descriptions | 0.46963 | 0.47961 | 0.26440 |
| Publisher BM25 with full instructions | 0.62638 | 0.60347 | 0.34399 |
| Task search with summaries and full instructions | **0.67158** | **0.65165** | **0.39404** |

Ranking quality rewards relevant results near the top. Recall measures the
fraction of relevant skills retrieved, averaged over requests. The last
column counts a request only if every labeled skill appears in the first five.

Against full-text BM25, task search improved ranking quality on 930 requests,
tied on 2,767 and lost on 399. Mean paired change was +0.04520. An approximate
95% interval based on the standard error across request groups runs from
+0.03910 to +0.05130. Related topics and repeated skills can introduce
dependence across groups. These intervals describe this sample only.

Task search took longer. On this Windows x64 host, the Python ranker took
85.2 seconds to rank 4,096 requests after indexing. The publisher's full-text
run took 7.93 seconds including indexing. Each timing includes scoring.
These single observations use different implementations and timing boundaries.
They do not estimate interactive latency or a speedup.

## What this measures

We used the [SkillRet training split](https://huggingface.co/datasets/anonymous-ed-benchmark/SKILLRET/tree/2952a620e1ed7cd7037934d96ac918f44da03e1e/data).
The corpus contains 10,123 skills. The 63,259 training queries have 127,190
binary relevance assignments. We used no official test files. The query
groups are disjoint between rounds, but the skill pool is shared.

The results concern retrieval in this external corpus. They do not measure
the accuracy of choosing among the collection's 673 skills, task completion,
or the effect of adding instructions to any model. The evaluation assumes
there is at least one relevant skill. It cannot measure when to decline a
recommendation. No model generated answers in this comparison.

### Development sequence

1. Group queries by `original_id`. Keep the lowest SHA-256 of the UTF-8
   query ID within each group. Sort the 55,402 groups by SHA-256 of
   `skill-discovery-v1/` followed by their original ID. No identical query
   text crossed groups.
2. Use the first 512 groups for a pilot. Requiring every word produced
   512 empty results. Exact lookup remains useful for IDs and known names.
   Simple BM25 with a repeated title scored 0.35983 nDCG@5. Removing common
   function words, reducing repeated query weights and indexing each title
   once scored 0.49784. Adding adjacent term pairs alone gave 0.49746.
   Scoring full text alone gave 0.64817. Combining both fields gave 0.68350.
   The pilot also includes both publisher baselines.
3. Freeze the combined ranker before evaluating groups 512 through 4,607.
   Keep the same input fields, corpus and selection rule. The adoption
   criterion required higher nDCG@5 and recall@5 than both the exact and
   metadata baselines. The full-text comparison is an additional control.

The [ranker](../../../../tools/_package_ranking.py) scores the summary
and full instructions separately with BM25 length normalization. The summary
also counts distinct adjacent term pairs. Query terms have logarithmic
frequency weights. The two scores add. Ties use ascending skill IDs.
[SkillRouter](https://arxiv.org/abs/2603.22455) motivated testing the additional
information in skill bodies. We did not run its trained model.

## Reproduce the comparison

Run the following from the repository root under the Python environment in
the [development guide](../../../../docs/development.md). On Windows, replace
`python` with `.\dev.ps1 python` if needed.

```sh
python artifacts/research/2026-12-14/skillret-discovery/verify.py
```

This checks all 15 metrics per method, paired results and distinct query
identities in the [pilot](pilot.json) and [second round](transfer.json).
The [pilot rows](pilot.tsv) and [second-round rows](transfer.tsv) contain a
truncated SHA-256 of each query ID, the number of relevant skills and one
binary hit mask per method. Bit zero denotes rank one. The masks cover the
first 15 positions. They cannot establish how the original rankings were
produced. The digests of the raw top-20 results identify local run files.

To recompute the task ranker's hits, obtain only `skills/train.jsonl`,
`queries/train.jsonl` and `qrels/train.jsonl` from the linked revision.
Preserve those paths under one directory. Append `--data <directory>` to
the command. It verifies all three hashes and the exact implementation,
then compares the relevance count and hit mask for each second-round query.
A matching mask need not imply identical ordering of irrelevant documents.

For the comparison methods, use the [publisher evaluator](https://github.com/skillretbenchmark/SKILLRET/blob/9830c5d639147145494868a0a67b69210e213a10/skillret/eval.py)
and its [dependency lock](https://github.com/skillretbenchmark/SKILLRET/blob/9830c5d639147145494868a0a67b69210e213a10/uv.lock).
We ran the unchanged text builder, embedding-text helper, `eval_bm25` and
`trec_eval` function definitions with local inputs. The loaders supply the
training corpus, selected query IDs and text, and corresponding published
relevance labels. We captured the in-memory results instead of importing
the publisher's GPU stack. The metadata control clears the body field after
loading. The full-text control retains the body and uses the description
for missing bodies. Both use the publisher's English tokenization and retain
positive scores up to rank 20. The exact control uses the previous
[lookup](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/714a11fcdd8c5987bc2e7ebcab96b7b49ab9438e/tools/_package_search.py)
with the source name as the installed name, empty category and repository,
and no overlay. An inverted index eliminates impossible candidates before
calling the original matcher.

The run used Python 3.13.18, bm25s 0.3.3, NumPy 2.4.3, SciPy 1.17.1 and
pytrec-eval-terrier 0.5.10. The scorer passed known positive, partial and
empty-result controls. Empty results stayed in the denominator.
[SkillRet paper](https://arxiv.org/abs/2605.05726) · [Study inputs and checks](review.json)
