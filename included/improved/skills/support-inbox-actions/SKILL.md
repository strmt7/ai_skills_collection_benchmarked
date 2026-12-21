---
name: support-inbox-actions
description: Use only on explicit request. Prepare and reconcile a Gorgias action queue with explicit per-ticket decisions and partial batch recovery.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Prepare a support action queue

Use only on explicit request.

Define the Gorgias inbox scope first. Open, unassigned and awaiting an agent
are different sets. Use authorized pages or supplied records, deduplicate IDs
and record missing coverage. Rank missed commitments and impact ahead of age.

Assign one proposed primary action per reviewed ticket. Draft a reply when
the answer is known. Ask for information only when it changes the decision.
For assignment or escalation, name the destination and reason. For deferral,
record the dependency, owner and next check. For closure, cite evidence that
no request remains open. Put unclear cases in manual review.

Show the ticket ID, version, action, preview and expected effect. Reconcile
the counts, including assignments and manual reviews. Keep replies as drafts.
Reviewing a queue never authorizes sending.

For approved changes, reread each ticket before acting. Skip new replies or
ownership changes that invalidate the preview. Verify each result before
moving on. If a batch stops after three of ten, reconcile the first three and
any uncertain operation before resuming the remainder. Report unresolved work
even when the filtered inbox is empty.
