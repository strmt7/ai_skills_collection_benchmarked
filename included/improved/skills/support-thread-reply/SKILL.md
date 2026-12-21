---
name: support-thread-reply
description: Use only on explicit request. Draft a reply to a support thread. Reconcile outstanding requests, prior advice and changed facts before saving any draft.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Draft a reply to one support thread

Use only on explicit request.

Use the supplied thread or read the requested ticket with an authorized connector.
Check pagination, sender roles, timestamps and quoted history. If the last message
is missing, mark the draft provisional. Keep private notes out of the reply.

1. List each open request and the most recent reliable evidence about it. Carry
   forward unanswered questions even when the last message just says “Any news?”
2. Reconcile earlier advice with what the customer already tried. Distinguish
   requested, approved and completed actions. Flag contradictions for the agent.
3. Lead with the answer or the specific impact. Give the next feasible step and
   ask only for missing information that changes it. Attribute any promised
   update to a verified owner and time. Keep internal checks outside the draft.

For example, after a resend failed and the customer also asked about a duplicate
invoice, acknowledge the failed resend and address the invoice separately. A new
delivery attempt alone leaves the billing question open.

Return the subject and proposed text for review. Only save a draft on explicit
approval of the destination and text. Recheck the recipient, thread and latest
message first. If anything changed, reconcile and obtain fresh approval. After
an uncertain save, look for the matching draft before retrying. Report its
verified identifier or unknown status. Never send from this workflow.
