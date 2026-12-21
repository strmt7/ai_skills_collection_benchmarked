---
name: support-bug-report
description: Use only on explicit request. Turn a support ticket into a reproducible engineering bug report. Separate observed results, expected behavior, impact and missing evidence.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Turn a reported symptom into a testable bug

Use only on explicit request.

Start with the supplied thread or an authorized read of the requested
ticket. Check for later corrections, related reports and missing pages.
Acknowledge gaps. Draft the report before making changes anywhere.

## Isolate the failure

1. Name the affected operation, trigger and visible consequence. Preserve
   exact versions, flags, units and error text where safe. Use a ticket
   reference in place of personal details.
2. Describe the minimum starting state, action and observed result.
   Attribute each observation to a message, trace or local run. A customer
   mention of a screenshot is different from an inspected attachment.
3. Establish the expected result from a requirement, documented behavior
   or known good version. Mark an unconfirmed expectation as a question.
4. If a safe reproduction is possible, use disposable data. Keep inputs
   fixed while changing one suspected factor. Record both outcomes,
   including a failed reproduction. Never repeat a real purchase to test
   duplicate billing.

## Give engineering a decision

Lead with a title that distinguishes this failure from similar reports.
Include the smallest reproducer or the next missing observation, evidence
references, known affected scope and tested workaround. Separate confirmed
impact from suspected reach. Explain urgency using the team's criteria.

For example, “CSV export omits the final row when the file lacks a trailing
newline” is justified only after comparing otherwise identical files.
Before that comparison, report “CSV export returned 99 of 100 rows” and
propose the two-file check.

Check for an existing issue before offering to create one. Confirm the
destination and content under the user's authorization. If a write has an
unknown outcome, look up its result before retrying. Report only a verified
issue reference.
