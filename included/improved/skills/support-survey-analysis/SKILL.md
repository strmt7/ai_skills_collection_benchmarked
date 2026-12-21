---
name: support-survey-analysis
description: Use only on explicit request. Analyze NPS and CSAT responses or prepare a survey invitation cohort. Check scales, missing responses, denominator choice and delivery state.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Analyze a survey cohort

Use only on explicit request.

Default to existing results. Identify the question, instrument version,
population, invitation window and response deadline. Separate invitations
sent, delivered, returned and validly rated. Name the denominator for each
rate. A response-only export cannot establish an invitation response rate.

## Reconcile records before scoring

Join each response to one invitation. Resolve replays and edited submissions
using stable IDs and the declared revision rule. Quarantine unmatched or
ambiguous responses. Report invalid, late and missing ratings separately.
An observed zero can be a valid score. Never recode missing feedback as zero.

For a 0–10 recommendation question, count 9–10 as promoters, 7–8 as
passives and 0–6 as detractors. Divide promoters minus detractors by **all**
valid ratings and multiply by 100. Report NPS in points. For a 1–5
satisfaction question using a top-two rule, divide 4–5 answers by valid
answers and report a percentage. Use the actual survey definition if it
differs. Keep different scales separate.

The optional [survey calculator](examples/survey_scores.py) implements
these two definitions. Pass one pair per eligible invitation with a
unique ID and integer score or `None` if no rating was received. For
`score([("a", 9), ("b", 7), ("c", None)], instrument="nps")`, one promoter
and one passive give 50 points from two responses to three invitations.
Use `instrument="csat_1_5"` for the satisfaction rule. The example
assumes a closed cohort and one expected rating per invitation.

Compare like cohorts after equal follow-up. Pool counts before rounding,
never average unweighted group scores. Show counts, nonresponse and
contradictory comments alongside proposed changes.

## Prepare invitations separately

For a requested campaign check eligibility, contact preferences, recent
invitations, survey version and destination. Show the audience, exclusions
and draft before sending. Send only the authorized set. Track each
invitation by campaign and recipient, and reconcile uncertain submissions
before a retry. Keep acceptance and confirmed delivery separate.
