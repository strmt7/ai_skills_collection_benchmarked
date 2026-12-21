---
name: support-queue-triage
description: Use only on explicit request. Prioritize an open support queue by impact, deadlines and urgency. Identify incomplete pages and distinguish issue severity from customer sentiment.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Prioritize an open support queue

Use only on explicit request.

Confirm the queue, status filter, cutoff and applicable priority policy.
Use supplied records or an authorized read. Keep assignments and status
changes separate from the triage recommendation.

## Establish coverage

Inspect the actual filters and page boundaries. Sorting by creation time
does not select open tickets. Continue through the available pages,
deduplicate stable IDs and recheck inconsistent statuses. State missing
pages, unread threads and failed lookups. Report a partial view as a
sample, including how it was selected.

When detail reads are limited, first scan available queue metadata for
due times, older commitments, stalled cases and active incidents. Reserve
capacity for ambiguous cases. A review of the newest fifteen tickets
cannot rule out an overdue sixteenth ticket.

## Rank by the decision needed

Apply the team's priority rules. Record the observed impact, affected
scope, time remaining, available workaround and reason for each proposed
priority. Keep sentiment and account status separate unless policy
explicitly uses them. Do not invent deadline rules or assume that a quiet
customer is unaffected.

Group reports of the same incident under a shared investigation while
retaining each customer's outstanding commitments. For equal urgency,
use a documented tie breaker such as earliest due time and then ticket
ID. Keep cases without enough information visible for review.

Return a short ordered list with ticket ID, category, priority rationale,
next action, responsible party if known and next deadline. Reconcile
distinct IDs across the list and the unassessed group. State what could
change the ordering, especially missing timing or impact information.
