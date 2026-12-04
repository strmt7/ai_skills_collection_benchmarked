---
name: skill-authoring-current
description: Create, revise, or evaluate an agent skill. Use for SKILL.md and bundled resources, skill activation tests, or matched comparisons of skill behavior.
license: Apache-2.0
compatibility: Optional offline text-review helper requires Python 3.11 or newer and a browser.
metadata:
  status: experimental-unbenchmarked
---

# Author and evaluate a skill

Identify the user's task, activation boundary, inputs, deliverable and tools. Ask
about gaps that change the result. Check applicable instructions and licenses.
Use a narrow description, state dependencies, and link detailed procedures only
where needed. Read bundled scripts and test them with owned fixtures.

## Freeze the evaluation

- Use independent task requirements or public benchmark contracts. Freeze task
  IDs, expected results, graders, condition versions, run counts and failure
  accounting before counted attempts.
- Keep development, revision selection and final holdout tasks separate. Select
  the candidate before opening holdouts. Check for related tasks across splits.
  Include negative activation cases and competing skills.
- Compare default behavior, the exact original skill and the revision with
  equal model, tool, resource and evaluation budgets. Follow repository session
  policy. Record every planned attempt, including setup failure, timeout,
  unavailable model and missing score. Use independent sessions for counted
  comparisons. Use a same-session walkthrough for workflow checks.
- Retain transcripts, patches, output hashes and actual usage. Keep missing
  usage unknown and measure output characters separately. Verify scores and
  denominators. Report paired outcomes, uncertainty, regressions and tests
  that could not distinguish conditions. Use controlled timing for speed claims.

## Revise and verify the package

Inspect actual outputs and use independent scoring. For bounded text, follow
[the offline review procedure](references/review-contract.md) and record explicit
verdicts. Use an appropriate viewer for binary and media artifacts.

Revise from development and selection evidence. Preserve provenance, failed
receipts and revision history. Check the package inventory, frontmatter,
contained links, licenses, output collisions, executable behavior and required
repository checks. Support performance claims with comparative evidence.
