## Planning larger paired studies

The planner and paired outcome analyzer accept up to **5,000 task pairs**
per comparison. Count each independent task once. Keep the 1,000-comparison
limit separate. The larger capacity does not justify pooling suites or
counting related tasks independently.

### Would the remaining prompts be enough?

Suppose the skill alone succeeds on 15% of tasks and the baseline alone
on 5%. That assumes a ten-point population gain. Plan six two-sided tests
with a combined 5% error rate. For each test require a significant result
and at least five more successes per hundred tasks. The last column also
requires the lower confidence bound on the true gain to exceed five points.

| Source | Unshared | Unflagged | Chance of clearing test and observed gain | Chance of also clearing lower bound |
|---|---:|---:|---:|---:|
| HumanEval+ | 128 | 128 | 40.240% | 0.22% |
| MBPP+ | 342 | 342 | 93.599% | 3.07% |
| IFEval | 501 | 499 | 99.272% | 8.19% |
| GSM8K | 1,315 | 1,315 | 99.999% | 61.08% |
| BIG-Bench Hard (three files) | 738 | 549 | 99.610% | 10.40% |
| BigCodeBench Complete | 1,106 | 1,103 | 99.993% | 46.91% |

These are **hypothetical probabilities, not benchmark scores**. The counts
come from the [publisher overlap review](../../2026-12-28/publisher-overlap/README.md).
The calculation sets aside all 194 flagged rows for illustration. Removing
flagged prompts can change the population, especially for BIG-Bench Hard.
The remaining tasks may still be related. The example assumes independent
tasks with identical win and loss probabilities within each comparison.
It does not estimate the probability that all six studies pass.

Recalculate with defensible rates and a prespecified sampling plan.
At the BigCodeBench count, changing the assumed rates to 20% and 10%
keeps the same gain but cuts the last probability to 23.48%. Decide
which claims have enough power **before** collecting responses. Preserve
each loss and abstention. No task has been selected or enrolled here.

### Reproduce a row

From the repository root run

```sh
python tools/plan_paired_task_power.py --tasks 1103 --candidate-only .15 --baseline-only .05 --comparisons 6 --alpha .05 --alternative two-sided --minimum-observed-gain .05 --minimum-population-gain .05
```

Read `favorable_probability` and `favorable_and_margin_probability`.
Change only the task count for another row. The [controls](controls.json)
include both sets of assumptions and the independent checks.

### Numerical verification

The confidence interval uses one-sided [Clopper–Pearson endpoints](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats._result_classes.BinomTestResult.proportion_ci.html).
Each endpoint rounds outward on the original grid of 2³² steps.
For larger samples the implementation starts at a binomial mode, where
the probability is maximal, and computes integer weights in both
directions. Every outward ratio is at most one. Rounding down can lose
less than one additional unit per step. Even if a weight drops to zero,
the omitted terms obey the same bound. Across the row the total loss
is at most `n(n+1)/2` units.

For a truncated prefix `P`, total `T` and error budget `E`, the true
cumulative probability lies between `P/(T+E)` and `(P+E)/(T+E)`.
Only a decisive bound can end the comparison. Otherwise the original
full integer sum decides, including equality. Floating-point search
only proposes a grid point. Both neighboring decisions are verified.

To check the endpoints independently, evaluate
`scipy.stats.beta.isf(1/480, k+1, n-k)` for every `k` from zero through
`n-1` at each recorded size. Round up on the same grid. For the power
check, sum over the count of discordant tasks using a binomial distribution
with probability equal to the sum of the two assumed rates. Conditional
on that count, wins follow a second binomial with probability equal to
the win rate divided by that sum. Sum masses that satisfy each rule.
The CLI reports these prospective probabilities in floating point.
SciPy was used only as a check and is not required by the planner.
