# Does the result persist when requests change order?

Repeat all 32 [BigCodeBench development tasks](README.md) once. This
diagnostic was designed after observing the [original results](../../../../artifacts/research/2026-12-28/muse-library-results/README.md).
It does not change their advancement rule. It contributes no independent
tasks, confirmation credit or additional opportunities to pass.

## Fixed inputs

Keep the original task sequence, deployed Muse profile, installed guide,
settings, evaluator and all 64 request bodies. Swap the two requests
within each adjacent pair. The first request of every pair must be the
second request in its original pair, byte for byte. Keep all tasks,
including ties. Freeze the repeat plan before the readiness request.

Use separate single-message requests, a new run identity, a new readiness
control and new response IDs. Complete the original run before starting
the repeat. Keep the shared service unchanged. Log cache observations,
check for reused responses and preserve any interruptions. Independent
request bodies cannot establish erasure of server memory.

## Analysis fixed before the repeat

Use the original pass criterion. Include failures, timeouts and truncated
solutions. Incomplete evidence blocks the comparison. No retries, best
of two, guide edits or selective reruns. Report each 16-task library
group separately.

1. Report passes by condition and paired wins, losses and ties for
   each run and each first condition. The two order groups now cover
   the same tasks. Each contains one pair per task.
2. Count the transitions between both passing, both failing, only the
   guide passing and only the baseline passing from original to repeat.
   Report how often each condition changed its pass status.
3. For each task, subtract baseline success from guided success in
   each run. Report the mean of the two differences per task, then
   average across tasks. Also report the guided-first difference minus
   the unguided-first difference, averaged across the same tasks. Express
   both in percentage points. Keep the task count at 16 per group.

If either order has a nonpositive net gain in a group, report that the
gain did not persist across orders in that group. Positive changes in
both orders warrant further study only. The order also changes across
runs for each task. Sampling variation, shared service state and time
can affect the results. Do not infer causation or declare equivalence.
