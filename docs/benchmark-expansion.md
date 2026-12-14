# Choosing benchmarks for skill effectiveness

No measured advantage of this collection over the default agent or the
Karpathy-derived baseline has been established. Published leaderboard results
describe their tested systems; they are not results for these skills.

This 9 November 2026 review expands the registry from 14 to 18 methods and
refreshes two source locations. The [source observations](../artifacts/research/2026-11-09/benchmark-expansion/sources.json)
retain capture identities, failures and review limits. Six selected repositories
resolved to immutable commits in new source probes. No model, native task suite
or benchmark verifier was run by those probes.

## Which comparisons are useful

| Method | What it can test | Admission limits here |
| --- | --- | --- |
| [SkillsBench 1.1](https://www.skillsbench.ai/) | Paired skill effects across professional domains; the published release has 87 tasks. | Freeze task, skill and harness versions separately. A one-sided leaderboard entry cannot estimate a skill effect. |
| [SWE-Skills-Bench, paper v2](https://arxiv.org/abs/2603.15401v2) | Individual skill utility on repository requirements, paired across agent/model configurations. | The paper links to [ControllableModel](https://github.com/ControllableModel/SWE-Skills-Bench); the former GeniusHTX URL returned HTTP 404. Audit task/oracle independence before admitting cases to our efficacy claims. |
| [WebDev-Skills-Bench study](https://arxiv.org/abs/2608.23067v1) | Routing, prompt-length effects and skill-component ablations in web development. | Methodology reference only: the abstract was reviewed; the full paper, code and executable suite have not been qualified here. |
| [SWE-Bench Pro V2](https://labs.scale.com/leaderboard/swe_bench_pro_public_v2) | Longer repository changes with issue-resolution and regression checks. | The V2 announcement specifies 642 public tasks and clean-image regrading. The page also retains legacy numbers; pin the actual split. Public tasks are not private holdouts. |
| [DeepSWE 1.1](https://deepswe.datacurve.ai/blog/deepswe-v1-1) | Original long-horizon tasks, with committed patches regraded in a fresh environment and named test outcomes. | Review verifier validity and complete inventories independently. Repository resolution does not qualify its images, data or tests. Do not substitute v1 scores. |
| [Terminal-Bench 4.1](https://github.com/harbor-framework/terminal-bench/releases/tag/v4.1.0) | Terminal workflows and resource-sensitive tool use. | The release API identifies 4.1.0 as the latest published stable release observed here, superseding the researched 4.0 announcement. Full and CPU-only datasets have different denominators. |
| [WorkArena / WorkArena++](https://github.com/ServiceNow/WorkArena) | Enterprise browser workflows, composed planning and application-state outcomes. | Requires approved ServiceNow instances and a qualified BrowserGym stack. No instance was accessed. Its documented oracle demo is not agent performance. |
| [ScienceAgentBench](https://osu-nlp-group.github.io/ScienceAgentBench/) | Scientific programming and discipline-specific output correctness. | Review data licenses, dependency environments and scientific oracles. Program execution alone does not establish scientific validity. |
| [SWT-Bench](https://swtbench.com/) | Test generation for real repository issues, measured on the buggy and repaired revisions. | Record the publisher's resolution and coverage metrics. Check separately which tests ran and failed before the fix. |
| [TestGenEval](https://testgeneval.github.io/) | Test generation and completion under coverage and mutation checks. | Pin the task split and mutation policy. Keep its results separate from issue-specific bug detection. |

Other registered methods answer narrower questions: function-calling checks
assess tool-call behavior, browser frameworks provide environments, and ML
competitions assess particular outputs. Do not average their scores into an
unqualified universal skill score.

The [SWT-Bench calibration](../artifacts/research/2026-11-25/swt-bench-calibration/review.json)
ran the official evaluator on one public SymPy issue. The always-passing
control ran on both revisions and remained unresolved. The publisher's
reference test failed before the fix, passed afterward and resolved the case.
Both fresh attempts left the cached-completion counter at zero. The native
per-case reports and test logs establish what ran. Both logs also record a
post-test empty-patch reset error. The calibration used no model.

The SWT-Bench Lite development frame shares five issues and their base commits
with the TestGenEval pilots. The five SQLFluff rows form one separate
repository cluster for development. Use a separate repository population for
independent confirmation. [Dataset overlap](../artifacts/research/2026-12-14/testgeneval-property-guidance-revision/swt-lite-development-overlap.json)

The first SQLFluff development fixture reached the publisher's scorer after
restoring the exact archived type-stub dependency. The positive control
observed the same test fail before the fix and pass afterward. The independent
always-passing control stayed unresolved. Both controls completed with zero
setup errors after the rebuild. The publisher reported a zero coverage delta
in both runs. [Fixture controls](../artifacts/research/2026-12-14/swt-bench-sqlfluff-recovered-fixture/review.json) · [Reproduction](../artifacts/research/2026-12-14/swt-bench-sqlfluff-recovered-fixture/REPRODUCE.md)

The [TestEval calibration](../artifacts/research/2026-11-25/testeval-grader-calibration/manifest.json)
ran one public development task through the publisher's evaluator and an
independent pytest check. Correct and incorrect assertions reached the same
lines and branches. Both received identical native scores, while pytest passed
the correct assertion and failed the incorrect one. A passing test that made
no call had zero measured reach. The [results](../artifacts/research/2026-11-25/testeval-grader-calibration/result.json)
preserve each metric and outcome without a composite score. [TestEval paper](https://arxiv.org/abs/2406.04531)

Recompute the results with `python tools/validate_testeval_calibration.py --check`.
The manifest identifies the exact publisher revision, hand-authored controls
and published evidence. The calibration used zero model attempts.

The original TestGenEval reporter ran on pinned, controlled logs. It reported
two predictions while aggregating metrics from one available evaluation log.
Restoring the second log with failed attempts reduced reported mean full-file
coverage from 50% to 25% and mean mutation score from 40% to 20%. The reporter
also clipped a 40-point coverage decline to zero and excluded it from its
passing-only average. Before a comparison, reconcile every planned attempt
with its evaluation log and retain signed coverage differences alongside the
publisher's original metrics. [Reporter controls](../artifacts/research/2026-12-13/testgeneval-reporter/review.json) · [TestGenEval paper](https://arxiv.org/abs/2410.00752)

The original evaluator ran five independently scripted cases twice in a
digest-pinned Sphinx testbed. Complete and interior-only assertions scored
100% and 60% coverage, and 83.33% and 50% mutation, against the same code.
Three submissions passed after filtering and two passed before filtering.
The incomplete control returned exit zero and was parsed as `Success` after
the log stopped at a coverage error. The original aggregation also included
missing-value markers when it averaged mutation uncertainty. Require the
grader's completion evidence and the frozen attempt count, preserve filtered
and unfiltered outcomes, and report denominators for measured values. The
remaining development tasks need their own environment and input admission.
[Native evaluator controls](../artifacts/research/2026-12-14/testgeneval-native-evaluator/review.json) · [Reproduction](../artifacts/research/2026-12-14/testgeneval-native-evaluator/REPRODUCE.md)

A public TestGenEval Lite Marshmallow development task then ran with three
matched Qwen3.5 9B conditions. The study used one seed and recorded filtered
and unfiltered execution, coverage, mutation and token counts. The two
non-test files matched the publisher's merged Git blobs and the evaluator
replaced the target test file with the submitted tests. Keep this study's
population separate from the untouched confirmation frame and from
signed-in Codex comparisons. [Measured development trial](../artifacts/research/2026-12-14/testgeneval-marshmallow-qwen35/review.json) · [Replay](../artifacts/research/2026-12-14/testgeneval-marshmallow-qwen35/REPRODUCE.md)

## What changes in our experiments

The current SWE-Skills-Bench paper reports little aggregate benefit, while the
WebDev study reports model-dependent losses and substantial token overhead.
These are author-reported findings, not independent reproductions. They support
testing whether a skill should activate. See the [redesign method](skill-improvement-method.md).

Future development experiments must distinguish:

1. **Content:** matched no-skill, pinned Karpathy-derived and candidate conditions.
2. **Routing:** natural discovery versus explicit injection, including tasks
   where the correct choice is not to activate the skill.
3. **Context cost:** length-matched irrelevant controls and component ablations.
   Preserve tools and auxiliary-file access unless that access is the declared
   intervention.
4. **Transfer:** other repositories, task families, supported environments and
   model/harness configurations. Keep population-specific effects separate;
   repeated attempts are not additional independent tasks.
5. **Reliability:** complete denominators, regressions, setup failures, timeouts,
   missing usage, partial outcomes and negative effects; paired uncertainty,
   task-level variation and costs alongside the primary outcome.

Choose practical effect thresholds, sample sizes, comparison families and
stopping rules before outcomes. Record incidental exposure: public previews,
task names, demonstrations and annotated examples were encountered during
this research. Treat those public materials as development-exposed; never use
them as proof of untouched evaluation. No task solutions or reference patches
were sought for candidate tuning, and none were imported into skill guidance.

Freeze candidates before holdout execution. Later changes require a new
candidate and new untouched evaluation material. Qualify runner and grader
integration separately for each model-trial lane before its first attempt.
Prerequisite controls and serial subjects follow the
[benchmark-only exception](benchmark-subject-policy.md).

## Reproducing source checks

`python tools/evaluate_external_benchmark_methods.py --check --json` checks
generated registry data and retained source-probe bundles offline. Historical
observations are checked against their own declarations; selected current
observations must match current definitions. This does not run an external
benchmark. New observations require a new run name and explicit observation
timestamp; previous evidence must remain unchanged.
