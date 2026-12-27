# External skill benchmark investigation

Start with the results for the kind of work you want to measure.

| Work | Evidence | Scope |
| --- | --- | --- |
| Python functions | [HumanEval+ and MBPP+](evalplus.md) | Paired single-response comparison on public subsets |
| Test generation | [TestEval](#testeval-for-python-test-generation) | Two public cohorts and [one revision opportunity](testeval-reference-feedback.md) |
| Project tasks | [SkillsBench](research-skillsbench-native.md) | One exposed task with the publisher verifier |
| Repository changes | [SWE-Skills-Bench](#swe-skills-bench-and-its-public-results) | Frozen cohort and execution prerequisites |
| Multilingual patches | [SWE-bench Multilingual](../artifacts/external-benchmark-integrations/swe-multilingual-v1/README.md) | 300 specifications, 27 reserved repositories, three native repair controls with two environments held |

A registered adapter or a successful reference control alone does not
establish an improvement in agent performance.

## SkillsBench: primary integration candidate

[SkillsBench 1.1](https://www.skillsbench.ai/blogs/skillsbench-1-1) publishes 87
native task packages across eight domains. Its paired conditions use the same
task and environment with and without curated skills; verifiers and withheld
oracles establish task outcomes. Invocation tracking distinguishes available
skills from skills actually read. The task roster, historical paper inventory
and live leaderboard configuration counts are different versioned objects.

There is evidence of industry adoption: [GitHub's June 2026 evaluation](https://github.blog/ai-and-ml/github-copilot/evaluating-performance-and-efficiency-of-the-github-copilot-agentic-harness-across-models-and-tasks/)
includes SkillsBench alongside broader engineering and terminal suites.
That is stronger evidence than the benchmark's own popularity claims; it does
not establish a universal certification standard for individual skills.

The highest published stable SkillsBench release is `v1.1`, resolved through
all GitHub release pages to `b63b7b2850226b6aa4fb5929a8c1ac7bc4d9a6af`.
Its root license is Apache-2.0, but bundled skills carry additional component
licenses. Review individual selected task/resource rights before redistributing.
Exact source acquisition is recorded in `skill-benchmark-source-review.json`.

The BenchFlow release reviewed on 2 October was `0.7.8`, pinned at
`6614f922ad49322386b9d6083a827a3d58126710`. On 30 October,
[PyPI's package API](https://pypi.org/pypi/benchflow/json) reported `0.7.11`
as the latest non-yanked stable release. SkillsBench v1.1 explicitly requires
the 0.6.x runner line in its README, project dependency and registry; both
0.7.8 and 0.7.11 fall outside that range. A newer runner therefore requires
compatibility qualification and a new protocol; silently mixing it with
historical leaderboard results would be invalid. The previously reviewed 0.7.8
runner pins LiteLLM 1.91.0. Resolve dependency/security compatibility before
execution. No upstream benchmark runner, task or oracle has been executed in
this review.

The 30 October native PyPI response has SHA-256
`9d5221750701569b0f25bad7071e33bcbfaf5887bc1ab9de489905f14f9a2e7b`;
the source-locked SkillsBench registry has SHA-256
`ade4beaad3092cdbe9870f54e6a3e222e71f53be3527ec539ae002e1d6e5f3be`. These
checks identify published versions and constraints; they do not test runner
compatibility or benchmark performance. The [recorded comparison](../artifacts/research/2026-10-30/skillsbench-currentness/result.json)
includes the source identities and range-membership results.

## SWE-Skills-Bench and its public results

The [primary paper](https://arxiv.org/abs/2603.15401) pairs software requirements
and pinned repositories with execution tests. The first review records a 404
for the paper's repository link. A subsequent review retrieved the publisher's
[code and results](https://github.com/ControllableModel/SWE-Skills-Bench/tree/4d3450d9216a590a8726fcb3604b5143daca776b)
and reproduced four comparisons of 980 matched requirements each. Across those
configurations the mean changes ranged from −0.29 to +0.76 percentage points.
See [archive verification and native controls](research-swe-skills-bench-archive.md).

### Verify the frozen development cohort

Run this from the checkout root to review the 12 tasks and 36 scheduled attempts.

```console
python tools/report_publisher_cohort.py --json
```

The report accepts copies of the reviewed preflight and source inventory at
other paths. Keep the original bytes intact. To independently check the
selected declarations, save the [publisher configuration](https://github.com/ControllableModel/SWE-Skills-Bench/blob/4d3450d9216a590a8726fcb3604b5143daca776b/config/benchmark_config.yaml)
as raw bytes outside the checkout and pass its path.

```console
python tools/report_publisher_cohort.py --publisher-config path/to/benchmark_config.yaml --json
```

The command checks the file digest before parsing. A successful replay adds
`publisher_declarations_verified` to the JSON. It compares pinned repositories,
setup, images, limits and every enabled grading stage in order, including commands,
timeouts and thresholds. It does not execute those commands, verify a running
image or score a model. A failed check exits with status 1.

Check `planned_order` before interpreting a subset. Its `position_counts`
arrays run from first to last. The entry `earlier_than[A][B]` counts tasks
where A is scheduled before B, even when another condition separates them.
The report groups tasks by their ordered evaluator levels and methods.
These counts describe the plan. Verify actual order separately from run records.

Across all 12 tasks each condition occupies each position four times. On
the three tasks with a build check before unit tests, the collection runs
last twice and the default never runs last. Keep the frozen schedule intact.
This imbalance limits conclusions about that subset, especially if warm
caches or resource contention could affect later runs.

### Historical dataset

The authors' earlier Hugging Face dataset at
`a111a9d9e53722c7aafd951830b459b08439f2da` contains 49 rows under declared MIT
terms. The 49 rows, the original paper's task counts, and the later archive's
matched comparisons refer to different populations. Results for this
collection require a new matched experiment.

A build admission verifies the declared command, its complete native output,
and the original build verdict. The pytest verifier reconciles console and
JUnit outcomes for every frozen case. A version-two inventory requires the
submitted-tree manifest and reconstruction receipt, including runs with no
skips. A declared candidate skip stays in the pass-rate denominator. The
aggregate verifier reads the sealed receipt and checks each admitted stage in
the publisher’s declared order. Its `--details` option includes the original
stage verdicts in stdout. [Native receipt formats](research-swe-skills-bench-archive.md)

## TestEval for Python test generation

TestEval measures whether generated Python tests execute and what code they
cover. On three public development tasks, the native evaluator reported
identical execution and coverage for matching and deliberately failing
assertions. It also reported zero execution and coverage for three tests
that passed under pytest with a different name and invocation form. Publish
the native metrics alongside independent checks of assertion outcomes.
[Benchmark paper](https://arxiv.org/abs/2406.04531) · [15 paired controls](../artifacts/research/2026-11-25/testeval-public-controls/result.json)

Across all 12 public pilot tasks, the publisher gave the same metrics to
exact, shape-only and incorrect assertions using the same calls. The exact
suites passed on the reference and detected all 24 controlled result faults.
The shape-only suites passed on the reference and detected zero. The
independent runner rejected all 12 incorrect suites on the reference. These
controls qualify the measurement method with authored tests.
[Public pilot grader review](../artifacts/research/2026-11-25/testeval-pilot-grading/review.json)

### Did the TDD guide improve generated tests?

**No advantage was established.** TestEval rated three TDD replies
executable, yet none passed the reference tests. No condition caught
both changes on any task. Against default guidance, nine comparisons
tied and three were unresolved. Against Karpathy, ten tied and two were
unresolved. Across all conditions, three reference runs had test errors
and two did not finish normally. None earned a pass.

Each row covers the same 12 public development tasks. The first four counts
refer to independent grading and generation. Publisher percentages average
only the measured replies. Token columns total all 12 requests and replies.

| Guidance | Reference passes | Both faults caught | Unresolved | Output limit | Publisher measured | Syntax | Executable | Lines | Branches | Input tokens | Output tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Default | 2 | 0 | 3 | 2 | 12 | 100.0% | 16.7% | 2.1% | 0.0% | 3,410 | 10,047 |
| Karpathy | 1 | 0 | 1 | 2 | 12 | 100.0% | 8.3% | 1.4% | 0.0% | 10,946 | 9,164 |
| TDD | 0 | 0 | 1 | 0 | 12 | 100.0% | 25.0% | 3.4% | 0.0% | 16,718 | 7,600 |

The primary check required a reference pass and failures on both altered
programs. Two controlled changes per task varied numeric results, boolean
outcomes or list ordering and contents. These checks supplement TestEval.
They do not estimate how often a test catches production defects.

The controller sent the public description and method signature without
the implementation. All 36 calls used Qwen3.5:9b through Ollama 0.40.26,
one reply, no tools, the same seed and a 1,536-token output limit. Four tasks came
from each difficulty level. Each of the six orders occurred twice. The only
change was the appended system guidance. The controller delivered each
reply verbatim, including truncated replies, in the frozen assignment order.
This is a local text-model pilot. It does not evaluate interactive agents
or establish a full-suite score.

A follow-up syntax check found a class named `Solution` in 22 replies even
though the runner supplied that class. This count includes nested definitions.
It does not show which class ran. The experimental guide now addresses
how to use an existing component and check runner inputs. The table covers
[the earlier TDD guide](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/286ae4629187b34f6fd164d728fc3e30ccd8c345/included/improved/skills/tdd-workflow-current/SKILL.md).
The second pilot below uses the revised guide.

Recompute the paired results from the [observations](../artifacts/research/2026-12-26/testeval-comparison/observations.json)
and inspect the [configuration and controls](../artifacts/research/2026-12-26/testeval-comparison/plan.json).
The command checks assignment order, grading plan consistency and arithmetic.
Raw responses and runtime captures stay private.

```text
python tools/summarize_testeval_pilot.py artifacts/research/2026-12-26/testeval-comparison/observations.json
```

### How did the revised guide perform on fresh tasks?

**No advantage was established on the second cohort.** The revision tied
default guidance on reference passes and used 24,785 total tokens against
14,514 for default. All eight replies that passed the reference also passed
both altered programs. The primary outcome tied on eight tasks against
default and nine against Karpathy. The other four and three comparisons,
respectively, were unresolved.

The runner supplied the component under test. Five revised-guide replies,
ten default replies and nine Karpathy replies declared a class with the
same name. One revised-guide reply and one Karpathy reply could not be
parsed. A declaration alone cannot tell us which code ran.

| Guidance | Reference passes | Both faults caught | Unresolved | Output limit | Publisher measured | Syntax | Executable | Lines | Branches | Input tokens | Output tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Default | 3 | 0 | 3 | 4 | 12 | 100.0% | 8.3% | 0.8% | 0.0% | 3,192 | 11,322 |
| Karpathy | 2 | 0 | 2 | 2 | 12 | 91.7% | 8.3% | 2.0% | 0.0% | 10,728 | 10,740 |
| Revised TDD | 3 | 0 | 1 | 2 | 12 | 91.7% | 8.3% | 1.3% | 0.0% | 13,500 | 11,285 |

The second pilot excluded all 12 earlier tasks and one earlier control.
It kept the selection seed, publisher snapshot, four tasks per difficulty,
balanced condition order, model and response budget. Each task had two
controlled changes, including changes to the resulting state for an
in-place operation. Compare conditions within each pilot. The tasks changed
between pilots, so comparing the two TDD rows cannot isolate the effect of
the revision.

Inspect the [tested guide](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/d1ba687ba233c06e2bc710afdf55b9e96630b6bf/included/improved/skills/tdd-workflow-current/SKILL.md),
[study settings](../artifacts/research/2026-12-26/testeval-followup/plan.json)
and [individual observations](../artifacts/research/2026-12-26/testeval-followup/observations.json).
Reproduce the assignment and results without running a model.

```text
python tools/select_testeval_tasks.py --followup --output .venv/testeval-next.json
python tools/select_testeval_tasks.py --followup --output .venv/testeval-next.json --check
python tools/summarize_testeval_pilot.py artifacts/research/2026-12-26/testeval-followup/observations.json
```

For grading, add `--followup` to both `prepare_testeval_inputs.py` and the
sealed `collect_testeval_submission.py --handoff` command. The cohorts
share verified evaluator files and wheels. Each uses its own task file.
The first cohort remains the default. Neither schedule authorizes a
model launch.

See the [reference feedback study](testeval-reference-feedback.md) for call observations,
a second turn and combined costs on this same cohort.

### Prepare or verify the public pilot cache

```text
python tools/prepare_testeval_inputs.py --output .venv/benchmarks/testeval-assets
```

The command verifies cached publisher inputs, Python wheels and the selected
public task projection. It retrieves missing inputs from their declared sources.
On success, stdout contains the profile digest, asset count and paths acquired
on that call. Invalid inputs return exit 1 and a diagnostic on stderr.

### Check final-message assignments

Keep condition names outside the grader. Before a public TestEval study, freeze
`design.json` in a controller directory under `.venv` and retain its SHA-256
independently. Use these four fields.

| Field | Value |
| --- | --- |
| `selection_sha256` | Digest of the verified selection file |
| `configuration_sha256` | Digest of shared settings including model, effort, runner, budgets and grader |
| `contexts` | Map from default, karpathy and collection to distinct digests of the intended instruction and tool inventories, including the empty baseline |
| `tasks` | Map from decimal task ID to `prompt_sha256` and `task_plan_sha256` for the exact request and frozen grader plan |

Record each launch in schedule order, including attempts that fail before
delivery. Save `ledger.json` with `design_sha256` and an `attempts` array.
Use all 36 positions in selection order, following each task's
`condition_order`. Each row contains integer `task_id`, `condition`,
`context_sha256`, `configuration_sha256`, `prompt_sha256`,
`task_plan_sha256`, `status` and `transcript_sha256`. Record observed
identities independently at launch. Never infer the actual condition from a score.

For `completed`, save the native records described below under `executions/01`
through `executions/36` by position and hash the exact transcript. A completed
turn can lack a final answer. For `not_started`, `setup_failed`, `timed_out`,
`interrupted` or `client_failed`, use a null transcript digest and retain
partial records separately. Keep the executions directory even if empty.
Freeze the ledger digest independently before analysis.

```text
python tools/audit_testeval_assignments.py --root <controller-directory> --design-sha256 <design-digest> --ledger-sha256 <ledger-digest>
```

The audit checks recorded assignments, native prompt and transcript bytes,
thread reuse and delivery counts. A consistent ledger can contain zero replies.
It cannot establish that the launcher reported the actual context, verify
the chronological order independently, admit execution or award scores.

### Grade a native final message

For a first-turn study, freeze the original publisher task, installed runner
and grader, prompt digest, comparison arms, and scoring rules before inference.
Keep the workspace-submission and final-message studies separate. The first-turn
study sends one test string to the publisher's overall evaluator. Its scope
covers that single response.

Use an admitted owned native runner. Save its exact request as `input.native`,
native process receipt as `process.json`, and JSON events as `transcript.jsonl`.
Use the native client's `--output-last-message` option to save
`last-message.native` in controller-owned state outside the subject workspace.
The collector checks the completed turn, process cleanup, frozen prompt digest,
and byte agreement between the last-message export and final transcript item.
It then seals a controller envelope for the existing publisher and independent
reference and defect graders.

```text
python tools/collect_testeval_reply.py --plan <task-plan> --baseline <baseline> --execution <native-records> --prompt-sha256 <frozen-digest> --defects <fixture-dir> --assets <assets-dir> --runtime <runtime-plan> --output .venv/reports/testeval-reply
```

Use the paths and digest from the frozen study. Keep the execution records and
new output directory under the controller's `.venv`. The collector can create
missing parent directories for a new capture after it verifies the reply.
Exit 0 means every planned stage produced a measurement. Exit 1 means either
an incomplete measurement with `ok` true or a collection error with `ok` false
in the JSON result. Retain the delivery receipt, original grader result, and
independent reference and defect results.
[Publisher evaluation instructions](https://github.com/LLM4SoftwareTesting/TestEval/blob/6f67dee71de6ccda1767b8c219a93f4ae0a7ce90/README.md#run-your-own-pipeline)


### Recompute a retained grade

```text
python tools/grade_testeval_submission.py --plan <task-plan> --capture <capture-record> --check <stored-grade>
```

Use the capture record alongside its retained native reports. The grader prints
validated observations as JSON, including inconclusive measurements. With
`--check`, the command reports a difference on stderr and exits 1.

### Inspect a completed turn before grading

A completed native turn can consume its output budget without delivering a final
message. Inspect the native process and transcript using the frozen request digest.

```text
python tools/inspect_testeval_reply.py --execution <native-records> --prompt-sha256 <frozen-digest> --turn-output-budget 32
```

Use the budget declared for the whole turn. Omit the option if the study has no
turn-level token budget. The inspector checks the request, process closure and
transcript. When a final reply exists it checks the exact CLI export. It reports
delivery separately from usage below, at or above the declared budget, or reports
unavailable usage. A successfully inspected missing reply is an ungraded outcome.
When a turn makes several requests, the CLI's total usage covers the turn. Validate
any per-request limit with independent backend evidence.

On the qualified local Ollama setup, 16- and 32-token model limits stopped native
chat at the configured counts. The Responses streams reported completion at those
counts. A single Codex CLI request reached 32 output tokens with an empty final
export. These controls establish delivery and budget behavior for the recorded
configuration. [Native output budget evidence](../artifacts/research/2026-11-26/native-output-budget/observations.json)

For a private Ollama trial, use the pinned publisher manifest and its verified
blob cache to build a separate model store before starting the local server.

```text
python tools/stage_ollama_model.py --model qwen3:4b --manifest <pinned-manifest> --manifest-sha256 <digest> --cached-blobs <blobs-directory> --output .venv/benchmarks/local-model
```

The output parent must exist. The stage verifies every blob and writes the
manifest after the copies pass. Ollama updates blob timestamps when deriving
models, so use the staged store for that operation. The live isolation control
reproduced both derived model identities while preserving the shared weight's
file identity, byte count and modification time.

## Additional editing and library benchmarks

[Aider Polyglot](https://aider.chat/2024/12/21/polyglot.html) tests edits
across six languages. The [pinned inventory](https://github.com/Aider-AI/polyglot-benchmark/tree/7e0611e77b54e2dea774cdc0aa00cf9f7ed6144f)
contains 225 exercises, including 34 in Python. Use the same editing format,
test feedback, retry limit and language runtimes for all conditions. Report
first-attempt success separately from eventual success.

[BigCodeBench](https://github.com/bigcode-project/bigcodebench/tree/09dd993f46c3fbf3a799465bb96d524edcb0b199)
tests function generation with library calls. Keep the 1,140-task full set
and 148-task Hard subset separate. Pin the Complete or Instruct prompt
format and qualify the publisher dependencies and evaluator on the same
image before comparing guides. Neither inventory is a measured result.

## Do not rely on benchmark reputation alone

[OpenAI's February review](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/)
identified contamination and flawed tests in SWE-bench Verified. Its
[July review](https://openai.com/index/separating-signal-from-noise-coding-evaluations/)
then estimated that roughly 30% of SWE-bench Pro tasks were broken and withdrew
its earlier recommendation. A newer or widely reported suite still needs
prompt/test agreement, meaningful coverage, known-good controls and resistance
to reward hacking. Record disputed tasks; do not remove inconvenient failures
after seeing model results.

Integration must preserve pinned tasks and independent outcomes, keep oracles
and verifiers outside solver access, review actual container isolation, and
record every attempt. Freeze category and task selection before evaluation.
For new comparisons use [the same Muse deployment](muse-benchmarks.md)
without skills and with one specified guide. Hold effort, tools, feedback
and output limits constant. Distinguish unavailable resolved model identity, actual skill
invocation, input/output/cache usage, infrastructure failures and task failures.
Use task-level paired uncertainty across repetitions; do not publish only the
best run. Include new owner-inspired cases and untouched holdouts so public
benchmark performance is not the sole quality claim.

The published v1.1 registry pins task commit
`55bfe693f2a19f6b2f29aca3f54fe98b9d994668`. All 87 task content digests were
independently recomputed and matched. The registry's exact runner range is
`>=0.6.3,<0.7`; both inspected 0.7.x versions are outside it. These are identity checks, not
correctness, security or license clearance. Most tasks request public networking.

Before reading engineering task prompts, skills or verifiers, the 23 primary
software-engineering/cybersecurity tasks were split deterministically into
12 development and 11 holdout tasks, stratified by category. The seed, algorithm,
task IDs and hashes are recorded in `skillsbench-engineering-partitions.json`.
Holdout semantics remain unread; public metadata exposure does not establish
that the model itself has never encountered the public benchmark.

The development parallel-TF-IDF verifier has an independently reviewed empty-
output acceptance defect: it zips result lists without checking their lengths.
Its speed checks use one ordered observation, and candidate imports share the
verifier process. Preserve the upstream test and report corrected grading under
a new protocol with known-bad controls and external expectations/clocks.
See `research-parallel-search-benchmark.md`. No task or model run is scored yet.

A second development task, `python-scala-translation`, has a Dockerfile that
copies a near-identical Scala implementation into the image, and its verifier
can report a pass after a simulated nonzero test exit. The [source-bound review](research-skillsbench-scala.md)
records the controls and their limits. No Scala task or model run was scored.

For the development task `dialogue-parser`, the upstream test module accepted
a derived output-only fixture without the required parser and with an unrelated
DOT edge. The [controlled review](research-skillsbench-dialogue.md) also
records the original fixture failure and a negative visualization control. It
does not report a benchmark-harness or model score.

For `fix-visual-stability`, a [real-browser control](research-skillsbench-visual.md)
shows that the theme-flicker predicate accepts an inert script containing its
keywords. This tests one predicate, not the complete task or a model run.

Remaining qualification: component rights, current-runner compatibility,
trusted oracle/verifier isolation, controls and actual paired trials. Do not
pool a corrected protocol with historical leaderboard results.

For `flink-query`, a [controlled comparison](research-skillsbench-flink.md)
shows that duplicate output rows are not detected by the upstream set-based
check. It does not run Flink or score a model.

For `simpo-code-reproduction`, a [controlled verifier review](research-skillsbench-simpo.md)
shows that regenerated output is not reloaded before its numerical comparison.
It does not run the training task or score a model.

## SKILLRET test split

On 4,392 synthetic requests over the publisher's 6,006 skills, the collection
ranker achieved 0.69053 nDCG@5 against 0.49315 for full-text BM25. It retrieved
every labeled skill in the top five for 58.04% of queries. See the
[paired results, losses and replay instructions](../artifacts/research/2026-12-18/skillret-test/README.md).

### How many results should I review?

For a task that needs several skills, check each part of the request before
settling on a guide. Even the first ten results contained all three labeled
skills for only 160 of 546 three-skill requests.

The four result columns count requests where the shortlist included
**every** labeled skill. This exploratory breakdown uses the same frozen
rankings.

| Labeled skills | Requests | BM25 top 5 | Collection top 3 | Collection top 5 | Collection top 10 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 2,143 | 1,384 | 1,624 | 1,693 | 1,795 |
| 2 | 1,703 | 285 | 593 | 752 | 926 |
| 3 | 546 | 9 | 50 | 104 | 160 |

Use `find --task` with `--limit 10` in the checkout to review a longer list.
In a recent installed library, use `--limit 5`, then add `--offset 5` if
`more` is true. Search separately for a missing requirement. This study
did not evaluate follow-up searches.

### Which relevant results changed?

At five results, the collection found 1,547 labeled query–skill pairs missed
by BM25. BM25 alone found 38. Eleven queries exchanged relevant skills
without changing recall. See [which results changed](../artifacts/research/2026-12-18/skillret-turnover/README.md)
for the paired counts and verification commands.

This comparison measures retrieval. Whether agents use those skills effectively
requires separate controlled task trials.
