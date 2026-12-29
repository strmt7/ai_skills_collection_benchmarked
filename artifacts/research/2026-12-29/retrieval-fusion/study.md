# Can separate field rankings improve guide selection?

Use only the [remaining 15,954 training IDs](../../2026-12-28/split-requests/README.md)
from SkillRet. Sort by SHA-256 of the UTF-8 string `field-fusion-v1/`
followed by the full lowercase request digest. Assign the first 4,096 to
two consecutive panels of 2,048. Retire both panels including failures.
Use every guide in the 10,123-document training library. No model calls,
official test tasks or final confirmation data enter this comparison.

## Methods

Compare three lexical rankings on the same requests. Use the existing
tokenizer, field length normalization, weights, adjacency and ID tie break.
The first view scores name and description. The second sums full-document
word scores and instruction pair scores. The full document already includes
the heading, so the two views share evidence.

- **Default** uses the production sum of all three score components.
- **Reciprocal** takes at most 50 positive matches per view, ranks from
  one and sums `1 / (60 + rank)` over views that returned the guide.
- **Linear** divides each view by its best score before adding them.
  An absent match has zero score. An empty view contributes nothing.

Hash all ordered predictions for both panels together before joining
positive labels. Count a missing result as a miss. Report any hit at
rank one and three, complete coverage at three and paired gains and losses.
The primary screen for further development is at least one percentage
point more top hits on each panel without losing any aggregate first-page
complete coverage on either. This is a practical development threshold,
not a significance test. Do not select weights or change defaults here.

## When the top match is unavailable

Use the [earlier twelve-group simulation](../../2026-12-28/sparse-retrieval/study.md).
Each skill belongs to the integer SHA-256 of its ID modulo 12. Consider
each group available in turn. Keep the default winner and require at
least one matching word in its name or description for a suggestion.

When that winner is unavailable, compare two additional manual previews.
Both require an available global runner-up with a matching scope word.
The second rule also requires that runner-up to win **both** alternative
rankings. Never skip to third place. Each request can add at most one
preview across groups. Count additions with a positive label, unjudged
additions and the subset without any available positive label. Report the
number of requests where a labeled winner would be missed by requiring
agreement with both alternatives for ordinary top results.

Require at least 50 extra previews per panel, more labeled than unjudged
additions and a higher labeled fraction than unrestricted runner-up review
in each panel before testing the stricter alternative with real action
constraints. Offers without a label are not necessarily wrong. Always
report abstentions among groups with a positive label. Keep automatic
selection unchanged pending independent relevance and task outcomes.
