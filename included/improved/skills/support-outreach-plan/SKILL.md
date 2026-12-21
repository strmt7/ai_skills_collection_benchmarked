---
name: support-outreach-plan
description: Use only on explicit request. Design a customer outreach sequence, reconcile eligibility and verify an inactive campaign before activation.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Prepare an outreach sequence

Use only on explicit request.

Record the purpose, authorized audience, exclusions and source snapshot.
Deduplicate eligible recipients across lists. Apply opt-outs, invalid
destinations and existing campaign exclusions before estimating reach.
Quarantine unresolved eligibility. Report counts at each step.

Draft each message with its trigger, delay from the preceding event, local
send window and stop conditions. Use verified claims and an approved sender.
Keep optional tracking off unless authorized. Check how a reply, withdrawal,
bounce or completed goal cancels later steps. Test timing with a synthetic
recipient, including a scheduled follow-up after a reply.

For Lemlist, Reply.io or Woodpecker, verify draft and enrollment behavior in
the available interface. If adding recipients could send immediately, stop
at the preview. Require approval of the settings and audience before creating
an inactive draft or adding contacts. Verify the inactive state and reconcile
accepted, rejected and uncertain rows before any retry.

Return the sequence and verified draft reference if created. Recheck
eligibility and content before launch. Activation requires its own explicit
approval. Never infer it from approval to prepare the campaign.
