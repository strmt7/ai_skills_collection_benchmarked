---
name: zendesk-queue-review
description: Use only on explicit request. Review Zendesk conversations to identify who owes the next reply and reconcile impact, recorded priority and SLA.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Review a Zendesk queue

Use only on explicit request.

Read the requested Zendesk views or supplied export. Record the cutoff and
view filters. Map custom statuses to the team's workflow. Check for new,
reopened and on-hold cases outside the selected views before describing
coverage. Deduplicate overlapping views by ticket ID.

Use the whole accessible list to select detailed reads. Include older work
with a missed commitment and cases without priority. Inspect public comments,
private notes and status changes in order. A customer's reply after a pending
request may put the next step back with support. Flag contradictory state
instead of assuming the status is current.

Show the recorded priority beside the recommendation. Justify changes from
verified impact, workaround availability and the applicable service policy.
Account tier alone does not demonstrate an outage. Keep the issue category
separate from urgency.

Group by next actor and show ticket ID, waiting since, deadline, reason and
suggested action. Explain missing pages or comments and mark unreviewed cases.
Do not update tickets or publish private comments.
