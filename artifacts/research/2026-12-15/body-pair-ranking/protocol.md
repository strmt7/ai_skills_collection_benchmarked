# Do adjacent words in skill bodies improve task lookup?

Use the frozen SkillRet training data only. The comparison concerns retrieval.
It supplies no official score or inference about the performance of an agent.
The external corpus differs from the collection's own catalog.

## Hypothesis

Some requests name a concept through a word pair such as "connection pool".
A body that uses that pair might be more relevant than one using the words
in unrelated passages. Compare the current search against the same scores
plus one contribution per distinct query pair appearing together in the
instruction body. Use the existing tokenization, document frequency and
length normalization for a separate body field. Never join a header to a
body. Count a pair once regardless of repetition. Do not select weights.
Keep the publisher training input fallback for missing bodies in the full
unigram score. Do not treat a fallback description as body pair evidence.

## Frozen design

- Use the common group order and representative ID rule from the previous
  published studies. Exclude positions 0 through 6,655. The previous
  diversification experiment and installed search study shared positions
  4,608 through 6,655 and are not independent replications.
- For development take the next 4,096 distinct groups with distinct normalized
  query text. Exclude text matching any previously selected representative,
  collapsing Unicode compatibility forms, case and whitespace. Reserve
  the next 4,096 eligible groups for a conditional second run.
- In a preparation process project each training request to a SHA-256 ID and
  text alone. Keep names, label counts and answer IDs out of ranking inputs.
  The ranker receives only projected requests and the document corpus.
  Bind scripts, input and ranked output digests before scoring in another
  process. Use only the external binary relevance file for evaluation.
  Keep all 10,123 training documents. Do not inspect benchmark solutions.
- Evaluate top 3 (installed default), 5 and 10. For each cutoff, report
  normalized discounted cumulative gain, recall, complete coverage and total
  misses, both overall and for each relevance count. Report first-choice hits.
  Give paired wins, losses and ties for ranking quality and the approximate
  interval from the paired standard error across request groups. Shared labels
  and topics may create dependence across groups.
- Primary outcome is change in mean nDCG at 3. Require at least 0.01 absolute
  gain, positive lower end of the paired 95% interval, no decline in overall
  recall or completeness at 3 or 5, no increase in total misses at either
  cutoff, no loss of first-choice hits, and no loss in single-label or
  multi-label completeness at 3. If any criterion fails, stop and retain the
  current default. Otherwise repeat unchanged on the reserved groups. Both
  cohorts must pass before considering a change. Check time, memory, offline
  package equivalence, real activation and model outcomes separately.

The comparison uses the [SkillRet training corpus](https://arxiv.org/abs/2605.05726).
The [shingle reference](https://www.elastic.co/docs/reference/text-analysis/analysis-shingle-tokenfilter)
describes the adjacent token representation. The scoring hypothesis and
thresholds here belong to this development study.
