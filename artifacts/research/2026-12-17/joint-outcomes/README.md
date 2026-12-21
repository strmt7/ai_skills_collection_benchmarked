# Which tasks did a single condition solve?

Run the existing multi-task summary with a verified three-condition plan.
Read `joint_outcomes.condition_order` before interpreting the patterns.
For example, with default, improved and Karpathy in that order, `FPF`
means only the improved condition passed. `PFP` means it alone failed.
Pairwise win totals can agree even when these counts differ.

Each block joins one task and repetition across all three conditions.
The [cross-tabulation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.contingency.crosstab.html)
stores observed patterns. Absent patterns have count zero. A question mark
represents an unscored attempt. Original status counts remain available in
the task report. Two-condition reports keep their existing format.

Use `equal_task_weight` to avoid giving tasks with more repetitions greater
influence. Each task contributes its fraction of matching blocks. The lower
bound counts known matches. The upper bound also includes every partial block
that could match. For example, `F?F` may be a sole pass for the second
condition. It cannot be a sole pass for the first. Bounds for different cells
can overlap and must not be added.

These are descriptive missing-outcome bounds. They make no sampling or
independence claim. Keep the two planned baseline comparisons and review
task selection, model identities and shared repositories before judging
performance. Do not select a winning condition after seeing these counts.

Run `python -m pytest -q tests/test_joint_outcomes.py` to check all 27
observed triples against their possible binary completions, uneven repetition
counts, reordered attempts and a case with identical pairwise summaries.
