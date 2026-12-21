# Finding skills on SKILLRET

Across 4,392 synthetic test queries, the collection returned every labeled
skill in the first five results for 58.04% of queries. Full-text BM25 did so
for 38.21%. These figures describe search over the publisher's 6,006 skills.
They do not measure installation, invocation or successful task completion.

| Test metric | Publisher BM25 | Collection |
| --- | ---: | ---: |
| nDCG@5 (primary) | 0.49315 | 0.69053 |
| Recall@5 | 0.53032 | 0.72089 |
| Completeness@5 | 0.38206 | 0.58037 |
| nDCG@10 | 0.51686 | 0.71240 |
| nDCG@15 | 0.52746 | 0.72084 |

The paired nDCG@5 difference was +0.197386 with 1,992 wins, 2,297 ties and
103 losses. The approximate 95% interval [+0.188786, +0.205987] uses a normal
approximation with standard errors clustered by original_id. Each query has
a distinct original_id here. Shared skills and generator effects can still
correlate queries. This interval describes sampling uncertainty under that
independence assumption. It says nothing about transfer to other populations.

## Audit the result

Run `python verify.py` here with Python 3.11 or later. It checks the digest
and recomputes all 30 [reported scores](scores.json) from [rank hits](hits.tsv).
Each row contains SHA-256 digests of the query ID and original ID, the number
of relevant skills, then BM25 and collection hit masks. Bit zero denotes rank
one. The verifier checks arithmetic. Reproducing the hits requires the inputs.

## Reproduce the rankings

1. From the [pinned SKILLRET dataset](https://huggingface.co/datasets/anonymous-ed-benchmark/SKILLRET/tree/2952a620e1ed7cd7037934d96ac918f44da03e1e)
   obtain the three test JSONL files under `data/{queries,skills,qrels}`.
   Preserve these paths in a fresh directory outside the checkout. Place the
   publisher's [eval.py](https://github.com/skillretbenchmark/SKILLRET/blob/9830c5d639147145494868a0a67b69210e213a10/skillret/eval.py)
   at its root. Review the pinned functions before running. The replay loads
   selected definitions after checking the file digest.
2. Use an isolated environment. The reference run used Windows x64, CPython
   3.13.18, bm25s 0.3.3, numpy 2.4.3, scipy 1.17.1, pytrec-eval-terrier
   0.5.10, tqdm 4.67.3 and colorama 0.4.6. Limit BLAS and OpenMP to one
   thread. From the repository root run each command with DIR replaced by
   the external directory.

   ```text
   python artifacts/research/2026-12-18/skillret-test/replay.py collection DIR
   python artifacts/research/2026-12-18/skillret-test/replay.py bm25 DIR
   python artifacts/research/2026-12-18/skillret-test/replay.py grade DIR
   ```

3. Compare the resulting scores.json and hits.tsv with this directory.
   Retain predictions privately. Different numeric libraries can change
   floating-point score bytes or cutoff ties. Investigate any differences.

## Interpretation

Both methods see the same name, description and full Markdown fields with
the publisher's empty-body fallback. Only ID and query text enter the request
stream. The fixed TaskIndex order is preserved via decreasing integer scores.
The publisher's BM25 function retains positive scores, with equal scores
ordered by descending document ID during grading. We save up to 20 results
before reading relevance judgments. All 7,187 binary positives agree with
the supplied query labels. Unlabeled alternatives receive no credit.

The [protocol](protocol.md) was fixed locally before prediction. This was
an internal replay of public data, without a blind leaderboard submission or
a public preregistration. The ranker had previously been studied on training
data. Keep this split out of tuning and use fresh independent tasks for new
claims. No coding agent ran in this comparison.
