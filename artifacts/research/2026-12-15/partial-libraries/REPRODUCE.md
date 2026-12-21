# Can search tell when a skill is missing?

**Keep the current ranking.** A stricter rule removed suggestions on only
49 of 1,024 requests with no labeled match. It also lost six useful results.
The [criteria](protocol.md) required at least 20 percentage points of
improvement in each round and limits on lost results.

For each training request we built two 35-skill libraries. The first
contained one labeled match. In the second, an unrelated entry under the
benchmark labels took its place. Half the pairs drew distractors from the
same major category. Search saw one library at a time.

| Round | Libraries per condition | Hits in first three, current | Hits in first three, stricter | Empty when absent, current | Empty when absent, stricter |
| --- | ---: | ---: | ---: | ---: | ---: |
| Development | 512 | 425 | 423 | 0 | 27 |
| Replication | 512 | 413 | 409 | 0 | 22 |

Only 21 and 19 pairs respectively both kept a relevant suggestion when
present and returned nothing when absent under the stricter rule. Both
rounds failed before considering short prompts. The rule was never enabled.
These are derived training diagnostics on [SkillRet](https://huggingface.co/datasets/anonymous-ed-benchmark/SKILLRET).
The synthetic requests were used in earlier retrieval studies. Benchmark
labels may omit alternatives a person would accept. This study measures
neither model task completion nor the prevalence of missing skills.

## Inspect or replay

From the checkout root, recompute the [metrics](results.json) with Python
3.11 or newer. The first 512 rows of [outcomes.tsv](outcomes.tsv) are
development. The other 512 are replication. Each row gives the request
digest prefix, the one-based match position (zero if missed), and the list
length and retention mask for each condition. Bit zero denotes rank one.

```sh
python -I -B artifacts/research/2026-12-15/partial-libraries/verify.py
```

For a full replay use only the [three pinned training files](https://huggingface.co/datasets/anonymous-ed-benchmark/SKILLRET/tree/2952a620e1ed7cd7037934d96ac918f44da03e1e/data).
Replace DATA with the parent of `queries/train.jsonl`, `skills/train.jsonl`
and `qrels/train.jsonl`. Use a new private destination for RUN.

```sh
python -I -B artifacts/research/2026-12-15/partial-libraries/experiment.py --data DATA --output RUN
python -I -B artifacts/research/2026-12-15/partial-libraries/verify.py --run RUN
```

The first command checks source digests and writes unscored predictions
and separate labels. It orders distractors by the SHA-256 digest of the
request digest, a slash and the skill ID. The second command checks the
frozen prediction and target digests before recomputing each outcome.
The [earlier study](../body-pair-ranking/REPRODUCE.md) supplies the frozen
request order. No official test files, accounts or model calls are needed.
