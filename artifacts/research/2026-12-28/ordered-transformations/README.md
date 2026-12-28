# Which Python failures survived stronger tests?

[EvalPlus](https://github.com/evalplus/evalplus) extends the original HumanEval
and MBPP tests. A submission can pass the originals and fail the additional
cases. We grouped each pair by the last stage each answer passed and checked
the grouping against the archived measurements.

| Development sample | Both passed all | Both passed only the originals | Both failed the originals | Guide alone passed all |
|---|---:|---:|---:|---:|
| [First HumanEval+](../../2026-12-26/muse-pairs/measurements.csv) | 12 | 0 | 0 | 0 |
| First MBPP+ | 11 | 0 | 1 | 0 |
| [Installed HumanEval+](../../2026-12-27/muse-python-transfer/measurements.csv) | 11 | 1 | 0 | 0 |
| Installed MBPP+ | 8 | 3 | 0 | 1 |

Each row covers 12 tasks after publisher extraction. The only unequal pair
failed the original tests without the guide. Neither condition ran out of
output tokens. The first MBPP+ failure appeared on both sides only after
extraction. The raw and extracted results agree for every installed pair.
These samples cover different tasks. Comparing their totals cannot show
whether installing a guide helped.

Reproduce the two tables of paired verdicts from the repository root.
Compare `diagnostics.raw` and `diagnostics.extracted` for each Python
family. The primary metric still uses the publisher's extracted submissions.

```sh
python tools/muse_scorecard.py --check --json
python tools/muse_scorecard.py --check --python-transfer --json
```

## A change to test on fresh tasks

The four shared failures show that the original checks missed errors.
The scores alone cannot identify the bugs. The revised
[Python guide](../../../../included/improved/skills/python-ordered-work/SKILL.md)
asks the reader to distinguish plausible interpretations with a small
counterexample. Its example uses two ideas from the
[Hypothesis tutorial](https://hypothesis.readthedocs.io/en/latest/tutorial/introduction.html),
round trips and comparison with a simpler implementation. Reconstructing the
input alone misses adjacent runs that should have been combined. The example
also consumes each group before advancing the
[shared iterator](https://docs.python.org/3.14/library/itertools.html#itertools.groupby).

The example checked 127 binary sequences in each installation layout.
An independent boundary calculation agreed on 364 ternary sequences.
Tests also covered unhashable values and rejected four faulty implementations.
Across 152 earlier searches the recommended guide or abstention stayed the
same. One abstention changed from `unavailable` to `no_scope`. These checks
establish behavior of the example and search. They do not measure Muse.

The [frozen library study](../muse-library-functions/README.md) keeps the
earlier guide. Evaluate this revision separately on fresh publisher tasks
before drawing conclusions about its effect.
