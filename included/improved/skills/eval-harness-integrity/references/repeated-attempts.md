# Repeated-attempt metrics

When all recorded attempts were scored, let `n` be a task's attempt count and
`c` its success count. A uniformly selected
`k`-subset contains at least one success with probability
`1 - C(n-c, k) / C(n, k)`. It contains only successes with probability
`C(c, k) / C(n, k)`. Require `1 <= k <= n`. Combinations with fewer than
`k` items are zero.

Count agent attempts, which each receive one task outcome. Compute per task
and then average tasks equally unless weights were declared in advance. For
two tasks with 2/2 and 0/8 successes, equal-task pass@1 is 1/2. The pooled
attempt rate is 2/10.

If fewer than `k` attempts exist, report the result as unavailable. If some
attempts are unscored, report the gap. Explicit best- and worst-case
assignments can give bounds when their assumptions fit the protocol.

The formulas describe subsets of the recorded attempts. A prediction about
future runs also needs stable conditions and suitable independent sampling.
Adaptive retry policies require their own analysis. An any-of-k result credits
the existence of a passing output. Practical use also needs a selection
procedure and a budget for all attempts. All-of-k measures consistency under
the stated setup.

## Keep the comparison paired

Use the same repetition IDs across conditions. Report successes gained and
lost separately. Two conditions with equal pass rates can succeed on different
tasks. With three conditions, count when each alone succeeds or fails under
the same retry budget. Do not select the easier baseline after seeing results.

For a fixed set of recorded attempts, you can estimate work through the first
pass by averaging over random orders without replacement. Include the passing
attempt or all k attempts if none passes. Keep usage attached to each attempt.
For unscored slots, assuming success gives a lower work bound and assuming
failure gives an upper bound. This assumes the grader can recognize success
immediately. Measure grader cost and adaptive retries separately.

## Check what drives token differences

Compare all scheduled pairs, including failures and interruptions, then compare
the subset where both passed. Show how many pairs each view contains. A fast
failure can lower the first total, and dropping failed cases can hide a quality
regression in the second. Report results by task before averaging task means.

Count cached input once when the provider includes it in total input.
Subtract it to obtain uncached input. Report output separately. Without a
cache count the split is unknown. A cache hit depends on the execution
environment and prior requests. Reordering attempts need not preserve it.

The optional [paired usage example](../examples/paired_usage.py) accepts
verified records for **one task**. Supply repetition IDs from the original
schedule, including attempts with no score. For example, with three planned
repetitions call `compare(attempts, "default", "improved", [1, 2, 3])`. Repeat
with the reference condition. Each row has `condition`, `repetition`, `status`
and `usage`. Use `task_passed`, `task_failed`, `invalid_scope`, `timed_out` or
`harness_error`. Usage is null or contains nonnegative integer `input_tokens`,
`output_tokens` and optionally `cached_input_tokens`.

### How much could missing results matter?

`pass_count_delta` bounds candidate passes minus baseline passes over
the planned pairs for this task. The bounds coincide when all slots
have binary grades. With one observed gain and a second pair where
the baseline passed and the candidate timed out, the range is zero
to one extra pass over two pairs. The missing candidate can tie or
lose that pair. It cannot win it.

The range assumes each unscored slot could receive either binary grade.
It cannot establish a score or statistical confidence. Preserve the
publisher's policy for timeouts or invalid runs. Record a timeout as a
scored failure only when the protocol actually grades it that way.
Keep its original status in the run record.

### Compare resource use

Positive token deltas mean more tokens for the candidate. Missing pairs block
analysis. Missing usage leaves the affected totals unknown. For a complete
series of at least two pairs, inspect the range of totals after removing
each pair in turn. Deltas of −100, +20 and +30 sum to −50, yet removing the
first pair leaves +50. Keep the original result and report that sensitivity.
A tie is not a reversal. This diagnostic cannot establish statistical
significance or justify excluding an inconvenient observation.

[Original estimator and assumptions](https://arxiv.org/html/2107.03374v2#S2.SS1)
