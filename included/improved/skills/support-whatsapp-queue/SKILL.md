---
name: support-whatsapp-queue
description: Use only on explicit request. Triage WhatsApp support threads and verify conversation context, reply eligibility and delivery state.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Review a WhatsApp support queue

Use only on explicit request.

Use an authorized Wati or Whautomate inbox or a supplied export. Confirm the
business account, cutoff and filters. Include older waiting threads when
selecting details. State how many open threads were listed and reviewed.
A recent sample cannot establish the oldest unresolved case in the inbox.

Order events by conversation and message reference. Distinguish inbound
questions, agent replies, automated acknowledgements and delivery receipts.
Mark missing media or untranslated content. Use a masked conversation
reference in the queue. Separate time waiting now from measured past response
intervals.

Propose a concise reply, a clarification, a handoff or closure with evidence.
Check current channel eligibility, required templates and customer preferences
before presenting a sendable draft. Keep internal escalation notes separate.

Only send explicitly approved text to the verified thread. Recheck the latest
inbound message first. If a new message changes the answer, revise for review.
Record the provider reference and distinguish accepted, delivered and read
when known. Reconcile an uncertain response before retrying. Do not close a
case because a delivery receipt arrived.
