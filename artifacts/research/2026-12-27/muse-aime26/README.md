# Does the guide help when both prompts specify the answer format?

**Muse tied at 16/30 exact matches in each condition.** Each condition
solved two problems that the other missed. This result gives no reason
to enable the guide by default.

We tested all 30 [MathArena AIME 2026 problems](https://huggingface.co/datasets/MathArena/aime_2026/tree/d61f486805306e6e6b5913504c07763a99e1b112)
with one answer per condition under [local settings](../../../../docs/muse-aime-2026.md).
The same Muse deployment received the same explicit integer-only instruction
both times. The only change to each user message was the [reasoning guide](../../../../benchmarks/agent-effectiveness/development/muse-reasoning-v1/check-a-derived-answer/SKILL.md)
and a separator. Each pair used two separate requests.

| Measure | Without skills | With the guide | Change (pp) |
|---|---:|---:|---:|
| Publisher exact match, primary | 16/30 (53.33%) | 16/30 (53.33%) | 0.00 |
| Literal decimal key | 16/30 (53.33%) | 16/30 (53.33%) | 0.00 |
| Requested format | 27/30 (90.00%) | 28/30 (93.33%) | +3.33 |

| First request | Both correct | Guide only | Baseline only | Neither |
|---|---:|---:|---:|---:|
| Without skills | 5 | 1 | 1 | 8 |
| With the guide | 9 | 1 | 1 | 4 |
| All pairs | 14 | 2 | 2 | 12 |

The [preregistered comparison](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/2f6d7ba8eb4a9993590ad038534c88490c477cdc/docs/muse-aime-2026.md)
required at least three net wins and a two-sided p-value below 0.05 to
justify replication. With zero net wins, all 155,117,520 balanced order
assignments were at least as extreme (p = 1). A tie in 30 pairs cannot
establish equivalence. The [2025 study](../../2026-12-26/muse-aime/README.md)
used different questions and instructions. Comparing the years cannot
identify the cause of the earlier increase.

## Run diagnostics

| Condition | Input tokens | Generated tokens | Total tokens | Mean seconds | Truncated |
|---|---:|---:|---:|---:|---:|
| Without skills | 8,379 | 78,114 | 86,493 | 46.0 | 0 |
| With the guide | 13,539 | 80,438 | 93,977 | 45.4 | 1 |

The guide added 172 input tokens per problem. Total token use rose 8.65%.
Neither timing nor token use affects the grade. Both conditions had the
same 4,096-token output budget including reasoning. The truncated reply
counted as delivered and coincided with one baseline-only pass. Timing
includes shared-host effects. This run cannot establish a speed advantage.

## What can be verified?

A host restart interrupted an earlier run. The first two questions may
have been seen before. We [recorded the replacement rule](recovery.md)
before starting again. No earlier answer was read or graded. All scores
come from the complete replacement. One unscored readiness control and
60 assignments each have a single attempt and completion. No intervals
overlapped. The original plan, guide, questions and assignment order held.

The [audit](isolation.json) reconstructed every request with one user
message and no history. No baseline contained the guide. After a switch
to baseline, 20 of 24 requests reported zero cached tokens and four
reported 138. After a switch to guidance, 16 of 24 reported zero, three
reported 30 and five reported 138. The counters do not reveal cached
content. Server-side erasure and prior model exposure remain unknown.
Carryover could affect interpretation.

The [grades](grades.json) preserve chronological outcomes, truncations
and usage totals. Their record digest matches the audit. Public replay
checks the arithmetic and order. Regrading requires the private replies.
The [review](review.json) binds the published files. The dataset lists
[CC BY-NC-SA 4.0](https://huggingface.co/datasets/MathArena/aime_2026/blob/d61f486805306e6e6b5913504c07763a99e1b112/README.md).
This research report includes no problems, answers or model text.
