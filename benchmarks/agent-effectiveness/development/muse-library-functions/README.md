# Does the installed Python guide transfer to library tasks?

Use one local Muse deployment with and without the unchanged
[installed guide](../../../../artifacts/research/2026-12-27/muse-python-transfer/controls.json).
Keep the entrypoint and linked instructions identical to the previous
study. Test direct delivery only. The package, both conditions, budgets
and task filter are fixed before drawing individual assignments.

## Population and order

Use [BigCodeBench Full](https://huggingface.co/datasets/bigcode/bigcodebench/tree/b74c0d0bf70d2c0bc459be537895cca163007f1a),
split `v0.1.4`, in the Complete format. Use the original prompt, including
imports and examples. Keep offline, in-memory tasks within the declared
library set. Apply the same sequence-word filter as in the two EvalPlus
samples, plus the fixed scope exclusions. This creates a development
population. It cannot reproduce a full-suite or Hard score.

Separate tasks with NumPy or pandas in their library metadata from
those without. Rank each set by the SHA-256 of UTF-8
`python-libraries-v1/` followed by the publisher ID. Take the first 16
from each. Alternate between the two groups, starting with the NumPy
or pandas group. Alternate which condition goes first within each
group, starting without guidance for the first group and with guidance
for the second. Reject overlap with earlier development inputs.
Keep all 32 IDs even if a control or model answer fails. Do not select
or replace tasks using the reference, tests, model outputs or scores.

## Admission

Before requesting answers, run the publisher reference and a deliberately
empty module against the unchanged tests for every selected task in
separate offline containers. Require the reference to pass and the empty
module to fail. Check the original test inventory. Record failures and
retain the entire assignment. Requalify all tasks after an environment
change. Do not edit the evaluator, task or its tests. Any unresolved
control blocks inference for this comparison.

## Comparison

Use the previous code-only module instruction. Send one fresh user
message per condition and task. Alternate the order above. Use the
same Muse profile, xhigh reasoning and 4,096 output tokens. No tools,
test feedback, session history or retries. Run a separate readiness
control. Record cache diagnostics and verify all 64 replies before
scoring. Do not infer server-side erasure from separate requests.

Use the publisher's local `untrusted_check` on each complete module
as returned. Disable calibration and code extraction in both conditions.
Keep truncated answers. Count failed solutions against their condition.
Treat infrastructure failures as unresolved. Report pass percentages,
wins, losses, ties and unresolved pairs for each group separately.
Tokens and duration are diagnostics.

Advance to independent validation only with all pairs resolved, no
net loss in either group and at least two net additional passes
across the 32 tasks. This development screen makes no claim of
statistical significance. None of these tasks count toward confirmation.
