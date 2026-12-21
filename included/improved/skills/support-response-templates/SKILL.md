---
name: support-response-templates
description: Use only on explicit request. Write reusable support message templates with clear eligibility, required fields and a fallback for missing facts.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Design reusable support replies

Use only on explicit request.

Choose one situation and the decision that makes a reply appropriate. If the
request is broad, organize a starter set by stage, from acknowledgement and
information gathering through resolution and follow-up. Separate situations
that need different evidence, such as a reported defect and a confirmed one.

For each template, name the trigger, exclusions and required evidence. Give
the agent a short body with labeled placeholders and one clear next step.
Keep author notes outside the body. Prefer fewer than 150 words. Use the same
facts in every requested tone variant.

## Example for a confirmed workaround

Use only when the workaround was tested on the affected version and approved
for the customer's configuration. Require a symptom, version and reversible
step. Exclude cases where the step already failed.

> For [SYMPTOM] on [VERSION], you can try [STEP]. This is a temporary
> workaround. Does the issue still occur afterward?

If the version is missing, ask which version is affected first. If the step
failed, switch to investigation. Never fill gaps with plausible defaults.

Render a qualifying case, a missing-field case and an excluded case. Check
that only the first produces the full template, no placeholders remain, and
optional names or links can be omitted cleanly. Deliver the drafts and usage
notes without installing or sending them.
