# Two-result review under limited availability

Use the SkillRet training split only. Reuse the December 26 selector
with its first seed after excluding all 31,232 earlier requests by
original group and normalized text. Split the next 4,096 in order
into two panels of 2,048. Use the same rule for both. Freeze the
ordered predictions for both before joining relevance labels.

Model limited availability with 12 mutually exclusive buckets.
Assign a skill by the integer SHA-256 of its ID modulo 12. Try each
bucket alone for each request. The unit is a request with 12 linked
conditions. Summarize each panel and their union. This simulates the
fraction available, not which topics or actions occur together.

Rank the entire corpus. Count the winner once in its bucket if its
name or description shares a normalized word with the request. There
are no technology restrictions in this simulation. In a different
bucket only, consider the runner-up with the same word requirement.
Compare this with requiring a pair of adjacent normalized request
words in its name or description that the winner did not match there.
Never form a pair across field boundaries. Never skip to rank three.

Report incremental hits, unjudged offers and offers where no labeled
skill is available. Count buckets with any available label to give
the recoverable ceiling. To consider adding a separate manual review
option, require more incremental hits than unjudged offers in each
panel and a higher fraction labeled than unrestricted runner-up review
in each. This equal-cost screen is a design choice. A passing result
would still require testing with real permission groups. Keep automatic
recommendation unchanged in all cases.
