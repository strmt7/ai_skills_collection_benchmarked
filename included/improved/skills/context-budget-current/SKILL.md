---
name: context-budget-current
description: Reduce wasted context in long coding sessions. Trace repeated file reads, bulky tool output and automatically included instructions before changing what the agent loads.
license: MIT
metadata:
  source: ECC v1.10.0
  source-commit: b7c7cfa2a057f08eb872aadae49d89f521480114
  revision-status: experimental-unbenchmarked
---

# Keep evidence in reach

## Review the context you have (`review-load`)

Use this when the task loses focus or input use grows unexpectedly.
Identify the next decision and the smallest piece of evidence that could
change it. Separate repeated input, large tool results and automatic
instructions. With a transcript alone, report visible duplication and
what remains unknown about the actual request.

Keep applicable instructions, corrections, holds, uncertainty and
contrary evidence. Preserve exact paths or symbols needed to verify a
claim, with private details confined to approved storage. Give the next
decision and its shortest verification step at handoff.

## Follow one decision (`trace-context`)

For a routine edit, read the affected path and its tests. For a failure,
trace the operation or caller to the code that ran and a test of its
observable result. Check boundaries such as a generated client calling a
service. Stop widening once you can explain the failure and name a check
that could disprove it.

For repeated reads, retain the source location, revision and conclusion.
Recheck changed files before editing. For large results, keep the full
report available and return counts, the first meaningful failure, a
contrasting success and locations. Check exit status and truncation.
A summary of passing tests that loses the skipped cases can reverse a
decision.

## Check that a shorter workflow still works (`repeat-check`)

Compare the same task before and after one reversible change. Match
source, artifact, runtime, inputs, effective options and selected cases.
Two pytest commands can report one pass each while `PYTEST_ADDOPTS`
selects different cases. Even equal case lists can omit a required
boundary. Compare IDs and outcomes with the intended scope. Run required
gates and repeat the original failure and boundary check. Restore omitted
evidence if an important fact is lost or a result regresses.

Measure input only when relevant. Separate installed files, listed
descriptions and instructions actually delivered. Keep model, effort,
history and tools fixed unless those are the subject of the comparison.
Use authorized usage reports and check whether input already includes
cached tokens. Without these records, report text size in bytes or
characters and leave token savings unknown. Leave shared settings alone
unless asked.
