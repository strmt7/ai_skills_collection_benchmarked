# Can a shorter guide help Muse finish a writing task?

**IFEval follow-up · 26 December 2026**

Muse answered all 28 remaining eligible prompts from the [published
dataset](https://github.com/google-research/google-research/tree/b58316bfe718ba898b4a6f332624186b17140061/instruction_following_eval).
The [experimental writing guide](../../../../benchmarks/agent-effectiveness/development/muse-ifeval-v2/budgeted-writing/SKILL.md)
asks the writer to plan briefly, protect space for the whole answer
and check the final wording. Only the guided request included it.

| Strict measure | Without skills | With a skill | Change (pp) |
|---|---:|---:|---:|
| All requirements met | 23/28 (82.14%) | 23/28 (82.14%) | +0.00 |
| Individual requirements met | 77/84 (91.67%) | 77/84 (91.67%) | +0.00 |

| Both passed | Only with the guide | Only without it | Both failed |
|---:|---:|---:|---:|
| 22 | 1 | 1 | 4 |

The primary score counts prompts that satisfied every instruction.
Three checks on the same prompt are related. They measure compliance
with the tested constraints. Factual accuracy and usefulness remain ungraded.

## Resource use

| Condition | Input tokens | Generated tokens | Mean seconds per request | Truncated |
|---|---:|---:|---:|---:|
| Without skills | 5,575 | 80,297 | 41.1 | 2 |
| With a skill | 9,131 | 71,436 | 35.1 | 1 |

Total token usage changed from 85,872 to 80,567 (-6.18%).
Both conditions used the same 4,096-token limit including reasoning.
Every delivered answer counts, including truncations. Timing includes
shared-machine effects.

## Interpretation

The guide changed two outcomes and left the pass rate unchanged. On the
win, only the unguided reply reached the token cap. Neither reply on the
loss reached it. Both replies reached it on one other prompt. The run
cannot isolate the cause of these changes. Shorter generation outweighed
the extra input tokens in this run. Repeated trials would be needed to
establish a dependable saving.

The [pilot](../muse-ifeval/README.md) used different prompts and another
guide. Compare conditions within this study only. Selection favored
multiple requirements and excluded language detection. This sample
cannot establish repeatability or performance on all 541 prompts.

## Verification

The [protocol](../../../../docs/muse-benchmarks.md#ifeval-protocol)
fixes the guide and the task order. Each pair starts in the opposite
condition from the previous one, beginning without the guide.
Google’s strict scorer checked the original prompts in both arms.
Independent replay in reverse order reproduced all 168 judgments.

The [public grades](grades.json) preserve instruction checks and
truncation flags in assignment order. The [review](review.json)
binds the private plan digest and public export. Run the following
command to verify the public arithmetic. Model text stays private.

```powershell
python -m pytest -n 0 -q tests/test_muse_ifeval.py tests/test_muse_scorecard.py
```
