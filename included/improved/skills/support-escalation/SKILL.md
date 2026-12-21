---
name: support-escalation
description: Use only on explicit request. Prepare a support escalation to an engineering issue and a team notification. Recover from a partial send without creating duplicates.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Escalate a ticket without duplicating work

Use only on explicit request.

Prepare a draft unless the user has authorized the specific external
actions. An issue and a team notification are separate actions. Confirm
their destinations, audiences and contents independently.

## Decide whether to escalate

Read the supplied account or authorized ticket history. Identify the
blocked operation, affected scope, time pressure, current owner and what
the receiving team must decide. Check existing issues and active incidents.
An issue with similar wording may have a different trigger.

Propose an existing issue to update or a new issue to create. Include
evidence references, a reproducible example if available, unknowns, the
requested owner and the next update time if one was agreed. Draft a
shorter team message with only what that audience needs. Omit private
customer details. Do not promise a response time on another team's behalf.

## Track each action separately

| Observed state | Next step |
| --- | --- |
| Draft only | Show the plan and identify any missing authorization. |
| Issue write returned no clear result | Reconcile by a stable ticket reference, destination and creation window. Pause if several issues match. |
| Issue confirmed, message unsent | Keep the issue ID. Send only the authorized message with the verified link. |
| Message delivery uncertain | Check channel history or a delivery receipt before sending again. |
| Both confirmed | Return the issue reference and notification receipt separately. |

For a partial failure, give the next operator the confirmed identifiers,
the unresolved step and a check they can perform. Never recreate the
issue just because a message failed. An accepted write alone does not
prove that anyone saw the notification or took ownership.
