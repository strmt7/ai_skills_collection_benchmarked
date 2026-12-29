# Does Muse benefit from a skill?

**Latest Python comparison.** On [24 fresh tasks](../artifacts/research/2026-12-29/screened-python-results/README.md),
a single changed answer accounts for a 4.17 point HumanEval+ gain.
MBPP+ tied despite a repeated win and a repeated loss. MBPP base-only
accuracy fell 8.33 points. These results do not support automatic use.

Compare **Muse without skills** with **the same Muse given one relevant guide**.
Each row measures one kind of task. A gain of five percentage points means five
more successes per hundred matched tasks. Small samples have coarse resolution.
One changed answer moves a four-task result by 25 points.

[AIME 2025 results](../artifacts/research/2026-12-26/muse-aime/README.md) ·
[AIME 2026 results](../artifacts/research/2026-12-27/muse-aime26/README.md) ·
[Task selection](#development-samples) · [Full AIME 2025 protocol](#aime-2025-protocol) ·
[Research](#which-benchmarks-are-worth-running) · [How to verify a gain](benchmark-validity.md) ·
[Which trials used a packaged guide?](skill-effectiveness.md)

![Muse pass rates and counts of shared passes, guide-only passes, baseline-only passes and shared failures](muse-comparison.svg)

Read the four counts from left to right. **Both pass** leaves no room
for an additional pass. **Skill only** shows gains. **Baseline only**
shows losses. **Both fail** identifies work that neither condition solved.
Equal percentages can hide changes on individual tasks.

**AIME 2026 tied at 53.33%.** Both conditions received the same explicit
integer-only instruction. Each scored 16/30, with two guide-only passes
and two baseline-only passes.
The [study plan](muse-aime-2026.md) set a threshold that this result missed.
We scored one full replacement after an interruption. The first two
problems may have been seen before.

**AIME 2025 measured exact match.** On the full 30-problem split under
local settings, Muse passed 10 without guidance and 17 with it. All nine
guide-only passes had baseline replies whose last digit sequence matched
the answer key. The [format analysis](../artifacts/research/2026-12-26/muse-aime/README.md#what-changed-in-the-replies)
explains why this cannot establish a reasoning gain.

The [coding and reasoning sample](../artifacts/research/2026-12-26/muse-pairs/README.md)
recorded 40 ties. On IFEval, the [first guide](../artifacts/research/2026-12-26/muse-ifeval/README.md)
lost one pass. The [second guide](../artifacts/research/2026-12-26/muse-ifeval-followup/README.md)
gained one and lost one on a different set of prompts. Compare the bars
within a row. The two IFEval rows do not rank the guides against each other.

Only 24 of the 140 pairs in the chart above tested text matching a portable
maintained guide. Each guided request included the text directly. None exercised
installation or discovery. See the [delivery audit](skill-effectiveness.md).

**Installed Python guide.** On [24 different tasks](../artifacts/research/2026-12-27/muse-python-transfer/README.md),
HumanEval+ tied at 91.67% (11/12). MBPP+ rose from 66.67% (8/12)
to 75.00% (9/12). The one additional pass merits a larger study.
The controller supplied the installed guide directly. Discovery and
the effect of changing the delivery format remain untested here.

**Python library calls.** The same guide cleared the development threshold
on [32 BigCodeBench Complete tasks](../artifacts/research/2026-12-28/muse-library-results/README.md).
It gained three passes on NumPy or pandas tasks and one net pass on
other libraries. All six changes occurred when the guide came first.
Order and task differences remain confounded. Validation is pending.
The [reverse-order check](#repeat-bigcodebench-in-the-opposite-order)
keeps the original 32 tasks in development. The [repeat stopped](../artifacts/research/2026-12-28/library-order-interruption/README.md)
during request 36. No answers from it were graded.

![Library tasks with and without the guide](../artifacts/research/2026-12-28/muse-library-results/comparison.svg)

On [one SWE-bench Multilingual issue](../artifacts/research/2026-12-27/muse-repair/README.md)
neither condition solved the problem. Without guidance the replacement
left the code unchanged. With guidance the edit applied but failed the same
test as the original. The chart excludes this single execution rehearsal.
On [seven more issues](../artifacts/research/2026-12-27/muse-navigation/README.md)
with one round of source lookups, unguided Muse solved 1/7 and guided
Muse solved 0/7. One guided edit broke a previously passing test.
The [study protocol](muse-navigation.md) separates lookups from repair.
On [four PHP-CS-Fixer issues](../artifacts/research/2026-12-27/muse-transfer/README.md),
Muse solved 1/4 without guidance and 0/4 with a revised guide. Keep
these separate. The project, guide and task mix changed together.

In the [installed guide replay](../artifacts/research/2026-12-27/muse-installed/README.md)
on the same four issues, Muse selected the test-driven guide four times.
Without skills it solved 1/4. With two installed choices it solved 0/4.
Three guided edits failed to apply. This [different protocol](muse-installed.md)
reused the same issues and adds no confirmation tasks.

The [early search comparison](../artifacts/research/2026-12-27/muse-lookup/README.md)
offered one guide before source lookup on the same four issues. Each
condition had three applicable edits. Both solved the same one of the
two fully scored pairs. One parser inventory omitted a case and a
second log contained non-UTF-8 data. **Two pairs remain incomplete.**
The study cannot establish a gain.

To recheck the chart and see all four paired outcomes, run
`python tools/muse_scorecard.py --all-studies --check --json`.
The original six-row report remains available without `--all-studies`.
Use `python tools/muse_scorecard.py --python-transfer --check --json`
for the [separate Python chart](../artifacts/research/2026-12-27/muse-python-transfer/comparison.svg).
Use `python tools/muse_scorecard.py --library-functions --check --json`
for the BigCodeBench comparison.

[Compare results by scheduled request order](muse-order.md) for all 196
pairs in these three charts. Each task contributes once. This excludes
repair studies and the interrupted BigCodeBench repeat. Run
`python tools/muse_scorecard.py --order --check --json` to reproduce
the table. The `by_first_condition` key names the first scheduled
request. Wins always favor the guide.

## How sensitive are the Python gains?

The [revised Python comparison](../artifacts/research/2026-12-28/revised-python-results/README.md)
used 12 distinct tasks per dataset and two attempts per condition on each
task, once in each request order. The rates below average those attempts.
A repeated win means the guide beat the baseline on the same task in both
orders. The last column shows how the average change varies when omitting
one task at a time, keeping both orders together.

| Tests | Without guide | Explicit guide | Change in points | Repeated wins | Range after one omission |
| --- | ---: | ---: | ---: | ---: | ---: |
| HumanEval+ | 91.67% | 100.00% | +8.33 | 1 | 0.00 to +9.09 |
| MBPP+ | 50.00% | 62.50% | +12.50 | 2 | +4.55 to +18.18 |
| MBPP base only | 100.00% | 91.67% | −8.33 | 0 | −9.09 to −4.55 |

The HumanEval+ gain disappears without one task. MBPP+ retains a gain
despite one loss in one order. The base-only regression also persists.
The base and extended rows use the same MBPP answers. These ranges
describe sensitivity to individual tasks. They provide no confidence
level or estimate of future performance.

Run `python tools/report_muse_python_order.py --revised --check --json`.
The `task_sensitivity` section derives these diagnostics after the original
study and grade checks. A win or loss once means a tie in the other order.
A reversal means one win and one loss. Two ties can include both passing
and failing answers. Leave out `--revised` to review the earlier guide
on its own sample. The samples differ, so subtracting their gains would
not isolate the effect of revising the guide.

The [frozen discovery check](../artifacts/research/2026-12-28/revised-python-controller/review.json)
offered no guide on these 24 requests. This measured explicit delivery.
A separate trial must compare automatic selection with the same model
without the library and retain every missed or mistaken offer.

## How to read the comparison

- **Without skills** receives the task and output contract in a fresh request.
  **With a skill** receives the same request with one guide prepended. No
  conversation history, developer memory, test cases, solutions or tools are
  attached to the charted trials. Examples already present in an original
  prompt remain intact.
  We verified recorded messages and cache accounting for the [first 110
  pairs](../artifacts/research/2026-12-26/muse-isolation/README.md) and
  [30 additional pairs](../artifacts/research/2026-12-27/muse-aime26/isolation.json).
  These checks cannot certify server-side erasure.
- A win means only the guided reply passed. A loss means only the baseline passed.
  The change in percentage points is 100 × (wins − losses) / matched pairs.
  Report ties too. If no pair is complete, the percentage is pending.
- A truncated reply is scored as delivered. A transport or grader failure stays
  unresolved. Show measured and assigned counts. For incomplete samples, the
  JSON gives the range if every unresolved pair were a loss or a win. This
  conservative range describes missing data. It does not measure statistical
  uncertainty. AIME and IFEval withhold scores until every response is
  available. Replace `summarize` with `progress` to check missing positions,
  complete pairs, costs and truncations without seeing interim grades.
- Report input and generated token counts separately. Elapsed time includes
  local serving effects. Queueing, caching and other work can affect speed.
  No speed conclusion follows from a single run on a shared machine.
- These tests measure **direct guidance**. They cannot establish autonomous
  discovery, tool use, an agent's ability to finish a project, general
  intelligence, or transfer to a different deployment.

## Development samples

In the sample below, each task gets one response per condition. The leading condition alternates
within each family, with opposite starting orders for adjacent families.
The frozen requests use high reasoning effort (`xhigh`), a 4,096-token
generation limit including reasoning, no streaming and one user message.
No second model writes, selects or grades answers. The sampling parameters
left to the shared profile are unchanged across conditions.

| Task | Selection | Primary score |
|---|---|---|
| Python function generation | [EvalPlus](https://evalplus.github.io/leaderboard.html), 12 previously exposed HumanEval+ and 12 MBPP+ sequence tasks. Same task IDs as the [earlier pilot](evalplus.md). | Pass both native splits after publisher extraction. Show raw modules and base-only results separately. |
| Arithmetic word problems | [GSM8K](https://github.com/openai/grade-school-math/tree/3101c7d5072418e28b9008a6636bde82a006892c), four test rows | Match the first marked number using the [publisher's extraction rule](https://github.com/openai/grade-school-math/blob/3101c7d5072418e28b9008a6636bde82a006892c/grade_school_math/dataset.py). |
| Deduction, arithmetic expressions and object tracking | [BIG-Bench Hard](https://github.com/suzgunmirac/BIG-Bench-Hard/tree/9ee07bd481feebf959a6b59d61ea57bdcf30964d/bbh), four distinct rows from each named task | Exact target after trimming surrounding whitespace. No second choice, partial credit or answer repair. |

The programming intervention is the [published Python guide](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/9eed3a7defd688f8933a85a76fde53b3845ce9a7/included/improved/skills/python-ordered-work/SKILL.md).
For the other four families, the [experimental guide](../benchmarks/agent-effectiveness/development/muse-reasoning-v1/check-a-derived-answer/SKILL.md)
asks the reader to keep track of the target and check a conclusion against its
premises. It is separate from the catalog. For each file, take the first four
zero-based row numbers ranked by SHA-256 of `derived-answer-v1/<filename>/<row>`.
Selection is independent of task content, guide text and outcomes.
These are zero-shot development subsets with custom delivery instructions.
They do not reproduce the full leaderboards or qualify as untouched tests.

## Which benchmarks are worth running?

The review below distinguishes task sets from scoring tools and published
indices. Versions reflect the sources consulted on 26 December 2026.

### What the major reports measure

[Artificial Analysis Intelligence Index v5.1.1](https://artificialanalysis.ai/methodology/intelligence-benchmarking)
weights four areas equally. The percentages below are **weights**, never
accuracy targets.

| Area | Evaluations and share of the whole index |
|---|---|
| Knowledge work | AA-Briefcase v1.1 (15%), AutomationBench-AA v1.5 (5%), GDP.pdf v1.1 (5%) |
| Coding | FrontierCode-AA 2.0 (15%), Terminal-Bench 4.1 (10%) |
| Science | FrontierPhysics (10%), Terminal-Bench-Science 0.1 (15%) |
| General | AA-Omniscience v1.1 (15%), HLE-Diamond (10%) |

The separate [Coding Agent Index v2.1](https://artificialanalysis.ai/methodology/coding-agents-benchmarking)
averages FrontierCode-AA 2.0, Terminal-Bench 4.1 and SWE-Atlas-QnA-AA equally.
Repository changes, terminal execution and understanding a codebase deserve
separate rows. Some components use grading models or private inputs. For
example, [AA-Omniscience Public v1.1](https://huggingface.co/datasets/ArtificialAnalysis/AA-Omniscience-Public-v1.1)
offers 300 questions distinct from the 3,000-question full evaluation, and
its protocol calls for a model judge. Neither index is a Muse score.

[Stanford's AI Index](https://hai.stanford.edu/ai-index/2026-ai-index-report/technical-performance)
reviews trends and problems with evaluation validity. [HELM Capabilities](https://crfm.stanford.edu/2025/03/20/helm-capabilities.html)
instead specifies scenarios, prompts and metrics. [Hugging Face's Open LLM
Leaderboard](https://huggingface.co/docs/leaderboards/en/open_llm_leaderboard/about)
documents IFEval, BBH, MATH, GPQA, MuSR and MMLU-Pro. Reproducing its normalized
scores also requires its exact harness settings. A benchmark title alone is
insufficient.

[OpenAI's reporting](https://openai.com/index/introducing-gpt-5-2/) separates
tool access and task variants. Its [later report](https://openai.com/index/introducing-gpt-6-2-astra-sol/)
also distinguishes workflow measures. [Anthropic's tables](https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6)
separate task categories and use different units including percentages,
ratings and index scores. [SkillsBench](https://www.skillsbench.ai/) is
particularly relevant here. It shows skill effects by domain and task time.
Adopt those distinctions and preserve negative changes. No outside model
is a reference score for this study.

### Expansion order

| Priority | Measure | Ready when |
|---|---|---|
| 1. Instruction following | [IFEval](https://github.com/google-research/google-research/tree/b58316bfe718ba898b4a6f332624186b17140061/instruction_following_eval). Show strict all-constraints-per-prompt accuracy and strict individual instruction accuracy separately. | Extend the [three-constraint sample](#ifeval-protocol) after verifying language detection and remaining instruction types. |
| 2. Code editing and test writing | [LiveCodeBench](https://livecodebench.github.io/) by date and task, [Aider Polyglot](https://aider.chat/2024/12/21/polyglot.html) by language and [TestEval](testeval-reference-feedback.md) by fault detection. | Verify native tests, dates, licenses and fresh sandboxes. Hold the same attempts, public feedback and edit tools fixed. Measure compilable submissions separately. |
| 3. Structured tools and long tasks | [Berkeley Function Calling Leaderboard](https://gorilla.cs.berkeley.edu/blogs/8_berkeley_function_calling_leaderboard.html) for argument structure and relevance. [Terminal-Bench](https://www.tbench.ai/) and SkillsBench for task resolution. | Prove calls execute in isolation. Use inert fixtures, separate verification, fresh state and resource caps. Evaluate natural skill discovery separately from direct injection. |
| 4. Knowledge, reasoning and transfer | [MMLU-Pro](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro) by subject, [MATH-500](https://huggingface.co/datasets/HuggingFaceH4/MATH-500) by problem type and [ARC-AGI-2](https://arcprize.org/arc-agi/2) for grid tasks. | Confirm permitted use, objective format and equivalence checks. Keep abstentions visible. Skip tasks outside the approved scope. Don't apply coding advice to unrelated questions. |
| 5. Real repository and office work | [SWE-bench](https://www.swebench.com/) and independently verified document or spreadsheet workflows. | Require artifact checks and reference controls. Audit test validity and previous exposure. [OpenAI's review](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/) documents false rejections and contamination risks. |

### Can we test review requirements separately?

[SWE-Gate](https://arxiv.org/abs/2609.04167) reports functional success,
review constraint satisfaction and their intersection. Our [offline
inventory and split check](../artifacts/research/2026-12-27/swe-gate/README.md)
found 303 task IDs but 292 distinct faulty patches. Keep related tasks
together when separating development from confirmation. This candidate
remains on hold pending release checks and native grading controls.

### Which tools fit?

- [EleutherAI's evaluation harness](https://github.com/EleutherAI/lm-evaluation-harness)
  and [Google DeepMind's gBench suite catalog](https://github.com/google-deepmind/gbench/blob/main/docs/eval-suites.md)
  help check prompts, answer formats, repetitions and scorer dependencies.
  [Simple Evals](https://github.com/openai/simple-evals) is another reference
  for academic tasks. No provider client is needed to compare scorer behavior.
- [Inspect](https://inspect.aisi.org.uk/) separates evaluation components.
  [Harbor](https://docs.harborframework.com/core-concepts) packages an
  environment and verifier with the task. Reuse verified scoring code where
  possible. Do not let a framework launch its own model or judge.
- A [public LiveBench harness](https://github.com/LiveBench/LiveBench) includes
  examples and a demo. Some suites have extra judging requirements. A demo
  run earns no official score. [Scale SEAL](https://scale.com/blog/leaderboard)
  illustrates the value of independent expert evaluation where automated
  checks are insufficient.

### AIME 2025 protocol

This plan fixes the test set, skill and reporting rules **before the first
AIME model request**. It uses all 30 problems in the [published test
split](https://huggingface.co/datasets/math-ai/aime25/tree/563bb8404243c5f09de6ec262f2db674fe5bce9b)
in file order. No sampling, author-written tasks, examples, tools, retries
for better answers or model judge. The [reasoning guide](../benchmarks/agent-effectiveness/development/muse-reasoning-v1/check-a-derived-answer/SKILL.md)
already existed before this study. It remains unchanged.

Use the [EleutherAI task template](https://github.com/EleutherAI/lm-evaluation-harness/blob/65a25f43a712bceced763bcb2a1e31e16936253f/lm_eval/tasks/aime/aime25.yaml)
verbatim for the baseline. For the other condition, prepend the guide
bytes and two newlines. Alternate which condition goes first, starting
without a skill. Both get a fresh request and the same Muse settings.
Grade the delivered text, including truncated replies, with the original
[process_results function](https://github.com/EleutherAI/lm-evaluation-harness/blob/65a25f43a712bceced763bcb2a1e31e16936253f/lm_eval/tasks/aime/utils.py).
Report exact matches out of 30 per condition, the percentage-point change,
wins, losses, ties, token counts and truncations. Report any interruption
separately. A missing reply prevents a complete score.

Analyze once after collection. Split ties into both correct and both
incorrect. Report each condition's total input and generated tokens.
Keep timing descriptive because the host is shared. Each net win moves
this score by 3.33 points. The fixed alternating order balances starts
but is not randomized. One draw per condition cannot separate sampling
variation from a guide effect. Do not infer statistical significance,
repeatability or transfer from this run.

**Local protocol differences.** This uses one chat message and the shared
Muse decoding defaults with a 4,096-token cap including reasoning. The
harness configuration specifies greedy generation, stop strings and a
32,768-token cap. Its generation settings are not applied here. This is
a full public split under a local protocol. Public exposure and training
overlap are unknown. No leaderboard equivalence or claim of general
intelligence follows.

The private plan SHA-256 is
`1a59dcb831d191900d32b97ec6fb0cf8486897dd03c517934e1fed9ec3a2eae0`.
It binds all 60 requests, settings, source hashes and condition order.
The [controller](../tools/muse_aime.py) pins each asset independently.
Put the original `test.jsonl`, `aime25.yaml` and `utils.py` from the linked
revisions in one private folder. Use a fresh study directory and the
[private collection procedure](#offline-replay) between commands.

```powershell
python tools/muse_aime.py --assets $inputs --directory $study freeze --model-file $modelFile
python tools/muse_aime.py --assets $inputs --directory $study summarize --plan-sha256 $planHash --responses $responses
```

### IFEval protocol

The [strict instruction-following comparison](../artifacts/research/2026-12-26/muse-ifeval/README.md)
uses a separate [writing guide](../benchmarks/agent-effectiveness/development/muse-ifeval-v1/deliver-to-spec/SKILL.md). Of 541 original
prompts, 57 contain three instructions. Excluding language and English
case checks that rely on language identification leaves 40. Take the 12
lowest SHA-256 digests of `parallel-constraints-v1/<original key>`. Alternate
the leading condition, starting without guidance. The guide was fixed
before inspecting the selected prompts. No answer influenced selection.

The [follow-up](../artifacts/research/2026-12-26/muse-ifeval-followup/README.md)
takes **all 28 remaining eligible prompts** in that same
order. It uses a [shorter writing guide](../benchmarks/agent-effectiveness/development/muse-ifeval-v2/budgeted-writing/SKILL.md)
that asks the writer to reserve space for the complete answer. The
follow-up plan SHA-256 is
`99efbf19ed0f106c179166807cd47775218b2381bdf4ce59a82956d60c138f1e`.
These are different cohorts. Compare conditions within each cohort only.
Neither run covers the full IFEval benchmark.

The primary unit is the prompt. A single missed instruction fails it.
Also report the fraction of requirements met per condition, out of 36
in the pilot and 84 in the follow-up. They are clustered within prompts.
These checks do not grade factual accuracy
or usefulness. The native scorer always receives the original prompt,
even for the condition that received a guide.

In a [full-split scorer check](../artifacts/external-benchmark-integrations/ifeval-strict-v1/README.md),
the fixed reply `12345` passed 96 of 541 prompts, including 17 where a
language detection error counted as success. It passed none of the 40
prompts above. Keep compliance and answer quality separate.

For private replay, use the [pinned source directory](https://github.com/google-research/google-research/tree/b58316bfe718ba898b4a6f332624186b17140061/instruction_following_eval).
Place `data/input_data.jsonl`, `evaluation_lib.py`, `instructions.py`,
`instructions_registry.py` and `instructions_util.py` together in a fresh
asset directory. Use the English tables from the [NLTK data inventory](https://github.com/nltk/nltk_data/blob/550b6625bcef1f2abff2ff770a5a0d272c9c6b2a/index.xml)
under `tokenizers/punkt_tab/english` below the resource root. The
[controller](../tools/muse_ifeval.py) verifies the files and versions of
the four direct packages before loading the original scorer from a
temporary directory. The private environment used Python 3.14.11,
`absl-py==2.5.1`, `langdetect==1.0.9`, `nltk==3.10.4` and
`immutabledict==4.3.1`. No dependency is required to read the report.

Use the [same private collection protocol](#offline-replay) as for
reasoning, with the original user message and the numbered metadata
and response files. Run the following in separate processes, with the
authorized collection step between them. The default is the pilot.
For the follow-up, insert `--cohort followup` before both `freeze` and
`summarize`, using separate private paths for each cohort.

```powershell
python tools/muse_ifeval.py --assets $inputs --tokenizers $resources --directory $study freeze --model-file $modelFile
python tools/muse_ifeval.py --assets $inputs --tokenizers $resources --directory $study summarize --plan-sha256 $planHash --responses $responses
```

## Before claiming improvement

Diagnose failures by general mechanism, such as lost state, incomplete
verification or incorrect routing. Revise the procedure away from the test
items. [Systematic skill evaluation](https://developers.openai.com/blog/eval-skills)
also separates observable behavior from final correctness. Freeze a new
candidate and a fresh sample before another comparison. Retain the previous
version and its losses.

For confirmation, preregister practical gains and acceptable regressions
per task family, task-level sample size and power, resource ceilings and
stopping rules. Use paired intervals, clustering where related tasks share
a source, and multiplicity correction across primary claims. Keep public
development items out of confirmation. Repeated answers, extra splits and
alternate extraction rules do not increase the independent task count.

### Final benchmark coverage

The final assessment requires **at least 2,000 distinct tasks from at
least four established external benchmarks**. One matched task gives
one observation, even though it takes at least two model responses.
Power each claim separately and enlarge samples where needed. Choose
guidance for task quality. Token use and latency are diagnostic only.
Keep the same output budget in both conditions.

1. Choose original, independently published tasks with a reproducible
   native grader and appropriate usage rights. Cover different kinds of
   work. Consider [SWE-bench](https://www.swebench.com/) for repository
   repair, [LiveCodeBench](https://livecodebench.github.io/) for dated
   programming tasks, [IFEval](#ifeval-protocol) for instruction following
   and [MMLU-Pro](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro) for
   reasoning by subject. These are candidates. Each still needs a qualified
   task population and scoring path.
2. Freeze the suite revisions, selection rule and disjoint task identities
   before opening held-out content. Exclude local or rewritten tasks,
   development items, reference controls and known overlaps. Check for
   aliases, translations, near duplicates and shared repositories. Keep
   related items in one partition and account for clustering. Never drop
   a valid loss or fill a gap with an easier item.
3. Use the same Muse deployment, one fresh request history per condition
   and identical task instructions. Verify all attempts and grade with
   the original evaluator. Report each suite's percentages, wins, losses,
   ties, uncertainty and unresolved work separately. A task count is
   neither an intelligence index nor proof that any guide helps.

#### How many distinct tasks remain?

The [offline publisher inventory](../artifacts/research/2026-12-28/publisher-population/README.md)
has 4,292 rows across six families. After the [matched Python allocation](../benchmarks/agent-effectiveness/development/muse-python-procedure/README.md)
and all previous exclusions, at most 4,051 distinct inputs remain.
Two BigCodeBench IDs share one prompt. Removing both leaves 4,050
rows. The overlap screen holds 194 more for review, leaving 3,856 candidates. The [restricted BigCodeBench
runtime](../artifacts/research/2026-12-29/publisher-bigcodebench/README.md)
removes another 876, leaving **2,980 candidates**. None has confirmation
credit. Check rights, related tasks and native grading before enrollment.

The [draw tool](../tools/draw_muse_sample.py) automatically excludes
development tasks, four controls and four tasks with duplicate test
method names. Use `--withhold` for additional restrictions. The eight
[publisher reservations](../data/muse_publisher_reservations.json) may
also appear once each in that list. Reproduce earlier draws at their
original revisions. Freeze new plans against the current exclusions
before inference.

#### Register the comparison before inference

Keep development observations in the skill's review history. Use them
to propose a general change, state what could go wrong and test that
mechanism independently. Use a fresh population for the next comparison.
Once a result informs an edit, its tasks cannot confirm that edit.
The checker excludes **479 reserved IDs** at registration and again
during final review. The [development inventory](../data/muse_development_tasks.json)
covers 370 tasks with [exact source fingerprints](../data/muse_development_content.json).
The eight later reservations, 24 [screened tasks](../benchmarks/agent-effectiveness/development/muse-python-screened/allocation.json)
and 48 [matched tasks](../benchmarks/agent-effectiveness/development/muse-python-procedure/allocation.json)
bring the fingerprint count to 450. This includes the full HumanEval+
group that [failed qualification](../artifacts/research/2026-12-29/procedure-qualification/README.md).
Three earlier allocations add
29 ID exclusions, including aliases. These
counts measure different things. See the [source records and ID conventions](../artifacts/research/2026-12-27/muse-exposure/README.md).

A renamed copy of a fingerprinted input remains ineligible. Hash the
decoded publisher field as UTF-8 preserving whitespace and line endings,
before adding formatting instructions. Use `prompt` for HumanEval+,
MBPP+ and IFEval, `question` for GSM8K, `input` for BBH, `problem` for
AIME and `problem_statement` for SWE-bench. TestEval supplies the
program under test (`python_solution`). SkillsBench uses the complete
original `task.md` file. BigCodeBench uses `complete_prompt`. Keep the
original ID across variants. Review
aliases, paraphrases, translations and shared code separately.

To verify the original 370 development fingerprints offline, use Python with PyArrow. Supply
directories for the first five inputs. The last four arguments are the
pinned SWE-bench Multilingual Parquet file, [TestEval dataset](https://github.com/LLM4SoftwareTesting/TestEval/blob/6f67dee71de6ccda1767b8c219a93f4ae0a7ce90/data/leetcode-py.jsonl)
[SkillsBench task file](https://github.com/benchflow-ai/skillsbench/blob/f860ecf02ef53412a030f8661c83d644b739ff01/tasks/dialogue-parser/task.md)
and [BigCodeBench Full Parquet file](../artifacts/research/2026-12-28/muse-library-functions/README.md).
Use the original bytes. Keep development data outside the checkout.

```powershell
python tools/check_muse_exposure.py --check --json --evalplus $evalplus `
  --reasoning $reasoning --ifeval $ifeval --aime25 $aime25 --aime26 $aime26 `
  --parquet $parquet --testeval $testeval --skillsbench $skillsbench `
  --bigcodebench $bigcodebench
```

To verify the eight later fingerprints against the same publisher files,
run the [population check](../tools/report_muse_population.py) with
`--evalplus`, `--reasoning`, `--ifeval`, `--bigcodebench` and `--json`.
It rejects missing IDs and changed prompts.

For a new development allocation, update its ID inventory and recheck
the upstream selection. Use `--output` with a new private file in place
of `--check`. Review the changes and pin both inventories before inference.

For each final study, commit the following record **before the first
request** using [the coverage checker](../tools/_confirmation.py).

1. Prepare a manifest with the canonical `benchmark` and a list named
   `pairs`. Each entry binds a `publisher_id_sha256` to a `task_sha256`.
   Use [publisher_digest](../tools/_confirmation.py) on the original
   dataset namespace and original ID. The encoding is a compact UTF-8
   JSON array of those two strings. Derived tasks keep the source ID
   even when the prompt, grader or benchmark name changes. For example,
   [six SWE-bench views](../artifacts/research/2026-12-27/swe-task-overlap/README.md)
   have 2,391 rows but only 707 distinct IDs. Use `swe-bench` and the
   original `instance_id` across these views. Specify the task content
   encoding separately and exclude the suite name, guide and prompt wrapper.
2. Record SHA-256 digests of the frozen protocol (`plan_sha256`), publisher
   source (`source_sha256`), native grader (`grader_sha256`), Muse deployment
   (`subject_sha256`), shared execution settings (`settings_sha256`), assigned
   skill packages (`guidance_sha256`) and overlap review (`exposure_review_sha256`).
   Include assignment order, retry policy and decision thresholds in the
   protocol. Keep machine details and restricted data private.
3. For the six inventory families, [check the entire draft batch](../artifacts/research/2026-12-28/publisher-population/README.md#check-proposed-tasks)
   against the pinned sources. The inventory excludes every exact copy
   of a reserved prompt it reads, even if the earlier record contained
   only an ID and a copy appeared first in another family. This check
   cannot recover a missing prompt from an ID absent from the source
   files. Keep the reservation ledger current across batches and review
   overlap beyond exact matches before collecting data. Add
   `--review-overlap --json` to [locate related prompts](../artifacts/research/2026-12-28/publisher-overlap/README.md)
   by draft and row position. Exact exclusions still apply. Keep these
   private positions out of public results.
   For a reproducible sample from the screened population, [freeze and
   replay the draw](../artifacts/research/2026-12-29/publisher-draw/README.md).
   Record the seed source before selection. Check every ordered draft
   against the same draw and retain the reviewed batch digest. The
   original inventory alone cannot detect an eligible substitution.
   For explicit delivery, [freeze and verify the actual requests](../artifacts/research/2026-12-29/publisher-windows/README.md)
   before inference. Audit their chronology against the same batch
   before grading. Preserve the private records for native replay.
   For GSM8K and the three selected BBH groups, [pin the reasoning
   grader](../artifacts/research/2026-12-29/publisher-reasoning/README.md) in the drafts
   before freezing any requests. For IFEval, [qualify the strict
   grader](../artifacts/research/2026-12-29/publisher-ifeval/README.md) and report language
   detector exceptions alongside the paired prompt results. For Python,
   [reserve the control tasks and pin EvalPlus](../artifacts/research/2026-12-29/publisher-evalplus/README.md).
   Capture raw and extracted results in isolated containers. For
   [BigCodeBench Complete](../artifacts/research/2026-12-29/publisher-bigcodebench/README.md),
   apply the documented library screen before drawing, qualify every
   selected reference and empty control before freeze, and report
   the original module results as a subset. Each scorer rechecks all
   windows, including those assigned to other graders.
4. **Bind the exact collection before the first request.** Follow the
   [verification commands](#verify-the-frozen-registration) to register every
   plan in the draw. Each enrollment binds the population and protocol
   to the verified `study_sha256`. That digest covers all window plans
   together, including first condition, request order, exact request
   digests and collection boundary. Reordering the rows in a later
   report leaves the enrollment unchanged. Changing the actual schedule
   requires new review. Do not edit the draft to include the freeze
   digest. The freeze already depends on the draft.
5. Replay each grader with the **full audit** digest and a fresh private
   `--outcomes` file. Verify its bytes against `outcomes_sha256`. Review
   each `studies[benchmark]` against its unscored manifest, assigned
   windows and native grades. Keep every failure and both Boolean outcomes.
   Only after independent review, take that study object unchanged and
   add `scope` set to `muse_publisher_confirmation` and `conditions` set to
   `["default", "collection"]`. Pin each receipt separately in `REVIEWS`.
   Never publish the private batch, prompts, responses or host records.

#### Verify the frozen registration

Start with the [frozen draw and request files](../artifacts/research/2026-12-29/publisher-windows/README.md#prepare-the-private-inputs).
Use the same `$tool`, `$common` and independently saved `$study` for both
checks. Include the required grader inputs for every selected suite.
IFEval needs the [isolated scorer and tokenizer tables](../artifacts/research/2026-12-29/publisher-ifeval/README.md).
BigCodeBench needs the [prior control evidence and assets](../artifacts/research/2026-12-29/publisher-bigcodebench/README.md).
Keep the JSON flag in `$common`.

```powershell
$proposal = python $tool verify @common --study-sha256 $study --enrollment propose | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or !$proposal.ok) { throw 'Registration review failed' }
```

Check the proposed `enrollments` map against all reviewed plans. The command
writes nothing to the registry. Commit the reviewed plan-to-digest entries
together in [ENROLLMENTS](../tools/_confirmation.py). Verify the published
revision and its date before collection. From that revision, run

```powershell
$check = python $tool verify @common --study-sha256 $study --enrollment require | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or !$check.ok -or !$check.registered) { throw 'Stop before inference' }
```

Both modes recheck each request and the selected grader inputs. A draft
check alone cannot establish registration. Ordinary development can still
use an unregistered batch. Once any plan in the batch is registered,
verification, audit and grading reject partial or conflicting registrations.
These checks read the local registry. They cannot establish publication
time, approval, model isolation or a successful grading run.

### Reading a mixed benchmark batch

One collection may serve several graders. Keep the two record digests distinct.

| Field in each study | What to verify |
|---|---|
| `study_sha256` | Same frozen request manifest for the entire collection. |
| `batch_records_sha256` | Same as the audit's top-level `records_sha256`, including windows assigned to other graders. |
| `window_records_sha256` | Ordered run digests for this benchmark alone. Each covers the readiness control and both arms for up to four pairs. |
| `window_ids_sha256` | One row per window in the same order. Each row contains fingerprints of the run ID, readiness response ID and both answers per pair in request order. |
| `records_sha256` | SHA-256 of `[window_records_sha256, window_ids_sha256]` encoded as compact UTF-8 JSON. No suite labels or outcomes enter this digest. |

Reaudit older private batches and regenerate outcomes from the retained
evidence before review. Keep raw IDs private. For independent replay, hash
the compact UTF-8 JSON array `["run", id]` or `["response", id]` with SHA-256
using the original string and unescaped Unicode. The readiness control uses
the same response namespace as both arms. Never invent missing digests.

The review rejects repeated windows, runs or response IDs across all
registered reviews, even under a different grouping or benchmark. Equal
answer text alone can be legitimate. One frozen collection requires one
audit, one subject and one set of model settings. Inspect the original
records for chronology across batches. Unique IDs cannot establish
that the server cleared its cache or that review inputs are authentic.

Run `python tools/report_development_plan.py --task P6 --json`.
Each entry in `confirmation.results` reports the paired denominator,
percent correct without and with guidance, the difference in percentage
points, wins, losses and ties for one reviewed plan. A win means only
the guided response passed. Ties are split into both correct and both
incorrect. Separate plans stay separate even for the same benchmark.

Use the same frozen Muse deployment and model settings throughout the
final comparison. Each result includes a `profile_sha256` computed from
the subject and settings digests in that order. Changing either across
batches leaves all individual scores visible and blocks completion. A
missing study also blocks completion even after 2,000 other pairs.

#### How reliable is the difference?

Once every enrolled plan is reviewed and one profile covers the required
tasks and benchmarks, the report adds a two-sided exact McNemar test and
a simultaneous 95% interval for each plan. The JSON gives raw and adjusted
p-values as exact fractions. The [Bonferroni adjustment](https://www.itl.nist.gov/div898/handbook/prc/section4/prc473.htm)
counts every plan, including separate comparisons on the same benchmark.
For the interval, the [paired analysis](../tools/analyze_paired_task_outcomes.py)
bounds the proportions of wins and losses separately. It divides 5% among
four one-sided bounds per plan and rounds interval endpoints outward
to 0.01 percentage points. If any plan exceeds 5,000 pairs or there are
more than 1,000 plans, all scores remain visible without partial intervals.

Treat this as a diagnostic. It assumes independent tasks with common
outcome probabilities within each plan. Related prompts, repeated attempts
or selective stopping can invalidate that interpretation. Prespecify
the comparison family, stopping rule, treatment of related tasks and
minimum useful effect before inference. The report never awards a win
on the strength of a p-value.

The checker verifies agreement with the committed selection. Reviewers
still need to verify chronology, isolation, overlap and scoring against
the original evidence. A reset or interruption belongs in that evidence.

`python tools/report_development_plan.py --task P6 --json` reports
reviewed coverage. Both P6 and P11 require that minimum. The check reads
only [registered receipts](../tools/_confirmation.py). No pilot, plan
total or user-supplied score file earns credit. Admission requires
independent review of the upstream source, prior exposure, frozen plan,
execution records and native replay. A digest alone cannot prove these.

Register the receipt path, canonical benchmark name and SHA-256.
Hash the original task before adding guidance. Benchmark variants
share a name. Repeats contribute to within-task uncertainty only.
Resolve missing grades before admission. Preserve the full attempt history.

### How much confirmation is enough?

Plan around the probability of a **changed** answer. With paired binary
scores, an [exact McNemar test](https://www.statsmodels.org/stable/generated/statsmodels.stats.contingency_tables.mcnemar.html)
uses the balance of wins and losses. Ties still count in the denominator
for the percentage-point change. When every answer ties, the run cannot
establish that the two conditions are equivalent. [Adding Error Bars to
Evals](https://arxiv.org/abs/2411.00640) discusses uncertainty and planning.

Here is an **illustrative planning calculation**, independent of the
observed Muse results. Suppose 15% of tasks change from fail to pass and
5% from pass to fail. For a single two-sided test at the 5% level, also
require an observed gain of at least five percentage points. The resulting
probability of satisfying both rules depends strongly on sample size.

| Independent pairs | 12 | 40 | 100 | 180 | 250 |
|---|---:|---:|---:|---:|---:|
| Probability of clearing both rules | 0.33% | 17.24% | 54.44% | 83.21% | 94.21% |

```powershell
python tools/plan_paired_task_power.py --tasks 180 --candidate-only .15 --baseline-only .05 --alpha .05 --comparisons 1 --alternative two-sided --minimum-observed-gain .05
```

The [six-suite planning example](../artifacts/research/2026-12-29/paired-study-size/README.md)
applies both an observed threshold and a population margin at larger
sample sizes. These are hypothetical probabilities, not measured success rates.
An observed five-point gain does not establish a five-point population
gain. Recalculate for the actual number of primary comparisons and
credible task-specific effects. Account for shared repositories, prompt
families, sample exclusions and expected completion before choosing a size.

## Offline replay

### Repeat the installed Python comparison in both orders

The [six-block protocol](../benchmarks/agent-effectiveness/development/muse-python-order/README.md)
uses 24 earlier development tasks. It can reveal a change in the paired
results when the same tasks run in both orders. It cannot confirm
generalization. The controller performs no inference. Only `grade`
executes submissions in the isolated publisher runtime.

Use the [original assets and runtime](../artifacts/research/2026-12-27/muse-python-transfer/README.md).
Keep the approved model ID file and all run files private. Choose
a fresh plan directory and a fresh grading directory under `.venv`.
Use the following commands in PowerShell. Stop on any nonzero exit.
Compare the study digest with the [preparation record](../artifacts/research/2026-12-28/python-order-controller/review.json)
before collecting any responses.

```powershell
$tool = 'tools/muse_evalplus_order.py'
$inputs = @('--assets', $evalplus, '--model-file', $modelFile, '--directory', $plan)
$frozen = python $tool @inputs freeze | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Freeze failed' }
$study = @('--study-sha256', $frozen.study_sha256)
python $tool @inputs check @study
```

For offline replay use the original transfer response folder as
`$previous`. Keep six separate response folders named `01` to `06`
under `$responses`. Each must match its numbered plan, with one control
at position 000 and the 16 attempts, responses and metadata at positions
001–016. Include the control attempt, metadata and response. The
auditor verifies every block before grading begins. Never repair an
incomplete run by combining captures.

```powershell
$runs = $study + @('--previous', $previous, '--responses', $responses)
python $tool @inputs audit @runs
if ($LASTEXITCODE -ne 0) { throw 'Incomplete or invalid run' }
$grading = $runs + @('--results', $results)
$graded = python $tool @inputs grade @grading --runtime $runtime | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Grading failed' }
python $tool @inputs score @grading --grades-sha256 $graded.grades_sha256
```

Read `extracted` for the primary outcome. Within each dataset,
`mean_delta_pp` averages the two differences per task. A positive
`order_contrast_pp` means the guide's advantage was larger when it
came first. This contrast can range from −200 to +200 points.
`changed_status` counts tasks whose outcome for the same condition
changed between periods. Inspect both directions and all losses.
Never add the period counts to the order counts.

### Test the revised guide on new Python tasks

The [completed comparison](../artifacts/research/2026-12-28/revised-python-results/README.md)
found gains of 8.33 points on HumanEval+ and 12.50 on MBPP+ with
explicit delivery. With only the MBPP base tests, the change was
−8.33 points. One full-suite loss occurred in one order. No task counts
toward confirmation. Reproduce the chart and all four comparisons with
`python tools/report_muse_python_order.py --revised --check --json`.

The [revised protocol](../benchmarks/agent-effectiveness/development/muse-python-revised/README.md)
reserves ranks 25–36 per dataset. This leaves 128 HumanEval+ and 342
MBPP+ rows outside the development allocation. The [preparation record](../artifacts/research/2026-12-28/revised-python-controller/review.json)
binds the installed guide, prompts, schedule and prior records.
The study digest is `848004663b5c92d4b37a0507b0ca794f82ea4b65f860e63530d4948b7842cce9`.

On all 24 complete unguided requests the installed 130-guide library
returned `unavailable`. This means the first result could not run with the
declared permissions. The result says nothing about whether an explicitly
supplied guide improves answers. For reproduction, use the [discovery
procedure](../artifacts/research/2026-12-28/prompt-procedure/README.md)
with the revised protocol's source revision, only the complete request
prefix and `transfer_tasks(assets, Cohort.REVISED)` from `muse_evalplus`.

Use fresh private study, responses and grading directories. Add
`'--revised'` to `$inputs` **before** freezing and use the same option
for every step. Compare the digest above before collection. For audit,
grade and score, append `@('--previous-order', $earlierResponses)` to
`$runs` before constructing `$grading`. Supply the six original order
blocks there. Keep the original transfer directory in `$previous`.
The historical and revised studies cannot exchange responses or grades.

### Check transfer after removing grader controls

The [screened study](../artifacts/research/2026-12-29/screened-python/README.md)
uses the same installed text on 12 different tasks per dataset. All
24 references passed and all 24 empty modules failed on both splits.
These are grader controls. The [completed study](../artifacts/research/2026-12-29/screened-python-results/README.md)
audited 102 completions and replayed all 96 answers against native grades.
Run `python tools/report_muse_python_order.py --screened --check --json`.
Exclude all 24 development tasks from confirmation.

### Compare the same BigCodeBench tasks in shorter windows

Use the [window protocol](../benchmarks/agent-effectiveness/development/muse-library-functions/windows.md)
and [balanced schedule](../artifacts/research/2026-12-28/library-block-design/README.md).
The 32 existing tasks each receive both conditions in both orders. The
[original controls](../artifacts/research/2026-12-28/muse-library-functions/README.md)
must pass before collection. Supply both earlier response folders for
identity checks only. Keep the sealed attempt unchanged. New plan,
response and result folders must be separate and private.

```powershell
$study = @('tools/muse_bigcodebench_windows.py', '--assets', $assets,
    '--model-file', $modelFile, '--controls', $controls, '--directory', $directory,
    '--previous', $previous, '--interrupted', $interrupted)
$freeze = python @study freeze | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or !$freeze.ok) { throw 'Freeze failed' }
$pin = 'e2eda971413fa11fe02dfdddec23645c7140b2c5345f23f86c45d0f86c204b9e'
if ($freeze.study_sha256 -cne $pin) { throw 'Unexpected assignment' }
python @study check --study-sha256 $pin
```

These commands run offline. Require a successful check and separately
qualified collection before sending anything. Use folders `01` to `16`
under the new response root. Each holds its own readiness control and
eight serial replies. After a window ends, audit the full prefix before
starting the next one. For example, with only windows 01 and 02 complete,
run `python @study audit --through 2 --study-sha256 $pin --responses $responses`.
Require `ok` and both windows in `isolation.blocks`. An interrupted window
ends the comparison without a score.

After all 16 windows, use a fresh private grade directory under the
checkout’s `.venv` and the qualified isolated grading runtime.

```powershell
$records = @('--study-sha256', $pin, '--responses', $responses)
python @study audit @records
if ($LASTEXITCODE -ne 0) { throw 'Incomplete evidence' }
$grades = python @study grade @records --runtime $runtime --results $results | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or !$grades.ok) { throw 'Grading failed' }
python @study score @records --results $results --grades-sha256 $grades.grades_sha256
```

Retain the two digests separately from the folders. The score command
replays native grades without executing submissions. Compare each library
group by leading condition and by period. Both views use the same tasks.
A complete run earns no independent confirmation credit.

### Repeat BigCodeBench in the opposite order

The recorded comparison [ended without a score](../artifacts/research/2026-12-28/library-order-interruption/README.md).
The commands below describe the original protocol. Use the interruption
check for that run. Never resume it or grade a subset.

Use the [order protocol](../benchmarks/agent-effectiveness/development/muse-library-functions/order.md)
with the [original assets and controls](../artifacts/research/2026-12-28/muse-library-functions/README.md).
Keep the original response folder as `$previous`. Use fresh private
destinations for the repeat plan, replies and grades. The freeze command
checks the original controls and reverses the requests within each task.

```powershell
$study = @('tools/muse_bigcodebench.py', '--assets', $assets, '--controls', $controls)
python tools/verify_muse_inputs.py --study bigcodebench-order --assets $assets --json
python @study freeze --reverse-order --model-file $modelFile --directory $paired
```

Stop on any failed check. Verify the frozen assignment before inference.
Collect only through the authorized on-demand service. Use a new run,
one readiness check and all 64 single-message requests in sequence.
Keep admission, model identity, memory and cache checks in force.

```powershell
python tools/audit_muse_isolation.py --study bigcodebench-order --assets $assets `
  --directory $paired --responses $responses --json
$grade = @('--directory', $paired, '--responses', $responses,
           '--original-responses', $previous, '--results', $grades)
python @study grade @grade --runtime $runtime
python @study replay @grade
```

Only `grade` executes submissions. The repeat requires the previous
response records to check for overlap and reused identifiers. Compare
the resulting report with the replay and retain failed attempts.
Read the [original counts](../artifacts/research/2026-12-28/muse-library-results/README.md)
alongside the repeat. Following the paired analysis described in
[Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640), keep
each task as the unit of analysis. Repeating an answer cannot increase
the number of independent tasks.

### Replay the search experiment without another model run

Use this only for the [four previously reviewed repairs](../artifacts/research/2026-12-27/muse-lookup/README.md).
The [original controller](muse-lookup.md) executed and parsed one condition
before starting the next. On one issue its parser stopped on non-UTF-8
output and interrupted the pair. Keep that implementation for historical
reproduction. For fresh replay, run the two edits first and grade the
saved outputs separately.

Use the original Python environment, reviewed inputs, private sessions
and `audit` receipts from [the collection protocol](muse-lookup.md).
For each assigned issue set `$task`, `$runtime` and the corresponding
`$recordsDigest` from `issues_checked`. Choose two unused directories
under the checkout's ignored `.venv` as `$first` and `$second`.

```powershell
foreach ($pass in $first, $second) {
  python tools/capture_muse_submissions.py --json --task $task `
    --sessions $sessions --controls $controls --records-sha256 $recordsDigest `
    --package $archive --installed $installed --model-file $modelFile `
    --parquet $dataset --runtime $runtime --output (Join-Path $pass $task)
  if ($LASTEXITCODE) { throw "Incomplete capture. Preserve the output." }
}
```

A successful capture means both edits were accounted for. The runner
checks the task, prompts, checkout and publisher controls before executing
any submitted patch. It saves the original bytes from a fresh environment
for each applicable edit. A rejected edit has a reason and no test log.
No model runs. Only execute reviewed inputs in the qualified environment.

After both passes for **all four issues**, compare the retained submissions
and [publisher grades](https://www.swebench.com/SWE-bench/api/harness/)
with the published observations.

```powershell
python tools/report_muse_lookup.py --check --json --captured `
  --sessions $sessions --controls $controls --grades $first --repeat $second `
  --package $archive --installed $installed --model-file $modelFile --parquet $dataset
```

Require `ok` and `private_replay` for a successful verification.
Read `outcomes.unresolved` before using any score. A successful replay
can reproduce an incomplete study. Logs that cannot establish a full
grade stay incomplete. Never edit logs or resubmit a model response to
fill a gap. For the original grading directories omit `--captured`.

### Verify the tasks without a model

The [input verifier](../tools/verify_muse_inputs.py) checks publisher IDs
against the development inventory and rebuilds the ordered user messages
from the original public assets and the recorded guides.
Use the source files listed for each study. No model ID, responses or
grader installation is needed. The Python study needs Git history for
the recorded guide revision. Only the two archives are needed for Python.
IFEval needs its `input_data.jsonl`. AIME 2025 needs `test.jsonl` and `aime25.yaml`.
For [AIME 2026](muse-aime-2026.md), use `aime2026.jsonl` and `aime25.yaml`.
Use separate asset directories for GSM8K and AIME.

```powershell
python tools/verify_muse_inputs.py --study python --assets $pythonAssets --json
python tools/verify_muse_inputs.py --study python-transfer --assets $pythonAssets --json
python tools/verify_muse_inputs.py --study reasoning --assets $reasoningAssets --json
python tools/verify_muse_inputs.py --study ifeval --assets $ifevalAssets --json
python tools/verify_muse_inputs.py --study ifeval-followup --assets $ifevalAssets --json
python tools/verify_muse_inputs.py --study aime25 --assets $aimeAssets --json
python tools/verify_muse_inputs.py --study aime26 --assets $aime26Assets --json
```

For an independent calculation, hash the exact UTF-8 bytes of each user
message with SHA-256. Pair the lowercase hex digest with its condition as
`[condition, digest]`, using `default` or `collection`. Serialize that list
of pairs in request order as compact JSON without whitespace, then hash
its UTF-8 bytes. The result should equal `messages_sha256`. This checks
input reconstruction only. The AIME 2025 [plan commit](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/da8f702192df100bb447a6a6583db2f1e75d3e7a)
preceded response collection. The [2026 plan](muse-aime-2026.md) is a
separate preregistration. The earlier coding, reasoning and writing
plans were committed after their respective runs.

### Collect and score privately

The tools do not start a service or send requests. The operator uses only
the existing shared Muse profile and the private on-demand guide. Follow
the [shared runtime decisions](benchmark-subject-policy.md#shared-runtime-decisions)
for reuse, startup or recovery without disturbing other work. Check
readiness, attestation, model identity, loopback ownership, RAM and queue
capacity before sending. Disable proxies and redirects. Use the
[shared Strata queue](benchmark-subject-policy.md#share-strata-with-other-projects),
send one request at a time, yield to waiters and honor retry delays. Pause at 90% physical
RAM. Leave the service available. Do not put profile paths, host information,
requests, responses or reasoning in Git.

Use a new private directory for each freeze. Supply the approved ID as a
single line in a private file. The programming assets are the two dataset
archives and five wheels pinned by the [grader](../tools/_evalplus_pilot.py)
and [extractor](../tools/_evalplus_extraction.py). For reasoning, place
`test.jsonl` from GSM8K and the three BBH files named in
[the controller](../tools/muse_reasoning.py) in a single directory.
Both tools verify the original input bytes.

```powershell
python tools/muse_evalplus.py --assets $pythonAssets --directory $coding freeze --source $revision --model-file $modelFile
python tools/muse_reasoning.py --assets $reasoningAssets --directory $reasoning freeze --model-file $modelFile
```

Record each plan digest before collection. For each assigned position, keep
the exact request and response bytes and their SHA-256 values. Store each
reasoning response as `NNN.response.json` with `NNN.meta.json` containing
`position`, `plan_sha256`, `request_sha256`, `response_sha256` and `resolved`
(the verified model ID). The coding grader requires the qualified offline
container runtime and a new private result path below `.venv`. Supply the
same result root across positions. Save each returned receipt hash under
the decimal position string in a JSON object.

```powershell
python tools/muse_evalplus.py --assets $pythonAssets --directory $coding grade --plan-sha256 $codingHash --position $n --runtime $runtime --response $response --request-sha256 $sentHash --response-sha256 $replyHash --results $grades
python tools/muse_evalplus.py --assets $pythonAssets --directory $coding summarize --plan-sha256 $codingHash --results $grades --receipts $receiptIndex --markdown
python tools/muse_reasoning.py --assets $reasoningAssets --directory $reasoning summarize --plan-sha256 $reasoningHash --responses $responses
```

Hash checks detect changes relative to the captured inputs. They cannot
independently attest to a live invocation. Full regrading requires private
evidence. The public report omits model text and machine identifiers.
