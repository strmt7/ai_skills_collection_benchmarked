---
name: support-refund-review
description: Use only on explicit request. Prepare a refund case for human review by reconciling transaction evidence, policy and prior adjustments.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Prepare a refund decision packet

Use only on explicit request.

Use the authorized request, applicable policy and transaction records. Match
the customer, order, charge and line items. Keep the requested amount and
currency explicit. Clarify what “full” covers when several purchases or
billing periods are involved. A CRM note cannot confirm payment settlement.

Reconcile the captured amount with completed refunds and other adjustments
using distinct transaction references. Do not count the same refund twice
when it appears in the ticket and the payment record. List pending refunds
and disputes separately. If they could overlap the request, flag the case
for reconciliation before recommending an amount.

Check the policy version, window, time zone, exceptions and approval limits.
For each criterion show evidence or mark it unknown. Test the exact boundary
specified by the policy. Keep deal value and retention interest separate
from eligibility. Escalate unresolved conflicts to the designated reviewer.

Give the reviewer the calculation, open questions, required approvals and a
conditional customer draft. Distinguish requested, approved, initiated and
settled. Do not promise funds, issue a refund, apply credit or send a reply.
