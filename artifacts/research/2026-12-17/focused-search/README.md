# Focused library search

Use `--focused` to shorten a noisy list. Leave it off when missing a candidate would cost more than reviewing extra suggestions.

The filter requires a word from the name or description and a strict majority of distinct normalized task words anywhere in the skill. We chose the rule before collecting these results. The [scikit-learn guide to decision thresholds](https://scikit-learn.org/stable/modules/classification_threshold.html) explains why evaluating a decision rule on data used to tune it risks overfitting. Keep these cases for regression checks. Future changes need fresh evaluation data.

## Results

The two builds contain the same 40 maintained guides. On 16 requests with a named target, ordinary search put the target first 15 times and focused search did so 14 times. No additional target appeared in positions two or three. Neither mode retrieved mutation testing for the question about mutating a condition. The filter also omitted the expected pytest coverage guide.

On 16 unrelated requests, ordinary search offered at least one candidate 13 times. Focused search offered none. Across all 32 requests the total number of returned suggestions fell from 87 to 17. These counts describe the default result limit of three. They do not measure context tokens, task completion or agent performance.

One author selected the questions and targets using the names of the installed guides. The set is small, English only and deliberately balanced. A target records an expected match rather than all potentially useful alternatives. The unrelated requests do not cover every near miss. Repeating the same inputs on four interpreters checks portability and adds no independent samples.

## Repeat the comparison

Use verified library installations from the two source trees in [builds.json](builds.json). The handoff bundle includes both archives. From this directory run the following command on Python 3.11 through 3.14.

```sh
python -I -B evaluate.py PATH_TO_PREVIOUS_LIBRARY PATH_TO_CURRENT_LIBRARY
```

The runner reads [cases.tsv](cases.tsv) in order. A dash denotes no intended match. It compares default results, including the explanation and pagination flag, and checks each focused result against the rule. Compare the output with [results.json](results.json) in the same order. No model or online service participates in replay.
