# Can we test request order in shorter windows?

**A balanced schedule fits 16 windows of eight requests each.** Summing
the [original elapsed times](../muse-library-results/measurements.json)
gives 6.32 to 10.96 minutes per window and 139.71 minutes overall. This
excludes readiness checks, service contention and pauses. The estimate
reuses historical times for identical requests, so it cannot measure
a timing effect of changing the order.

The [interrupted repeat](../library-order-interruption/README.md)
remains closed. This rehearsal sends no requests, uses no interrupted
responses and adds no independent tasks or grades.

## Reproduce the schedule

From the repository root, run

```sh
python artifacts/research/2026-12-28/library-block-design/verify.py --check
```

Omit `--check` to print the reconstructed [schedule](schedule.json).
Each number is a one-based request position in the original 64-request
plan. The public replay uses the original plan digest and positions for
assignment. It checks the original measurement digest before reading
condition labels and times. It needs no prompts, response text or model.

## Why these windows?

All six changed verdicts in the [original comparison](../muse-library-results/README.md)
occurred when the guide went first. Different tasks were in each order.
This design runs **every** existing task in both orders, including ties.

1. Divide the 32 tasks by original library group and leading condition.
   Within each of the four sets, sort by SHA-256 of the compact JSON
   array containing the original plan digest and zero-based task index.
2. Take one task from each set per block. Start with set order 0, 1, 3, 2
   where set numbers are the original task index modulo four. Add the
   zero-based block number to each set number, wrapping at four.
3. In the first window keep the original pair order. In the next window
   keep the task sequence and swap the two conditions within every pair.

Across the eight first windows, each combination occupies each task
position twice. Every ordered pair of different combinations occurs
twice at adjacent task positions within a window. The same holds for
the eight second windows. This applies the [first-order balance principle](https://online.stat.psu.edu/stat509/Lesson12)
to task types. It does not control transitions across windows, estimate
server memory or remove time effects. Each task remains one observation.

## Before collecting anything

A separate execution protocol must fix the schedule, model identity,
guide bytes, grader, order and period contrasts, interruption rules and
decision criteria before the first request. Rebuild and compare all
request bytes. Require fresh readiness and response identities per
window. Record any cache observations, incomplete windows and failures.
Never replace a missing observation with an earlier answer. Verify
shared capacity at every window and defer if busy. Keep the 32 tasks
excluded from confirmation.
