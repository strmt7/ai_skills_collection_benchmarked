# Does a Python guide help Muse use libraries?

**Advance the frozen guide to independent validation.** Muse passed
four more tasks with the guide in this filtered development sample.
Only six of 32 pairs differed. One regressed. This result cannot
establish a general gain or justify enabling the guide by default.

![Paired pass rates and counts](comparison.svg)

| Library metadata | Without guide | With guide | Change in points | Wins | Losses | Ties | Unresolved |
|---|---:|---:|---:|---:|---:|---:|---:|
| NumPy or pandas | 8/16 (50.00%) | 11/16 (68.75%) | +18.75 | 3 | 0 | 13 | 0 |
| Other libraries | 13/16 (81.25%) | 14/16 (87.50%) | +6.25 | 2 | 1 | 13 | 0 |

A win means only the guided module passed. Twenty pairs passed in both
conditions and six failed in both. The [advance rule](../../../../benchmarks/agent-effectiveness/development/muse-library-functions/README.md)
required complete pairs, no group loss and at least two net additional
passes. This rule selects a candidate for another study. All 32 tasks
remain excluded from confirmation.

## Does request order matter?

**All six differences occurred when the guide came first.** This is an
exploratory breakdown made after scoring. It does not change the primary
result or the advance rule.

| First request | Group | Without guide | With guide | Wins | Losses | Ties |
|---|---|---:|---:|---:|---:|---:|
| Without guide | NumPy or pandas | 5/8 | 5/8 | 0 | 0 | 8 |
| Without guide | Other libraries | 7/8 | 7/8 | 0 | 0 | 8 |
| With guide | NumPy or pandas | 3/8 | 6/8 | 3 | 0 | 5 |
| With guide | Other libraries | 6/8 | 7/8 | 2 | 1 | 5 |

Each task ran in just one order. Different tasks, sampling variability
and effects of request order could all contribute. The data cannot
separate them. In a separate development check, repeat the same tasks
in both orders with independent requests. Treat each task as one unit
of analysis. Freeze the order analysis before independent validation.

## How much independent testing is feasible?

The [publisher inventory](../publisher-population/README.md) lists 1,106
unshared BigCodeBench prompts after exact exclusions. Only **152** also
match this study's scope. To reproduce the bound, read the publisher ID,
Complete prompt and library list from the pinned file. Apply the
[selection filter](../../../../tools/_bigcodebench.py) before ranking
or truncating the groups. There are 114 NumPy or pandas candidates and
70 others. Exclude all 16 development assignments per group and both
copies of any duplicated prompt. Neither duplicate was in scope.
That leaves at most 98 and 54 candidates. Related tasks, prior exposure
and grading failures may reduce both counts.

An equally sized sample from each group could therefore use at most
108 tasks. Under the [illustrative assumptions](../../../../docs/muse-benchmarks.md#how-much-confirmation-is-enough)
of 15% wins and 5% losses, the planning tool gives a 58.16% chance of
clearing both decision rules at 108 tasks. This calculation assumes
independent tasks with the same probabilities. It is not a forecast.
Do not expand the filter after inspecting outcomes. If more independent
evidence is necessary, register a separate publisher population.

## What changed between requests?

We supplied the [same installed guide](../../2026-12-27/muse-python-transfer/controls.json)
used in the earlier EvalPlus comparison. It added 464 prompt tokens per
pair. The newer package revision and automatic guide selection remain
untested here. Both arms used the same Muse deployment, original
BigCodeBench Complete prompts and settings. Each group started eight
pairs with guidance and eight without. Each request had a separate
message history, no tools, no test feedback and one attempt.

After a condition change, 22 of 23 unguided requests and 17 of 24
guided requests reported zero cached tokens. The rest reported 138,
also observed on the readiness request. Request checks exclude prior
answers from the submitted messages. They cannot verify a server reset,
rule out other server state or establish absence of training overlap.

| Group | Generated tokens without / with | Request seconds without / with |
|---|---:|---:|
| NumPy or pandas | 44,107 / 47,307 | 1,009.255 / 1,139.628 |
| Other libraries | 41,955 / 47,294 | 904.292 / 1,138.001 |

Both groups took longer with the guide. Elapsed times include local
serving overhead and may vary with host load. No answer was truncated.

## What can be verified?

The [grader controls and replay procedure](../muse-library-functions/README.md)
cover all 32 references and 32 empty modules. Each submitted module
ran unchanged in its own offline container with the publisher evaluator.
Replay of the recorded grades reproduced the original report exactly.

Run `python tools/muse_scorecard.py --library-functions --check --json`
from the repository root to verify the [measurements](measurements.json)
against the [review](review.json), recompute paired outcomes and compare
the chart. This public check does not run submissions. Independent
verification of individual grades requires the private run records.
Keep this comparison separate from [EvalPlus diagnostics](../paired-python-cases/README.md).
