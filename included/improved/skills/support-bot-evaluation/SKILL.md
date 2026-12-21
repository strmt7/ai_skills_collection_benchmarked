---
name: support-bot-evaluation
description: Use only on explicit request. Review chatbot answers against independent evidence and compare two versions on a fixed set of conversations.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Review a chatbot on a fixed conversation set

Use only on explicit request.

Use authorized Botsonic, Docsbot or Landbot exports. Define the sampling
window, unit, exclusions and expected conversation IDs before inspecting
answers. Separate development cases from a held-out comparison. Keep turns
from the same incident together. Label a recent convenience sample as such.

1. Write acceptance criteria from the request and product evidence effective
   at the time. Record the source for each disputed claim. Hide version labels
   and randomize answer order during review.
2. Grade each answer against those criteria. Include required handoffs in the
   rubric. An appropriate escalation can pass even when resolution is pending.
   Silence alone cannot establish satisfaction. Mark insufficient evidence
   unknown and retain disagreements for independent adjudication.
3. Track factual errors, inappropriate handoffs and observed customer outcomes
   separately. Report the affected conversations and denominators. Do not
   count the same failure once per message in a conversation-level rate.

Use `examples/review_pairs.py` for two versions on the same roster. Pass
True for an accepted answer, False for a rejected answer and None for an
unknown grade. Omitted grades remain unknown. Report wins, losses, ties and
incomplete pairs. Divide the returned net bounds by the full roster size for
the possible pass-rate difference. These are missing-data bounds, not
confidence intervals. They do not address sampling bias.

Trace recurring errors to evidence, suggest a fix and check it on fresh
cases. Keep the original grades available for comparison.
