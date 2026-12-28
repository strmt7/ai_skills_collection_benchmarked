# Which publisher prompts need review?

Across six pinned sources, 160 of 4,292 rows match reserved IDs. No
additional prompt copies match reserved content. Two BigCodeBench rows
share an exact prompt. Setting both aside leaves **4,130 unshared rows**.
The [earlier count](../publisher-population/README.md) predates another
12 HumanEval+ and 12 MBPP+ reservations.

The optional similarity check flagged **194 of those 4,130** in a dry
run of six unscored drafts. Five link directly to an excluded prompt,
187 have a related prompt without a known exclusion in the group and
two IFEval prompts have too few distinct windows to screen. No outcomes
were used. These are review counts. They establish neither contamination
nor the number of independent tasks.

## Reproduce the review

Use the [publisher inputs](../publisher-population/README.md#repeat-the-count)
and the same PowerShell `$inputs` array. The [inventory](inventory.json)
records the source digests, exact counts and similarity screen without
drafts. The capture used PyArrow 27.0.0 and Unicode 16.0.0.

```powershell
python tools/report_muse_population.py @inputs --review-overlap --json
python tools/report_muse_population.py @inputs --review-overlap --manifest $first --manifest $second --json
```

Include all proposed plans together. Keep the second report private.

- In `overlap.draft_review`, count manifests in command order and pairs
  in each manifest from one. `direct` is a link to an excluded prompt.
  `indirect` reaches one through other rows, even outside the draft.
  `related` is a group with no known exclusion. Review `too_short`
  manually.
- Look up each group in `overlap.draft_groups`. Row numbers start at
  one in the complete publisher stream before exclusions. Follow the
  [reader order](../../../../tools/report_muse_population.py) with the
  same inputs and revision. `links` lists the matching row pairs and
  `excluded_rows` identifies exact exclusions. Group numbers apply
  only to this inventory. No prompt text or task IDs are printed.
- Inspect shared scaffolding separately from shared problems, code
  and solutions. Reserve related tasks together and record dispositions
  in the exposure review before registration. A clean screen cannot
  rule out translations, paraphrases or training exposure.

## What changes with the threshold?

For screening only, normalize prompts with NFKC, case-fold, and split
into word runs and individual non-whitespace symbols. Compare sets
of five consecutive tokens. Require ten distinct windows per row.
A link requires the intersection size divided by the union size to
reach 80%. Connected groups can include pairs below this threshold.

| Minimum similarity | Linked pairs | Rows in groups | Candidates directly linked to exclusions |
| ---: | ---: | ---: | ---: |
| 70% | 206 | 286 | 5 |
| 75% | 161 | 238 | 5 |
| 80% | 130 | 198 | 5 |
| 85% | 111 | 166 | 4 |
| 90% | 105 | 156 | 4 |
| 95% | 13 | 23 | 1 |
| 100% | 1 | 2 | 0 |

The table uses all 4,290 screenable rows, including reserved rows and
the exact pair. At 80%, 127 pairs were within the three BIG-Bench Hard
files and three were within BigCodeBench. There were 89 groups of up
to four rows. Changing the threshold did not create indirect exposure
links at any listed setting.

An independent check considered all 9,199,905 possible pairs. It
discarded pairs whose smaller set was less than 80% of the larger one,
then intersected the remaining 1,457,861 pairs directly. It reproduced
the review counts and all draft links in forward and reverse order.

[Research on deduplication](https://arxiv.org/abs/2107.06499) and
[controlled leakage studies](https://aclanthology.org/2025.eval4nlp-1.3/)
motivate checking overlaps. The window size and threshold are local
review choices. The [sensitivity data](sensitivity.json) describe this
population only. Changing these choices never overrides exact exclusions.
