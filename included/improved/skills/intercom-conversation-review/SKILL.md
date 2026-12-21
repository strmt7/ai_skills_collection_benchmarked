---
name: intercom-conversation-review
description: Use only on explicit request. Review Intercom conversations for reply, escalation, snooze or closure with explicit state checks.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Review Intercom conversations

Use only on explicit request.

Read the requested Intercom inboxes or supplied snapshot. Include snoozed
conversations due for follow-up and older unresolved questions. Record the
cutoff and coverage. Sort by outstanding commitments and customer wait rather
than the latest internal activity.

Read the relevant conversation parts in order. Distinguish public replies,
private notes and automated events. For each open request, identify who owes
the next action. A teammate note after a customer question does not end the
customer's wait.

- Draft an answer or one specific request for missing information.
- Escalate in the proposal when the remedy needs another team. Include prior
  attempts and the decision required.
- Recommend snooze only with a dependency, named owner and wake time with
  time zone. Check that the wake time precedes the next commitment.
- Recommend closure only with evidence for every outstanding request.

Show one primary recommendation per conversation and keep private handoff
notes apart from the draft. Require explicit approval for each message or
state change. Recheck the latest conversation part before acting. A new
message invalidates a proposed closure. Verify the resulting state and stop
on an uncertain write before attempting any subsequent action.
