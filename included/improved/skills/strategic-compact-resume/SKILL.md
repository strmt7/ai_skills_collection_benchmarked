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

Save a task-local checkpoint before compaction or handoff.

- **Scope.** Keep the objective, latest corrections, authorization, pending
  decisions, deadlines, and timezones.
- **Evidence.** Keep the checkout and revision, verified input identities and
  evidence paths, relevant failures, and next action. Use stable IDs and the
  original total for a review queue. Leave raw output in place.
- **Live work.** Keep the owned handle, last observed state, and the terminal
  output and outcome required for completion.

Read back the checkpoint before handing off. On resume, apply the latest user
and repository instructions. Check the same live job before any retry. Reuse
evidence whose inputs still match. Verify the required outcome and artifacts
before marking work complete. Continue with the next eligible action.

See the [live job example](references/checkpoint.md) and [API token accounting](references/token-accounting.md).
