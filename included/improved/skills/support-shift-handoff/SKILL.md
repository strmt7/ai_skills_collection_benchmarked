---
name: support-shift-handoff
description: Use only on explicit request. Prepare support shift handoff notes across active tickets, pending commitments, recently resolved cases and reopened issues.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Hand off a support shift

Use only on explicit request.

Give the incoming operator a queue they can act on. Establish the team,
cutoff time, time zone and handoff interval. Work from supplied records
or authorized read access. State any unavailable views.

## Reconcile the queue

- Read active and pending work through the final page. Track stable ticket
  IDs across overlapping pages. If the queue changes during retrieval,
  recheck changes near the cutoff and flag any remaining gap.
- Retrieve resolution events for the requested interval separately.
  An open-ticket listing cannot establish which cases closed. If the
  user wants the previous four hours, use the cutoff minus four hours
  through the cutoff and state which boundary is included.
- Apply later reopenings and reassignment events in order. A ticket
  resolved and reopened during the shift belongs in active work once.
  Preserve its earlier resolution in the history.
- Read enough of each thread to identify outstanding commitments.
  A quiet ticket may have the earliest promised update. Separate ticket
  status from who actually owes the next action.

## Write for the next operator

Lead with overdue commitments and imminent decisions. For each active
case give the ticket reference, last verified change, next action, owner,
deadline with time zone and fallback if blocked. Mark unknown ownership
explicitly. Group by next actor and link to shared incidents.

List recently closed cases separately with the event that confirmed
resolution. Distinguish event counts from distinct ticket counts.
Reconcile the number of unique active IDs against the groups. When
records are incomplete, report how many you reviewed and what is missing.

Keep internal notes inside the authorized audience. Preparing notes
does not transfer ownership or send a customer update.
