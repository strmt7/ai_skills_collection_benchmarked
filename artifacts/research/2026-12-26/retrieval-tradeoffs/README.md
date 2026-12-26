# Finding guides for different parts of a task

Try `--varied` with checkout task search when several previews address the
same part of your request. Keep the default for a single goal. The first
result stays fixed. The rest of the shortlist can gain or lose useful guides.

## Results at three previews

Each panel used 4,096 SkillRet training requests and the same 10,123 external
skills. Complete coverage requires every labeled skill. A gain or loss counts
a request that crossed this threshold in one direction.

| Panel | Default complete | Varied complete | Gains | Losses | Default any | Varied any |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Exploration | 1,566 | 1,636 | 96 | 26 | 3,815 | 3,823 |
| Confirmation | 1,549 | 1,617 | 96 | 28 | 3,782 | 3,784 |

On confirmation, 41 requests gained a first hit and 39 lost their only
hit. For single-label requests, complete matches fell from 1,149 to 1,147.
At nine previews the number of requests with any hit fell by seven in
each panel. This tradeoff is why the option stays off by default.

## Method

The default rewards lexical matches in metadata and instructions. The
alternative keeps the first result and reorders nine positions from the
leading 50 candidates. After each selection, mark the distinct query words
in the selected name and description as covered. For each remaining candidate,
divide its original score by one plus the fraction of its matching query
words already covered. Use the original order to break ties and preserve
the unselected tail. Terms approximate task aspects. They cannot establish
intent or satisfy a constraint on their own.

[Research on search diversity](https://theses.gla.ac.uk/4106/) motivated
testing coverage of different needs. This heuristic uses no intent labels
or model calls. The earlier [overlap experiment](../../2026-12-21/skillret-diversity/README.md)
used whole-document matches on both sides. The two studies used different
requests, so compare each alternative only against its paired default.

## Reproduce

From the checkout root with Python 3.11 or later, verify both tables of
hit positions and recompute paired metrics at ranks 1, 3, 6 and 9.

```sh
python -I -B artifacts/research/2026-12-26/retrieval-tradeoffs/verify.py
```

Append `--data DIRECTORY` for full replay with the [pinned training files](../../2026-12-20/retrieval-depth/README.md#reproduce).
The verifier checks both prediction orders against a digest before reading
relevance labels for each panel. The TSV files contain only truncated query
ID hashes, label counts and hit positions. A one denotes a labeled skill.
A dash denotes an empty result.

Selection excludes earlier query groups and normalized request texts,
keeps the lowest hashed eligible query ID per group, then takes unique
texts in a fixed hash order. The exploration panel excludes 23,040 earlier
groups. Confirmation excludes those and the exploration groups. Related
tasks and skills may still overlap. Neither panel is an official test split.
The results measure retrieval against external labels, not coding performance,
time savings or accuracy on this collection.
