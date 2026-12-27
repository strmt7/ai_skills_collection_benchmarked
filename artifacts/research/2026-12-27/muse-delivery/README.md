# Which trial instructions match a maintained package?

The [audit](../../../../docs/skill-effectiveness.md) and
[observations](delivery.json) describe a historical catalog snapshot.
The replay uses the original Git revision even when a newer revision
has more packages. Use full history and the pinned public inputs.

## Checks

1. Recompute the public ten-row scorecard. Compare the SHA-256 of
   each assigned guide with the instruction bytes of every portable
   maintained package in that snapshot. Count pairs once. Body equality
   does not verify installed delivery, attached files or agent behavior.
2. Recover the 24 unassisted Python prompts, including the original
   delivery contract. Verify both conditions against the frozen request
   fingerprint. Keep raw inputs local.
3. Rank each full unassisted prompt in each collection using the
   default task search. Preserve all positions of the assigned ID,
   including misses. Independently compare the first five results with
   the public find operation in batches of eight. Each position agreed.
   The original and maintained bodies for that ID differ.
4. As an exploratory check, repeat the ranking after removing decimal
   terms from the normalized query. Count changes to the first result.
   This also changes which words are adjacent. It cannot identify
   whether a different result would be more useful.

This diagnostic did not run a model or change ranking. It covers the
charted Python assignments only. Short descriptions, interactive
searches and automatic selection by a particular agent remain untested.
Do not optimize the ranking on these requests.
