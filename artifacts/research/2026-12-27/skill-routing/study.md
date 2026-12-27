# Eligibility and suggestions

Test whether checking the best result across the whole library before
applying availability can reduce unjudged suggestions. This diagnostic
uses both existing 4,096-query SkillRet training panels. All requests
have one or more positive labels in the full collection. No new model
requests. Do not select or discard requests by their outcome.

Use SHA-256 of the UTF-8 skill ID, low bit of the last byte, to
partition the 10,123 skills. For each query, take each of the two sets
in turn as available. This creates a controlled availability condition
independent of labels. It does not simulate real permissions.

- Baseline. Search only the available skills using the existing ranker.
  Take the first positive lexical result if present.
- Candidate. Rank all skills once. Offer only the first result and
  only when it is available and a normalized term occurs in the name
  or description. Otherwise abstain. No fallback or threshold fitting.

Join the labels only after ranking. Count available positives, judged
hits, unjudged offers and abstentions by panel and by whether any
positive label remains available. Also report paired gains and losses.
The same query appears twice. Do not treat those rows as independent trials.
An unjudged result need not be wrong. Count the minimum relative cost
of an unjudged offer at which the hit loss breaks even. Keep ordinary
search available. Do not promote automatic use or claim greater model
accuracy on these results.

Separately replay the earlier 60 standalone math problems and four issue
descriptions with source reading and search enabled. Do not tune the
rule to any of these inputs. Never use them for confirmation.
