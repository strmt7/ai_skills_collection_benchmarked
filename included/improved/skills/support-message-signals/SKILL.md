---
name: support-message-signals
description: Use only on explicit request. Assess customer wording, urgency and changes across a thread without turning ambiguous phrases into churn predictions.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Read customer signals in context

Use only on explicit request.

Use supplied text or an authorized Gorgias thread. Separate speakers, quoted
history and signatures. Keep timestamps and mark missing turns. Determine
which product, event or person each remark concerns.

Describe the expressed tone with a short supporting phrase. Mark mixed or
uncertain readings when humor, translation or missing context changes the
interpretation. If a scale is requested, define its anchors and use unknown
when the evidence is insufficient. Keep the customer's words distinct from
your interpretation.

Assess operational urgency from impact, deadline and available alternatives.
A polite message can report a complete outage. “Please cancel the duplicate
order, not my subscription” does not express an intention to leave. Preserve
negations and the object of each request.

For multiple messages, show the sequence and the issue that changed. Avoid
a trend claim from one observation. Report direct requests, unresolved risks
and the next appropriate response. Do not convert a tone label into an
account risk score or automatically change service priority.
