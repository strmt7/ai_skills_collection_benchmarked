# Does the installed Python guide help in both request orders?

This is a repeatability diagnostic for Muse. It reuses 24 **development**
tasks and the original installed guide. It cannot confirm transfer, promote
a guide, measure discovery or add any independent tasks to a release claim.
The [original comparison](../../../../artifacts/research/2026-12-27/muse-python-transfer/README.md)
had one net additional pass. None of its answers count in this study.

## Before collection

1. Reproduce the [offline rehearsal](../../../../artifacts/research/2026-12-28/muse-request-order/README.md).
   Use the pinned installation, approved deployment, exact original prompts,
   settings, publisher archives, grader image, extraction and resource limits.
   Qualify both native graders on separate controls. Freeze all six blocks
   together and retain the study digest before requesting any answers.
2. Run blocks 01 through 06 in order, one at a time. Start only with
   enough shared capacity for an uninterrupted block. Wait between
   blocks when necessary. Use the approved on-demand procedure. Recheck
   service identity and capacity before sending. Stop at 90% physical
   memory use. Leave the shared service unchanged.
3. Give each block a unique run ID and its own unscored readiness control
   at position 000. Send the 16 frozen requests serially. Each starts
   with a fresh, single user message. Never pass a conversation handle,
   earlier answer, tool output, grader data or private context. Only the
   guided condition receives the installed guide. Keep cache counters.
   These checks cannot establish that the service cleared its internal state.
4. Save the original attempt, metadata and response for each position.
   Keep the same deployment revision throughout. Never retry a missing
   answer, replace a block or mix studies. Preserve any interruption
   and withhold the comparison. A truncated answer is still an answer.
   Require all 102 distinct completions, including six readiness controls,
   before grading. No interim scoring or early stopping based on results.

## Analysis fixed before inference

Each block contains four tasks in the [recorded order](../../../../artifacts/research/2026-12-28/muse-request-order/review.json).
Positions 1–8 form the first period. Positions 9–16 repeat the same tasks
in the same sequence with the leading condition swapped for each pair.
Never use the old responses as one period. Compare the records against
the original study and all earlier blocks to exclude reused identities.

The primary outcome requires passing both base and additional publisher
tests after the original extraction step. Report raw results and base-only
results separately. Keep every failure. An invalid or missing grade
invalidates the comparison. Use the [EvalPlus methodology](https://arxiv.org/abs/2305.01210)
for functional correctness. Keep uncertainty about task sampling distinct
from variation on repeated inputs, as discussed in
[Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640).

For each dataset and metric, report without-guide and guided rates by
leading condition and by period. Each view has the same 12 tasks. Wins
favor the guide. Compute the mean paired change by averaging the two
guided-minus-unguided differences within each task, then averaging the
12 task means. Report the guided-first minus unguided-first difference
in paired changes separately. Count changes of pass status for each
condition between periods. Report token usage and truncations separately.

Do not pool datasets, count repeats as additional tasks, pick the better
order, infer a causal order effect or claim significance. The sequence
is deterministic. Time, memory, sampling, cache state and other users
can affect outcomes. Any change to the protocol requires a new study.
