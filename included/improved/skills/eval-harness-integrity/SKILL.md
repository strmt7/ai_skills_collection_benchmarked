---
name: eval-harness-integrity
description: Design and verify matched coding-agent evaluations when comparing skills, prompts, models, or harnesses using executable acceptance checks and native result evidence.
license: MIT
metadata:
  source: affaan-m/everything-claude-code
  source-commit: c05b2d6614f62f6db0047669aa4eefb223d478f9
  revision-status: experimental-unbenchmarked
---

# Controlled agent evaluation

## Check the proposed comparison (`review-comparison`)

From the supplied design, name the decision, population, primary measure
and smallest useful change. Match task, model, effort, ordinary tools,
dependencies and budget. Vary only the declared intervention. Distinguish
finding a guide, delivering it and completing the task. If the treatment
changes both tools and guidance, the result covers that combination.

Require independent tasks and acceptance checks. Reserve untouched cases
before tuning. Freeze selection, order, stopping and retry rules in advance.
Balance order within planned groups. Check how a fresh baseline excludes
guides, earlier answers, memory and development context. A design review
can identify a missing control. It cannot certify isolation or a result.

## Check the scorer's inputs (`inspect-grader`)

Trace one candidate from submission to its actual score through the
runner, tests and reports. Identify the submitted bytes, expected case
IDs and unit of scoring. A wrapper can exit successfully after an internal
failure. A report can merge cases. Compare the planned denominator with
what the scorer actually counts. Keep reference answers outside the
subject's accessible inputs. Record unresolved assumptions without
claiming a result from source inspection.

## Exercise the scorer (`qualify-grader`)

Use the project's isolated test runner and pre-existing controls.
Verify the resolved framework, imported code, inputs and scorer revision
before accepting native results. Run the unchanged input, a known valid
answer, an equivalent solution, a plausible mistake and an interrupted
run. Check that the right cases ran and each decision has the expected
cause. If a necessary control is unavailable, state the gap. This step
does not authorize model calls or changes to the evaluator.

For a repair, reproduce the defect and retain unrelated valid behavior.
For generated tests, check the suite on the verified reference before
measuring defect detection. A wrong assertion may fail on both versions.
A passing no-call test can miss the behavior entirely. Keep coverage,
reference correctness and fault detection separate. See [grader
admission](references/grader-admission.md) for missing output and skips.

## Interpret matched results (`review-outcomes`)

Use the supplied schedule and outcomes. Match by task and repetition.
Report planned, attempted, graded and missing counts. Preserve each
failure and distinguish timeouts, invalid scope and harness errors.
A missing score on one side leaves the other side's known result intact.
For a sensitivity check, vary only unknown binary outcomes between
failure and success. If those assignments change the decision, say so.
Never present an assignment as a measured result.

Count gains, regressions and ties. Show outcomes by order and check
whether removing one task reverses the conclusion. Treat repeated
answers as observations of one task. Account for shared repositories
and environments in uncertainty estimates. Compare costs on comparable
outcomes and leave missing usage unknown. See [repeated attempts](references/repeated-attempts.md)
for worked examples. Report neutral and harmful effects. Investigate
mechanisms on development material and test transfer on fresh tasks.
