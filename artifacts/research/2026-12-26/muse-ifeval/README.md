# Can a writing guide help Muse meet multiple instructions?

**IFEval development sample · 26 December 2026**

The same Muse deployment answered each of 12 prompts twice, once without
skills and once with the [writing guide](../../../../benchmarks/agent-effectiveness/development/muse-ifeval-v1/deliver-to-spec/SKILL.md).
Every prompt contained three independently checkable instructions.

| Strict measure | Without skills | With a skill | Change (pp) |
|---|---:|---:|---:|
| All requirements met | 10/12 (83.33%) | 9/12 (75.00%) | -8.33 |
| Individual requirements met | 34/36 (94.44%) | 33/36 (91.67%) | -2.78 |

The guide produced no wins, one loss and 11 ties.
The prompt is the primary unit. Requirements within a prompt are related.
A format pass cannot establish the truth or usefulness of an answer.

## Resource use

| Condition | Input tokens | Generated tokens | Mean seconds per request | Truncated |
|---|---:|---:|---:|---:|
| Without skills | 2,524 | 35,550 | 44.0 | 0 |
| With a skill | 4,216 | 34,096 | 44.4 | 1 |

All 24 requests contributed one grade each. A reverse-order replay of
the original scorer reproduced all 72 individual judgments. Total token
usage increased from 38,074 to 38,312 (+0.63%). Timing includes
shared-machine effects.

## Interpretation

The only changed outcome was a guided response that reached the token
limit and missed a paragraph-opening requirement. The submitted text
was scored unchanged. This does not isolate truncation as the cause.
Both conditions missed the same letter count on one other prompt and
the same forbidden-word check on another.

Before trying the guide again, investigate how to leave room for all
requested sections on unrelated writing tasks. Keep the current sample
for diagnosis only. A single discordant pair provides too little evidence
to infer a reliable benefit or harm.

Treat this as a diagnostic sample. Selection favored simultaneous
requirements and excluded probabilistic language checks. It is not the
541-prompt benchmark, a test of automatic activation or an independent
confirmation of broader capability. Keep this guide experimental.

## Reproduction

The [protocol](../../../../docs/muse-benchmarks.md#ifeval-protocol)
documents selection, scorer and environment. The [public grades](grades.json)
list three booleans per response in assignment order. The first pair
starts without guidance. The starting condition then alternates. A response
passes the prompt only if all three checks pass. The [review](review.json)
records source digests and qualification evidence. Model text stays private.

Recheck the public arithmetic and controller tests with

```powershell
python -m pytest -n 0 -q tests/test_muse_ifeval.py
```
