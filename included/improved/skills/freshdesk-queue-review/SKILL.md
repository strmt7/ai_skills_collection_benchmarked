---
name: freshdesk-queue-review
description: Use only on explicit request. Prioritize Freshdesk tickets by verified group ownership, impact and separate response and resolution deadlines.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Review a Freshdesk queue

Use only on explicit request.

Use an authorized Freshdesk read or a supplied export. Confirm the configured
statuses, groups, priority labels and due fields. State the time zone, cutoff
and included queues. Include pending work when the team still owes an action.

Scan list pages before choosing which conversations to read. Deduplicate by
ticket ID. Surface breached deadlines, missing owners and high impact reports
even on older pages. When reads are limited, publish the selection rule and
the number still awaiting review.

For each selected ticket, identify the latest public exchange and the group
responsible for the next step. A private note can change internal ownership
without answering the customer. Compare first response and resolution targets
separately. A completed response can coexist with an overdue resolution.
Treat an absent deadline as unknown unless policy establishes exemption.

Return a row per ticket with recorded priority, proposed order, group, next
action, deadline basis and uncertainty. Reconcile group totals with the unique
queue, including unassigned work. Leave assignment and ticket state unchanged.
