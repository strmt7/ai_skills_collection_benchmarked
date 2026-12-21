---
name: support-sla-review
description: Use only on explicit request. Evaluate first response, next reply and resolution deadlines using verified service calendars and pause intervals.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Review service deadlines

Use only on explicit request.

Use an authorized Gorgias history or supplied data. Record the cutoff, scope
and missing pages. Obtain the policy effective for each obligation, including
priority changes, eligible responses, opening hours, holidays, pause reasons,
warning threshold and deadline equality. Never substitute example targets
for a missing agreement.

Build a timeline for first response, each required follow-up and resolution.
Check whether another customer message actually restarts the clock. Distinguish
private notes and automatic acknowledgements from qualifying replies. Keep
prior outcomes when a case reopens. Mark gaps or uncertain order for review.

For an inclusive deadline with a strict warning threshold, see
`examples/service_clock.py`. Supply aware timestamps, a positive target,
a warning percentage and all excluded intervals, including closed hours
expanded from the applicable local calendar. The example counts elapsed
time through the completion or cutoff, whichever comes first. It cannot
determine eligibility, generate holidays or reconstruct missing events.

Report one row per obligation with owner, elapsed eligible time, target,
remaining time or overrun and next step. Separate completed late cases from
still overdue ones. Show met over completed obligations, pending, exempt and
unknown counts separately. An open queue alone cannot establish historical
compliance. Do not send alerts from this review.
