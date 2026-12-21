---
name: support-address-review
description: Use only on explicit request. Reconcile authorized email verification results without losing unknown outcomes or treating risk flags as delivery proof.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Review address quality

Use only on explicit request.

Confirm the input source and approved use of any external verifier. For local
review, use supplied results or check formatting only. Parse structured lists
with the correct delimiter and quoting rules. Keep an input row ID and
preserve the original address. Avoid provider-specific alias transformations.

For an authorized Clearout or Mailcheck batch, inspect the available fields
and limits first. Submit each distinct permitted address once per check and
map the result back to all corresponding rows. Bound retries and retain
timeouts, unsupported addresses and missing responses as unknown.

Keep one primary outcome per checked address using the provider's documented
meaning. Report role, disposable and catch-all indicators separately where
available. These flags can overlap. A positive assessment neither guarantees
delivery nor establishes permission to contact someone.

Reconcile input rows, duplicates, exclusions, unique checks and unresolved
results. Use masked references in summaries. Flag questionable records for
review without deleting contacts, sending test messages or changing opt-outs.
