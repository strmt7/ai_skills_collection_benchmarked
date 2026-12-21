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

Use this when the task is losing focus or input use is unexpectedly high.
For a routine edit, go straight to the affected path and its tests. Follow
the active repository instructions, including any task-specific requirements.

## Decide what to read next

Start with the decision and what could change it. Trace the failing operation
or caller to the code that ran and a test of its observable result. Follow
boundaries such as a generated client calling a service. Stop widening once
you can explain the failure and name a check that could disprove it.

Keep long results in approved temporary storage as needed. Return counts,
the first meaningful failure, a contrasting success and exact locations.
Check exit status and truncation. Recheck changed files before editing.

## Reuse a result only within its scope

Match the source, artifact, inputs, runtime, effective options and actual
cases. Two identical pytest commands can each report one pass while
`PYTEST_ADDOPTS` selects different tests. Compare case IDs and outcomes
in the reports, including skips. Both runs could miss the same failing case.
If scope changed or is unknown, rerun the affected check. Always run required
gates. Keep the full reports available without pasting them into the session.

## Measure before cutting

Separate what is installed, what the client lists and what the model
actually receives. Use an authorized usage report or a disposable example
with the same client and settings. Compare the same task before and after
one reversible change. Keep model, effort, history and available operations
fixed unless one of them is the explicit subject of the comparison.

- For repeated reads, find the largest unchanged block delivered more than
  once. Retain its source location, revision and the conclusion it supports.
- For automatic context, distinguish names, descriptions, tool definitions
  and expanded instructions. A short entry may load a large reference later.
- Report input, cached input and output in the units the provider supplies.
  Check whether cached input is already included before adding counts.
  Without usage data, label the measured text size in bytes or characters.
  Leave token savings unknown.

Narrow output or load references on demand. Preserve required instructions,
tools, uncertainty, failures and recovery steps. Leave shared settings alone
unless asked. Repeat the original check and boundary case. Restore omitted
evidence if any result regresses or a relevant fact is lost.

When handing off, give the next decision, the evidence that supports it,
what remains uncertain and the shortest verification command.
