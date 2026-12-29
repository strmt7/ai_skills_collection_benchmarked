# Whole guide or one procedure on MBPP+?

**Development only.** The original two-suite design stopped before model
collection. The [control report](../../../../artifacts/research/2026-12-29/procedure-qualification/README.md)
records the failed HumanEval+ reference. Leave all 24 HumanEval+ assignments
unscored. This separate experiment keeps **all 24 MBPP+ assignments**,
their original conditions and a fresh baseline for each task. The choice
to narrow scope followed control testing and preceded all model results.
Never pool these results with the earlier Python studies.

## What changes

Use only the supplied function description. Send the task twice without
guidance and twice with one assigned representation. The baseline
contains only the common instruction and publisher prompt. Use the same
Muse deployment, engine build, settings, output budget and no tools.
Each request has one new user message. Never pass an earlier answer,
conversation handle, library metadata or evaluation feedback into a
baseline request.

- **Whole** includes the installation wrapper and linked guide.
- **Procedure** keeps the entire wrapper, front matter, title and
  `reason-from-spec` section. It ends immediately before the blank line
  introducing the next section. This is the only declared procedure usable
  with `read-prompt` alone. It includes a check, an ambiguity rule and
  reporting limits. The other procedures require project code and tests.

Keep the delivery labels, separators and trailing newlines. This selection
was reviewed only for the [pinned guide](../../../../included/improved/skills/python-ordered-work/SKILL.md).
Do not generalize it into an automatic rule for cutting sections. No task,
test or answer determined that selection. As in the
[review of evaluation designs](https://arxiv.org/abs/2609.33153), distinguish
the effect of giving the instructions from the effect of replacing a
retriever. This experiment measures explicit delivery only.

## Original allocation

Rebuild the six-family publisher frame at the source in
[allocation.json](allocation.json) with Unicode 16.0.0 and no extra holds.
Require the publisher ID and original prompt hash to match the pool.
Apply the existing [sequence screen and ID rank](../../../../tools/_evalplus_pilot.py)
to each eligible EvalPlus archive separately. Take the first 24 tasks
in each family without replacement. Never use solutions or outcomes to
select tasks. Keep the entire allocation out of future confirmation.

1. Sort those 24 by UTF-8 prompt length in bytes, then publisher ID.
   Pair neighbors. This matches on dataset and approximate prompt length.
   It cannot guarantee equal difficulty.
2. Within each pair, hash the canonical compact JSON array of source
   commit, lowercase family, first ID and second ID with SHA-256. Reverse
   the pair if the digest is odd. The first member receives whole-guide
   delivery, the second receives procedure delivery. The allocation records
   the resulting order in each family's mapping. Keep this order for replay.
3. The two original schedule hashes cover both families interleaved,
   HumanEval+ first, using the existing `muse_evalplus.campaign` order.
   Neither combined schedule was sent. The MBPP+ study below uses a
   separate schedule and digest.

## Collection order

Number MBPP+ pairs from 1 to 12. Sort these indices by the SHA-256 of
the canonical JSON array of source commit and index. In that order,
assign two pairs to each of six blocks. In the first half of each block
run both tasks of the first pair with baseline first and both of the
second pair with guidance first. Start the first pair with whole on
odd blocks and procedure on even blocks. Start the second pair with the
other representation. Repeat the four tasks in the same order in the
second half, reversing each task's condition order.

Use the [offline preparation tool](../../../../tools/muse_procedure.py).
Check all native reference and empty controls, input hashes, assigned
guide bytes, planned messages and prior response identities before
collection. Follow the [shared queue rules](../../../../docs/benchmark-subject-policy.md#share-strata-with-other-projects).
Begin each block on idle service with a fresh unscored readiness control.
Stop on interruption, identity drift or failed control. Preserve attempts.
Do not retry or replace samples. Require six distinct run IDs and 102
distinct responses including controls. Record cache counters and avoid
claims about internal server resets.

## Analysis fixed before collection

Grade after complete collection with the same pinned EvalPlus evaluator,
publisher extraction, limits and timeout policy as the screened comparison.
The primary outcome requires passing both original and extra tests after
extraction. Report original-only outcomes, raw source results, truncation,
missing work, usage, order and period effects separately. Keep every valid
failure. Withhold scores for incomplete or unverifiable runs.

For each representation, average the two guided-minus-baseline pass
differences per task, then average the 12 task differences. Report wins,
losses, ties and the range after omitting one task. Within each matched
pair subtract the whole-guide difference from the procedure difference.
Report the mean of these 12 contrasts and its range after omitting one
pair. Positive values favor focused delivery. This is an exploratory
contrast across different tasks. Do not rank variants by their unadjusted
pass rates.

Keep the current delivery default. Advance the procedure to an independent
transfer test only if it improves on its own baseline in both orders,
the overall sign survives every single-task omission, original-test
accuracy does not fall and the matched contrast stays positive after
removing any one pair. This cannot justify automatic delivery or a
general claim. Never use these prompts or grader cases to tune the guide.
