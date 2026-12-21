# When a small library has no labeled match

This study measures retrieval on deliberately incomplete skill libraries. It uses
the [pinned SkillRet training data](https://huggingface.co/datasets/anonymous-ed-benchmark/SKILLRET/tree/2952a620e1ed7cd7037934d96ac918f44da03e1e/data).
The [dataset card](https://huggingface.co/datasets/anonymous-ed-benchmark/SKILLRET)
assigns binary relevance to listed pairs. A missing label may still hide a
useful real-world skill. The official evaluation uses a different split.

## Freeze the comparison

Use the first 512 representatives in each of the two previous
[body-pair training cohorts](../body-pair-ranking/REPRODUCE.md). Both sets
were exposed in that study. Reuse its representative order and verify each ID.
Keep the reserved groups and official test data out of this comparison.

Build a pair of 35-document libraries for each request. Select one relevant
skill by the lowest SHA-256 of request digest, slash and skill ID. Exclude all
other labeled skills. Use 35 unlabeled distractors from the same major category
as the target for the harder, even-numbered rows (zero-based), and a uniform
corpus sample for odd rows. If the category is too small, stop and report it.
Draw by sorting unique skill IDs and sampling without replacement using the
request digest as the deterministic seed. Replace the last distractor with
the labeled skill in the present library. Sort both libraries by ID.

Build the library pairs using the training judgments. The ranker receives
only the request and a single library of documents at a time. Never use the
candidate skill text to define relevance. Run the existing lexical ranking
on each library independently. Retain the top three for the comparison.
Hash the predictions before scoring them in a separate invocation.

## Decision rule

Compare normal results with a stricter shortlist. Keep the same order within
the initial three and require at least one of the following.

- At least two distinct query terms occur in the name and description combined.
- A consecutive query pair occurs within the body.
- For queries of at most three distinct terms, a term matches the skill name.

Use the installed tokenizer and no term or topic exceptions. A retained hit
at rank two can become rank one. Never replace a discarded result with a
document below rank three. Record all rows, including empty lists.

For both rounds separately and each distractor type, report first hits,
top-three hits, total absence of suggestions on missing libraries, how often
a suggestion disappeared on a present library, and simultaneous success on
both sides of a pair. Count losses against the original top three. Adopt no
default change unless both cohorts reduce the fraction of absent libraries
receiving suggestions by at least 20 percentage points overall and 10 points
per distractor type, lose at most 1 percentage point of present-library hits
in any group, and retain all previously successful short developer probes.
Run both rounds without adjustment. Do not select another threshold on these
requests. The limits are engineering criteria for this experiment.

These are paired development diagnostics on synthetic training requests.
The libraries and the equal mix of present and absent cases are experimental.
The study supplies no official score, model outcome or production prevalence.
