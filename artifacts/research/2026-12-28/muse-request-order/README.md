# Does it matter which answer comes first?

The [request order table](../../../../docs/muse-order.md) separates
196 paired development results into 14 task groups. Within a group,
each task contributes to only one order. The table describes the
scheduled order. It cannot tell us what would have happened had the
same task run in the other order.

- In the [BigCodeBench sample](../muse-library-results/README.md),
  the guided request came first in all six pairs whose verdicts differed.
  On the [Python transfer sample](../../2026-12-27/muse-python-transfer/README.md),
  the only difference favored the guide when it came second.
- On AIME 2026 both conditions passed 6 of 15 in one order group and 10
  of 15 in the other. The difference between groups was larger than the
  difference between conditions within either group.
- The [interrupted repeat](../library-order-interruption/README.md)
  remains closed. No result or timing below uses its responses.

## Rehearsing a shorter experiment

We rebuilt the 48 original Python transfer requests without sending
them. The [recorded schedule](review.json) refers to their one-based
positions. It reuses 24 development tasks, contributes zero independent
tasks and does not change any original score.

1. Divide the tasks by dataset and original first condition. Within
   each of the four sets, sort by the SHA-256 of the compact JSON array
   containing the pinned plan digest and zero-based task position.
   Take one from each set per block.
2. Run through the four tasks twice in the same sequence. In the first
   period keep the original order within each pair. In the second swap
   only the two requests for that task. Each condition appears once per
   task per period.
3. Alternate datasets within each period. Rotate the starting task in
   successive two-block groups. Within each group, swap both dataset and
   leading condition at each position. Across six blocks each of the 16
   request positions has three assignments per condition and three per
   dataset. The first design omitted this position check. Rotating the
   sequence changed neither the tasks in each block nor their durations.

Adding the earlier elapsed times in the new sequence gives **2.72 to
6.02 minutes per block**, 24.55 minutes in all. These are arithmetic
projections. They reuse each old duration twice and exclude readiness
checks, model loading, waiting and grading. They give no guarantee of
future speed, memory headroom or isolation.

## Conditions for a live comparison

This offline exercise does not authorize or qualify collection. A
future protocol must freeze the study, prompts, schedule, scoring and
stopping rules before the first request. Use a separate readiness check
for each block. Require the same deployment throughout, unique attempt
and response identities, serial execution, fresh messages, cache records
and sufficient shared memory headroom. Collect only complete blocks
during quiet periods. Preserve any interruption, stop and withhold the
comparison. Never retry a missing attempt or combine different runs.

For a completed comparison, score both orders on the same tasks with
the original publisher tests. Report wins, losses and ties by dataset
and first condition. Average each task's two guided-minus-baseline
differences before averaging across tasks. Count each task once and
keep the order contrast separate. Time, sampling and service state
can still matter. The deterministic layout does not justify a randomization
test. Separate validation on untouched tasks remains necessary.

The design draws on [NIST's blocking guidance](https://itl.nist.gov/div898/handbook/pri/section3/pri332.htm).
Research on [run-to-run variation](https://arxiv.org/abs/2509.24086)
and [partial benchmark decisions](https://arxiv.org/abs/2607.12338)
motivates counting tasks separately from repetitions and retaining
incomplete evidence. Those studies do not establish an effect for Muse.

## Verify

From the repository root, recompute the order table without a model.

```sh
python tools/muse_scorecard.py --order --check --json
```

For the block rehearsal, use this revision, the [original EvalPlus
inputs](../../2026-12-27/muse-python-transfer/README.md), benchmark
dependencies and the private file containing the approved model ID.
The original guide revision must be available in Git history.

```powershell
python -I -B artifacts/research/2026-12-28/muse-request-order/verify.py `
  --assets $evalplus --model-file $modelFile
```

The check rebuilds the archived installation, validates the original
plan and each request digest, and compares all scheduled positions
and historical time totals. It makes no inference requests.
