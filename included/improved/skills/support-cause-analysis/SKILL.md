---
name: support-cause-analysis
description: Use only on explicit request. Investigate recurring support incidents across tickets. Test competing causes against unaffected cases and separate observations from hypotheses.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Investigate a cluster of support reports

Use only on explicit request.

Start with the exact symptom, observation period and affected operation.
State how reports were selected. Use supplied descriptions or authorized
records. A keyword search can miss alternate descriptions and include
unrelated failures.

## Separate reports from incidents

Build a small timeline with event times, versions, relevant changes and
evidence references. Distinguish occurrence time from ticket creation.
Link duplicates and follow-ups to the same event where evidence supports
it. Report distinct tickets, confirmed incidents and affected accounts
separately. Leave unknown counts open.

Compare a matching unaffected case. For a rate or trend, use comparable
windows and an exposure measure such as attempted exports. Ten failures
among 1,000 attempts is a lower rate than five among 100. Ticket volume
alone cannot establish a worsening defect.

## Test competing explanations

For each plausible mechanism record a predicted observation, a result
that would weaken it and the smallest safe comparison. Follow a causal
chain only while each link has evidence.

For example, if exports began failing after a rollout and the affected
accounts also have large datasets, compare both versions on the same
small and large synthetic inputs. Failure only on large inputs across
both versions weakens the rollout explanation. Failure only on large
inputs on the new version suggests an interaction. Check the actual
failure path before naming the cause.

## Report what remains uncertain

Separate confirmed mechanisms, contributing conditions and unresolved
hypotheses. Give the supporting and contrary evidence. If no mechanism
is established, lead with the next discriminating check. Separate a
tested workaround from a proposed fix. Name an owner if known, a
verification signal and a condition for revisiting the diagnosis.
