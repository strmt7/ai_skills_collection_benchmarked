# Can you trust a measured skill gain?

Start with the question the experiment can answer. For Muse, the question
is whether supplying one fixed guide changes success on the same published
tasks under the same budget. A positive result would apply to that guide,
model, task set and delivery method. Users who rely on automatic skill
selection need a separate test.

## Check the evidence

| Check | What a reader can verify | What could still go wrong |
|---|---|---|
| Origin | Follow the source revision to the publisher's tasks, answer keys and scorer. Check file hashes and exact task coverage. | A familiar benchmark name can hide a custom prompt, subset or extraction rule. |
| Assignment | Rebuild the message sequence. Check which plans were published before collection. | A digest binds data. Actual invocation dates and delivery still depend on private records. |
| Delivery | Compare the planned requests. Check tool access, history, decoder, output cap and grader across conditions. | More input can crowd out output. Truncation counts even when an answer appears almost complete. |
| Scoring | Recompute the table from the released grades. Check wins, losses, both correct and both incorrect. | Public arithmetic cannot independently authenticate private responses. Native regrading needs those originals. |
| Coverage | Compare reported and assigned pairs. Keep all assigned tasks, including failures and ties. | Missing infrastructure records cannot be counted as wrong answers or quietly removed. |
| Applicability | Look for repeat runs and fresh task families before adopting a guide by default. | One attempt per condition does not measure repeatability. Public data may be in training. |

[OpenAI's third-party evaluation playbook](https://openai.com/index/trustworthy-third-party-evaluations-foundations/),
[UK AISI and EvalEval's reporting work](https://huggingface.co/blog/evaleval-aisi)
and the [NeurIPS evaluation guidelines](https://neurips.cc/Conferences/2026/EvaluationsDatasetsReviewerGuidelines)
give further checks for these claims. The [Muse protocols](muse-benchmarks.md)
document where local delivery departs from a published harness.

## Why benchmark selection matters

- **Independent tasks.** [SkillsBench v4](https://arxiv.org/html/2602.12670v4)
  pairs conditions and checks for leaked solutions. Its sourcing section
  says reviewers rejected submissions with no measurable separation.
  Its task mix cannot tell you how often a guide changes an unfiltered
  workload. [SWE-Skills-Bench v2](https://arxiv.org/html/2603.15401v2)
  derives requirements from each skill. That can test intended uses, but
  it does not meet this collection's independent-task criterion.
- **Unseen work.** Keep calibration examples separate. Use a whole external
  split or a content-independent sample fixed before evaluation. After
  inspecting outcomes, treat those items as development data. Reserve
  entire new families for confirmation. Check for overlap in prior runs
  and keep solutions, tests and past outputs away from the answering
  model. [Contamination detection studies](https://aclanthology.org/2025.findings-naacl.291/)
  show why a negative check cannot establish zero training exposure.
  [Retrieval leakage](https://arxiv.org/abs/2508.13180) is a separate risk.
- **Task quality.** Preserve publisher grades even when a test seems
  wrong. Record disagreements separately, with evidence. [The SWE-bench
  Verified audit](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/) illustrates how tests can
  reject correct work. [Anthropic's evaluation guide](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)
  explains why near-perfect tasks can monitor regressions yet offer little
  room to demonstrate improvement. Do not select only baseline failures.
- **The actual product.** [HELM's MMLU comparison](https://crfm.stanford.edu/2024/05/01/helm-mmlu.html)
  documents prompt sensitivity. [METR](https://metr.org/blog/2026-01-29-time-horizon-1-1/) found
  that changing infrastructure changed some scores on matched tasks.
  An [agent that must find a skill](https://arxiv.org/abs/2604.04323) faces a
  different problem from one given the guide. Record nonactivation in
  the assigned condition. Never remove it to improve the reported gain.

## Read percentages as paired outcomes

A win means only the guided reply passed. A loss means only the baseline passed.
Subtract losses from wins, divide by **all matched tasks** and multiply by
100 for the change in percentage points. Count each task once even when
it has several test suites or instructions. Show disagreements even if
the net change is zero. Keep unrelated task families separate.

For a fixed public split, report the observed difference. One draw per
task mixes differences between tasks with variability between runs.
[Research on repeated agent trials](https://arxiv.org/abs/2602.07150)
and [measurement noise](https://arxiv.org/abs/2512.21326) explains the
distinction. Neither a tie nor an inconclusive test establishes equivalence.
A full public split can still be small.

For example, under the [illustrative assumptions](muse-benchmarks.md#how-much-confirmation-is-enough)
of 15% wins and 5% losses, 30 independent pairs have only a **9.92%**
chance of meeting both the two-sided test and the five-point observed
gain requirement. This is a planning example. It contains no Muse grades.

```powershell
python tools/plan_paired_task_power.py --tasks 30 --candidate-only .15 --baseline-only .05 --alpha .05 --comparisons 1 --alternative two-sided --minimum-observed-gain .05
```

## Before making a stronger claim

### Learn from a failed trial

1. Compare both directions of disagreement. Identify what the model
   saw, what it changed and which behavior broke. Keep failures of
   delivery, retrieval and reasoning separate. A [study of skill use](https://arxiv.org/abs/2608.14036)
   found that invoking the intended skill did not reliably predict success.
2. Describe a pattern that could recur in unrelated work. Explain why
   a proposed change should help, when it might hurt and how to tell.
   Never add a benchmark's file location, example answer or test-specific
   shortcut. [An ablation study](https://arxiv.org/abs/2612.12725)
   reported large gains when task-specific instructions directed agents
   to the right file. That design cannot establish the value of a
   reusable guide on unfamiliar repositories.
3. Check that the advice can be followed with the tools actually given
   to the agent. Freeze it before looking at the next tasks. Run the
   same comparison on a different project or task family. The
   [AFTER study](https://arxiv.org/abs/2606.23127) distinguishes gains
   on familiar workflows from transfer to new ones.
4. Record the decision even when a draft loses. Keep the prior result
   available. Multiple promising iterations increase the chance of
   selecting a lucky one. Only the frozen candidate and untouched
   tasks belong in the [final assessment](muse-benchmarks.md#final-benchmark-coverage).

### Plan a confirmation study

1. Specify the population, minimum useful gain, acceptable overhead,
   primary outcomes, number of comparisons and stopping rule before
   collection. [Power analysis](https://aclanthology.org/2020.emnlp-main.745/) can reveal
   that a planned experiment is too small. Fix the sample size or use a
   [sequential method](https://aclanthology.org/2026.findings-acl.43/) designed for interim
   decisions. Never keep adding tasks until a gain appears.
2. On fresh tasks, randomize condition order independently within pairs
   and preserve the assignments. Use clean sessions. Hold out entire
   related families and repeat both conditions at the same frequency.
   Record changes of environment as separate runs.
3. Estimate variation between repeats separately from generalization to
   new tasks. Average repeats within tasks before aggregating. For a
   sufficiently broad sample, account for shared families, as in
   [METR's hierarchical analysis](https://metr.org/notes/2026-03-20-impact-of-modelling-assumptions-on-time-horizon-results/).
   An exact paired binary test assumes independent, equally likely
   discordant directions under its null. Alternation alone does not
   establish those assumptions. See [NIST AI 800-3](https://www.nist.gov/publications/expanding-ai-evaluation-toolbox-statistical-models)
   and [Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640).
4. Report uncertainty for the **paired change** and adjust for the
   prespecified comparisons. Compare costs, negative changes and
   unresolved records alongside improvements. Keep exploratory findings
   separate. A positive development result cannot authorize release.
