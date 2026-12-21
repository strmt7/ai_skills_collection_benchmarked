---
name: support-case-macros
description: Use only on explicit request. Build a support playbook from recurring ticket patterns and test its exclusions, stop conditions and coverage.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Build and test a support macro

Use only on explicit request.

For a named topic, draft a procedure and mark untested assumptions. For
discovery, use authorized ticket history. Record the time window, queues,
filters and missing pages. Group duplicate contacts and reopened threads by
case. Reserve later cases for checking before choosing recurring patterns.

1. Group by symptom and resolution path. Two identical subjects may require
   different remedies. Include failed and escalated cases when defining the
   limits. Rank candidates by distinct affected cases and avoid a fixed quota.
2. Write the trigger using only facts available at intake. Specify exclusions,
   required permissions and the first check. For every step give the expected
   observation, the next branch and a stop condition. Separate agent actions
   from the proposed reply. Require evidence before claiming success.
3. Replay against reserved cases without reading outcomes until the routing
   decision is recorded. Check false matches, missed eligible cases, missing
   inputs and repeated use. For example, a delayed shipment procedure should
   stop when a replacement has already been dispatched.
4. Report matched cases over all reviewed cases and correct matches over
   adjudicated matches. Show unknowns separately. Count the union for overall
   coverage when macros overlap. With no denominator, leave the rate unknown.
   Report handle time only from measured intervals with defined endpoints.

Deliver the draft, escalation path and replay counts. A convenience sample
describes that sample alone. Keep installation and execution separate.
