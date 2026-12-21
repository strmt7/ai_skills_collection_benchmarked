---
name: zoho-department-triage
description: Use only on explicit request. Reconcile Zoho Desk tickets across department queues and surface handoff gaps without counting transfers twice.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Reconcile Zoho Desk department queues

Use only on explicit request.

Confirm the organization and authorized departments before reading Zoho Desk
or a supplied export. Record filters, cutoff, time zone and inaccessible
queues. Check how each department defines open work, priority and escalation.

Collect pages for each department. Track a ticket by organization and stable
ticket ID across views. If a transfer appears twice, verify the current
department from the latest record. If the owner remains unclear, include it
once under unresolved ownership. Preserve the prior team's outstanding
commitments.

Review unassigned work, overdue handoffs and reported blockers before routine
recent items. Use thread history to distinguish internal transfers from
customer replies. If details are capped, show how many records in each
department were examined and why.

Return department totals, a separate unresolved count and the distinct total.
Show ticket reference, age since intake, time with the current team when
known, impact, recorded priority and proposed next owner. Avoid resetting
customer wait time at transfer. Leave routing unchanged.
