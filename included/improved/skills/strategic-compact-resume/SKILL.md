---
name: strategic-compact-resume
description: Checkpoint and resume long agent work when context pressure or a handoff could lose constraints, verified progress, or ownership of active jobs.
license: MIT
metadata:
  source: affaan-m/everything-claude-code
  source-commit: 846ffb75da9a5f4e677d927af1ad4a1951652267
  revision-status: experimental-unbenchmarked
---

# Resume from verified state

## Prepare a handoff (`prepare-handoff`)

From the supplied facts, separate the current request from earlier plans.
Retain corrections, permission limits, deadlines and time zones.
A tentative date does not grant permission to act.

Record the revision, relevant input identities, observations, failures
and next eligible action. Preserve stable IDs and the original total for
a review queue. For live work retain its owner, handle, last observation
and the evidence required to call it done. Mark unknowns explicitly.

Keep the record task-local. Leave raw logs and private identifiers in
approved storage. When a checkpoint can be saved, read it back before
handoff. See the [live job example](references/checkpoint.md).

## Verify what carries over (`verify-inputs`)

Apply the latest instructions first. Compare the checkout, uncommitted
changes and tested inputs with the checkpoint. A matching revision alone
does not establish that the same files or configuration were tested.
Check what the previous command selected. Keep unaffected evidence and
reopen the specific conclusions whose inputs changed.

Before any retry, check the same owned job if authorized. A timeout,
missing handle or absent process leaves the outcome unknown. Treat status
checks, retries and cleanup as separate permissions. Never infer ownership
from a name or port.

## Recheck a result (`recheck-result`)

For an authorized rerun, first rule out duplicate work or repeated side
effects. Check terminal status, required outputs and their input identities.
Retain the original failure, record any remaining gap and continue from
the first unverified step. A test pass alone never authorizes publication.

Use [request accounting](references/token-accounting.md) only when context
pressure matters. Preserve the facts needed for the next decision.
