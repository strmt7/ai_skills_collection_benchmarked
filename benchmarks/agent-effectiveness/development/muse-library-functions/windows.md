# Does the BigCodeBench gain survive a change in request order?

This is a new development comparison on the same 32 tasks. It follows
the [earlier observation](../../../../artifacts/research/2026-12-28/muse-library-results/README.md)
that every changed verdict occurred in one order. The
[interrupted comparison](../../../../artifacts/research/2026-12-28/library-order-interruption/README.md)
stays closed. Neither earlier run contributes grades. The new comparison
adds zero independent tasks and makes no release decision.

## Fix the inputs before collection

Keep the [original population, guide, model settings and evaluator](README.md).
Reconstruct the original plan, all 64 single-message request bodies and
the deployed guide from the frozen source. Compare them with an independent
reconstruction. Check the original positive and negative grading controls
for every task. Use only the [published schedule](../../../../artifacts/research/2026-12-28/library-block-design/README.md).
Record the complete study digest and the source revision before collection.

Collect 16 windows in numeric order. Each successive pair of windows
uses four tasks, one from each combination of library group and original
leading condition. The odd window keeps each original request pair in
order. The even window swaps its two requests. All tasks appear in
both periods, including previous ties.

## Collect once

Use the approved on-demand profile and its capacity checks. Defer before
starting a window if the host is busy or lacks reload headroom. Send
requests serially with a fresh run ID and readiness control per window.
Check each body against its plan before sending it. Keep each attempt,
response and metadata record. Never supply chat history or a session
handle. Record cache usage. Distinct responses cannot prove server memory
was reset.

Pauses between complete windows are allowed. Validate the complete prefix
before resuming. Never retry a sent request or replace missing evidence.
A failed control, resource interruption within a window, invalid record,
reused response, overlap in time or deployment change stops collection.
Keep the failed attempt and report the comparison incomplete. No partial
score or selective recovery is permitted.

## Score only complete evidence

Require the original and interrupted histories, 16 new control records
and 128 new task responses. Recheck chronology, unique identities, plan
membership, usage, memory and request bytes before any grading. Evaluate
the original final text unchanged with the pinned isolated grader.
Retain truncations and timeouts. Only a native pass counts as a success.
An infrastructure failure or missing grade leaves the study unscored.
Verify every native record and the complete grade index again before
computing results.

Report the two 16-task library groups separately. For each period and
each leading condition, show pass counts, percentages, guided wins,
losses and ties. Count answer status changes per condition and paired
transitions between periods. For each task compute guided success minus
unguided success in each order. Average those two differences for the
mean effect. Subtract the unguided-first difference from the guided-first
difference for the order contrast. Average across tasks and express both
in percentage points. The denominator remains 16 tasks per group.

Only positive net gains in both orders in both groups warrant considering
a new, independently registered validation sample. A tie or loss in any
cell fails that screen. Report all four cells regardless of the result.
Order, time, cache effects and sampling variation can interact. This
comparison cannot establish causation, equivalence or general improvement.
