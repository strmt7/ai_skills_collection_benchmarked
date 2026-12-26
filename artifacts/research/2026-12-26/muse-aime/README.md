# AIME 2025 · Muse with and without a reasoning guide

**Higher exact match, unresolved reasoning benefit.** On all nine
problems where only the guided reply passed, the last run of digits
in the rejected baseline reply already matched the answer key. Formatting
is a plausible explanation for the entire increase. A matching number
in a longer response does not itself establish a correct solution.

All 30 problems in the [published test split](https://huggingface.co/datasets/math-ai/aime25/tree/563bb8404243c5f09de6ec262f2db674fe5bce9b)
were presented twice, once in each condition. The [plan commit](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/da8f702192df100bb447a6a6583db2f1e75d3e7a)
preceded collection. The [guide](../../../../benchmarks/agent-effectiveness/development/muse-reasoning-v1/check-a-derived-answer/SKILL.md) was unchanged
from the earlier reasoning study. No problems were selected or excluded
on the basis of either answer.

| Exact match | Without skills | With a skill | Change (pp) |
|---|---:|---:|---:|
| All problems | 10/30 (33.33%) | 17/30 (56.67%) | +23.33 |

| Both passed | Only with the guide | Only without it | Both failed |
|---:|---:|---:|---:|
| 8 | 9 | 2 | 11 |

The change is seven divided by 30, calculated before rounding the two
percentages. Neither of the two truncated baseline replies contributed a
guided win. Both conditions failed those problems.

## What changed in the replies?

After scoring, we checked the format of the delivered text. Guided
answers more often contained just a number. The harness recognizes
some mathematical notation, but it does not simply accept the last
number in arbitrary prose.

| Exploratory observation | Without skills | With a skill |
|---|---:|---:|
| Only ASCII digits after trimming whitespace | 7/30 | 18/30 |
| Rejected replies whose last digit sequence matched the key | 12/20 | 1/13 |

The second check compares the final match of `[0-9]+` with the decimal
answer key. It ignores meaning, signs and mathematical context. A number
may describe an intermediate result or a rejected answer. No extra
credit was awarded. This diagnostic was added **after** the primary
result was known. For an independent follow-up, use a fresh publisher
split with the same explicit answer-format instruction in both arms.

### Does order explain the difference?

| Condition presented first | Both passed | Guide only | Baseline only | Both failed |
|---|---:|---:|---:|---:|
| Without skills | 3 | 4 | 1 | 7 |
| With a skill | 5 | 5 | 1 | 4 |

The observed difference was positive in both order groups. Each group
contains different problems. Alternation does not establish that order
or cache reuse had no effect.

## Cost and completion

| Condition | Input tokens | Generated tokens | Mean seconds per request | Truncated |
|---|---:|---:|---:|---:|
| Without skills | 9,275 | 87,854 | 41.0 | 2 |
| With a skill | 14,435 | 80,369 | 38.2 | 0 |

Total token usage changed from 97,129 to 94,804 (-2.39%).
Timing includes shared-host effects. Generation includes reasoning. All
truncated responses were scored as delivered.

## Interpretation

Both conditions used one fresh chat request per problem and the same
4,096-token cap. The [EleutherAI harness configuration](https://github.com/EleutherAI/lm-evaluation-harness/blob/65a25f43a712bceced763bcb2a1e31e16936253f/lm_eval/tasks/aime/aime25.yaml)
uses a 32,768-token limit, stop strings and greedy generation. These
local scores are specific to the shared Muse profile and budget. They
cannot establish repeatability, leaderboard equivalence or unseen-task
performance. Each net change moves this result by 3.33 points.

## Verification

The [EleutherAI scorer](https://github.com/EleutherAI/lm-evaluation-harness/blob/65a25f43a712bceced763bcb2a1e31e16936253f/lm_eval/tasks/aime/utils.py) was applied to the
delivered text. Rescoring the same private responses in reverse order
reproduced every grade without making new model requests. The preregistered
controller and the current controller produced byte-identical summaries.
The [public grades](grades.json) preserve the file order and truncation
flags. Each pair starts in the opposite condition from the previous
one, beginning without the guide. The [review](review.json) records
the plan and export digests. See the [complete protocol](../../../../docs/muse-benchmarks.md#aime-2025-protocol)
and [request audit](../muse-isolation/README.md) for reproduction limits.
To reproduce the extra format flags with private run files, add
`--format-diagnostics` to the protocol's `summarize` command.

```powershell
python tools/muse_scorecard.py --all-studies --check --json
```
