# Separate requests within one prompt

Use SkillRet training requests only. Verify the 20,050-ID roster from
the [overlap audit](../retrieval-cohorts/README.md). Sort those full
query hashes by the SHA-256 of `clause-review-v1/` followed by the hash
as lowercase ASCII. Take two consecutive panels of 2,048. Use one fixed
rule and record predictions for both before opening any relevance labels.
Retire every assignment from future sampling, including failures.

## Ranking and availability

Rank all 10,123 guides for the entire query. Split the raw query at
line breaks, semicolons or sentence-ending punctuation followed by
whitespace. Trim whitespace, drop empty fragments and keep the original
order. Use the existing lexical ranker for each part. Only test splits
that produce two through seven parts so that all searches fit one batch.
No split or a longer list leaves the ordinary behavior unchanged.

As in the [earlier study](../sparse-retrieval/study.md), assign each guide
to the integer SHA-256 of its ID modulo 12. Consider each group available
in turn. Keep the current winner rule, which requires an available first
result and a shared word in its name or description. There are no
guide-specific restrictions in the external corpus.

Compare two additional offers only when the first guide is unavailable.
The unrestricted alternative offers the global runner-up if available
and its name or description shares a normalized query word. The split
alternative also requires the first and second guides each to win a
separate part outright, using the ranker's normal tie rule. Each must
match a word of its winning part in its own name or description.
Never skip to third place or rerank a restricted library.

## Decisions

Summarize the two panels and their union. Count requests, eligible
splits, conditions with any positive label available, hits, unjudged
offers, offers without a positive label available, abstentions and
missed opportunities. Each request contributes twelve linked conditions,
with at most one extra offer under each alternative. Report additional
offers separately. Show single-label and multi-label results.

For a separate manual review option, require at least 50 extra offers
per panel, more hits than unjudged offers and a higher labeled share
than the unrestricted alternative in each panel. This exploratory
threshold prevents decisions based on a handful of offers. Give a 95%
Wilson interval for labeled share among added offers. Shared documents
and topics limit independence. Keep automatic behavior unchanged even
if the screen passes. Simulated availability is not real authorization,
and an unjudged suggestion is not necessarily wrong.
