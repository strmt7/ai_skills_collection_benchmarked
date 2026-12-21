---
name: support-tone-rewrite
description: Use only on explicit request. Adjust the tone of a support reply while preserving facts, conditions, uncertainty and commitments.
license: MIT
metadata:
  source: composio-community/support-skills
  source-commit: b4f842c3cbdcae0c45771fd996c396aee80dde2e
  revision-status: experimental-unbenchmarked
---

# Change the tone of a support reply

Use only on explicit request.

Identify the intended reader and requested tone. Extract the claims before
rewriting. Mark who acts, what changed, which cases qualify, what remains
uncertain and when each action is due. Keep commands, placeholders, error
codes, amounts, units, dates and time zones exact.

- For warmth, acknowledge the stated impact. Avoid guessing how the reader feels.
- For a formal or firm reply, state the limit and any available alternative.
- For a technical reply, keep verified details. Do not invent a cause or ETA.
- For brevity, cut repetition before cutting qualifications or exceptions.

Compare the draft to the original in both directions. Could the reader now
infer a guarantee, a completed action or a requirement that was optional?
Could a previously excluded customer think they qualify? Fix any change in
meaning. Flag conflicting facts separately for the author.

For “We may retry after 14:00 UTC if the queue clears,” a concise version is
“Retry possible after 14:00 UTC if the queue clears.” “We'll retry at 14:00”
changes the condition, commitment and timing.

Return the requested version first. If no tone was specified, use a neutral
professional voice and label that choice. Give variants only when useful for
comparison. Keep a required disclosure verbatim.
