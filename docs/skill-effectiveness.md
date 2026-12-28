# Why have the guides shown little benefit?

**The current trials show mostly ties.** Of the ten original [development
rows](muse-benchmarks.md), eight tied, one improved and one declined.
These rows vary in difficulty, sample size and scoring. They share guides.
A count of rows cannot estimate an average effect, much less the
probability that a skill helps. The [repair trials](muse-navigation.md)
are separate. The collection has no confirmed gain on untouched tasks.

The main architectural gap is between what the product installs and
what the trials exercise. The product offers discovery, instructions
and supporting files. The chart measures the effect of adding selected
text to a single message. This is a useful test of that text. It leaves
most of the product untested.

## What we can explain

| Observation | Supported explanation | Still open |
|---|---|---|
| Muse already passed 39 of 40 coding and reasoning items. Every paired verdict tied. | Even perfect guidance could add only one pass. On MBPP+ the raw submissions passed 12/12 on both sides. Publisher extraction left 11/12 on each. | Whether the procedure helps on harder work. Keep the official score and the extraction diagnostic separate. |
| On [24 installed Python tasks](../artifacts/research/2026-12-28/ordered-transformations/README.md), both conditions passed the original tests but failed the stronger tests on four tasks. | The same four pairs failed with and without extraction. No response was truncated. | Which cases the implementations missed. The revised guide still needs a fresh comparison. |
| [AIME 2025](../artifacts/research/2026-12-26/muse-aime/README.md) rose from 10/30 to 17/30. | In all nine guide-only successes the baseline's final digit sequence already matched the answer. Formatting could account for every win. | Whether reasoning improved. With an explicit format on [different questions](../artifacts/research/2026-12-27/muse-aime26/README.md), each condition scored 16/30, with two wins each. |
| [IFEval](../artifacts/research/2026-12-26/muse-ifeval/README.md) fell from 10/12 to 9/12. The [follow-up](../artifacts/research/2026-12-26/muse-ifeval-followup/README.md) tied at 23/28. | The first loss coincided with truncation. Different tasks prevent attributing the later tie to shorter guidance. | Which constraints the agent overlooked and how often that recurs. |
| [Carbon repairs](../artifacts/research/2026-12-27/muse-navigation/README.md) fell from 1/7 to 0/7. | The guide-side edit on the sole baseline success did not match visible code. A separate guided edit broke a passing test. Both conditions saw the reference file in all seven cases. | Whether localization, implementation or the edit protocol dominates. Only 7 versus 8 of 24 complete reference regions were visible. A valid fix can use a different region. |
| [PHP-CS-Fixer repairs](../artifacts/research/2026-12-27/muse-transfer/README.md) fell from 1/4 to 0/4. | Three of six submitted edits across both conditions used an undefined method or constant. On the two mutually submitted tasks, guided edits broke six of the same 88 preservation cases. Unguided edits broke none. | Whether feedback before submission would help. The agent could request sources once and had no way to run its edit. The guide already asked it to verify helpers. |

The observations establish specific failure paths. They cannot isolate
a single cause of the aggregate results. In particular, search ranking
cannot explain a loss in a run that always supplied the intended guide.

## What the repository actually delivers

At [the audited revision](https://github.com/strmt7/ai_skills_collection_benchmarked/tree/2ac255f302dc0977c214b973a32de4c018abb4c2),
673 source entries across 15 categories and 30 repositories contained
659 distinct instruction files. The manifest had 128 entries, 126 of
which were portable maintained choices. The two checkout-only entries
are outside this comparison. Identical instruction text alone does not
make two packages interchangeable. They may ship different resources.

The [replay](../artifacts/research/2026-12-27/muse-delivery/delivery.json)
connects each of the original 140 pairs to the exact guide bytes.

- **24/140** used text identical to a portable maintained guide. This
  was one [Python guide](../included/improved/skills/python-ordered-work/SKILL.md).
  Its linked material on stream processing was outside the message.
  The guide assumes access to callers and tests. The function-generation
  task gave Muse a prompt without a repository or an execution tool.
- **116/140** used development guides without an identical portable
  body. The arithmetic and deduction guide also served both AIME years.
  More rows in the chart do not imply more product packages evaluated.
- **0/140** exercised skill discovery. No model selected from the library,
  opened the installed wrapper or fetched a support file in these runs.
  The [repair protocol](muse-navigation.md) separately lets the model
  request production sources. It still assigns the guide directly.

### Did installation close the gap?

A [separate Python study](../artifacts/research/2026-12-27/muse-python-transfer/README.md)
provided the installed entrypoint and linked instructions on 24 new
tasks. Nineteen passed without guidance. Four others passed the original
tests in both conditions but failed additional tests in both. The
remaining task passed only with guidance. Extraction and truncation
explain none of these differences.

The study narrowed the delivery gap. It still supplied one guide
automatically. A prompt mentioning a list or tuple can qualify even
if the task needs no special handling of order, duplicates or streams.
The guide asks for a caller and test that a standalone prompt may lack.
Neither issue proves a cause of failure. Keep this version fixed for
a larger comparison. Measure discovery separately and check whether
the environment supports the actions the guide recommends.

A [case replay](../artifacts/research/2026-12-28/paired-python-cases/README.md)
found identical sets of missed cases on all four shared failures.
Some tasks left boundary behavior unclear. The one guided win involved
an unavailable import in the other answer. Check uncertain APIs against
the target version when the agent has access to it.

On a [BigCodeBench](https://arxiv.org/abs/2406.15877) development sample,
the [same installed guide](../artifacts/research/2026-12-28/muse-library-results/README.md)
raised passes from 8 to 11 on 16 NumPy or pandas tasks and from 13 to
14 on 16 other tasks. Five wins and one loss justify testing that version
on independent tasks. All six changes occurred with the guided request
first. Each order used different tasks. Check order effects before
attributing gains to the text.

### What if the agent has only the function description?

The [repeat study](../artifacts/research/2026-12-28/python-order-results/README.md)
delivered the earlier guide explicitly. Its single MBPP+ win disappeared
when the order changed. The new guide now declares a procedure requiring
only the supplied text. In a separate [library replay](../artifacts/research/2026-12-28/prompt-procedure/README.md),
the installed command offered it for 2 of 48 complete Python requests and
none of the 48 bare descriptions. This shows why forced delivery and
normal discovery need separate measurements. Repeating the tasks or
dropping the abstentions would overstate the evidence available.

### Did every gain occur when the guide went first?

No. In the [scheduled order breakdown](muse-order.md), the only MBPP+
gain for the installed guide came when the baseline went first. On the
IFEval follow-up the guided response lost one pass in that order and
gained one in the other. On AIME 2026 both conditions passed 6/15
when the baseline went first and 10/15 when guidance went first. Both
subsets had one win and one loss. That four-pass difference between
subsets affected both conditions equally.

Each task was assigned to only one order in these studies. Difficulty,
sampling variation and changes in the shared service could explain
differences between subsets. The [block rehearsal](../artifacts/research/2026-12-28/muse-request-order/README.md)
checks how to compare both orders on the same tasks. It has no new
model responses.

Keep the BigCodeBench results separate from EvalPlus. The [benchmark inventory](recognized-skill-benchmarks.md)
distinguishes the full set from the overlapping Hard subset.

### Can the agent act on the advice?

Check **when** the guide arrives and **which actions remain**. The
[installed study](muse-installed.md) narrows the delivery gap but
exposes an important limitation even before looking at outcomes.

| What the package asks for | What Muse can do in that study | How to test the missing step |
|---|---|---|
| [Search first](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/7f6efd2c9bcbda54fe21c962928f2fbc2c2a6efa/included/improved/skills/search-first-current/SKILL.md) asks the agent to trace callers before choosing a helper. | At navigation time it can see a description. It receives the selected procedure **after** committing its only source requests. It can compare visible implementations and see a limited declaration check after drafting. | Let both conditions inspect more source after selection. Freeze the same number of lookups and byte limit. Check whether requests reach relevant definitions and whether the edit uses them correctly. |
| [Test-driven development](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/7f6efd2c9bcbda54fe21c962928f2fbc2c2a6efa/included/improved/skills/tdd-workflow-current/SKILL.md) asks for a failing case and a rerun. | Muse can reason about inputs and intended behavior. It cannot inspect nearby tests or execute a case. Matching a replacement to a source file says nothing about test behavior. | Give both conditions the same isolated runner for ordinary project checks. Keep publisher tests and reference changes hidden. Verify actual execution and the original failure separately from the publisher score. |

The current comparison measures the offer of two guides under those
limits. The agent sees descriptions even if it declines both. Comparing
only issues where it opened a guide would discard part of the treatment
and would also select issues based on the model's own decisions.

In the [completed replay](../artifacts/research/2026-12-27/muse-installed/README.md),
Muse opened the test-driven guide all four times. It could follow the
guide's suggestion to trace a call by hand. It could not verify the
result by execution. Three guided edits never reached the publisher.
Two quoted text absent from the source file and one made no change.
All four baseline edits applied and one passed. No response was truncated.
This locates the first observed failure on the lost issue. It does
not show that the guide caused the mismatch or that another guide would help.

For new work, map each promised action to an available operation before
choosing a guide. If a necessary operation is missing, qualify that
operation or narrow the claim. A model that can only read excerpts can
check visible definitions. It cannot certify repository-wide reuse or
test coverage. Never put missing task facts in the skill as compensation.

### What changed after the replay?

The [installed action filter](installation.md#choose-a-procedure-before-acting)
lets an agent describe its remaining actions before choosing a procedure.
For example, the caller can offer source lookup while that operation is
available and omit it after the last lookup. If the task excludes test
changes and no runner exists, the filter will not offer test-driven
development. When an existing test fails and the agent can inspect
and run it, the [repair procedure](installation.md#choose-a-procedure-before-acting)
can surface if production edits are authorized. The filter cannot know
whether the failure is relevant. Check that before editing.
These options do not change the inputs or results of the earlier experiment.

The first six maintained guides described which steps require execution.
The [routing checks](../artifacts/research/2026-12-27/skill-actions/observations.json)
cover all combinations of eight actions in that six-guide installation.
They test declared requirements. They cannot demonstrate that the model
will choose an appropriate guide, follow it, or solve more tasks.

### Can an eligible guide still be the wrong choice?

Yes. A worker may have source search available even when the issue
already contains everything needed to decide. A requirements filter
can exclude an unusable procedure. It cannot establish that the remaining
procedure helps with this task.

The [early lookup study](muse-lookup.md) uses the issue as the query
and limits the guide to the navigation step. Check the subsequent
draft requests. If they match byte for byte, the edit stage saw the
same evidence on both sides. A difference in later replies cannot
demonstrate that one agent found better evidence. If the requests
differ, verify what changed and retain the publisher score. Finding
a different excerpt alone earns no credit.

In the [four-issue replay](../artifacts/research/2026-12-27/muse-lookup/README.md)
draft requests differed on every issue. The guide led to 15 matched
lookups from 24 requests, versus 11 from 19 without it. Both conditions
produced three applicable submissions and solved the same one of the
two fully scored issues. Two pairs had incomplete records. In a separate
check across studies, three identical unassisted draft requests yielded
different replies. Do not infer an effect from one change in behavior.

For future trials include tasks where no guide applies. Establish
acceptable procedures independently, before seeing search results.
Measure how often the system offers the wrong procedure as well as
how often it finds a useful one. Retain every assigned pair, including
an empty search. Test a new editor or source budget separately.

A [negative control](../artifacts/research/2026-12-27/muse-lookup/routing.md)
makes the distinction visible. With reading and searching enabled, the
installed library recommended the caller-tracing guide on **60/60
standalone math problems** and 4/4 project issues. Only one guide was
eligible. The stricter `--focused` mode returned nothing for either
group. These are offline search results. They did not affect the
earlier math trials. Use the operation the user needs to decide whether
to offer a procedure at all.

### What happens when more guides become eligible?

[Three more guides](../artifacts/research/2026-12-28/python-procedures/README.md)
now distinguish tracing, writing tests and running them. Making those
procedures available also exposed a cost. On the same math controls,
the first revision suggested a specific technology twice. The revised
recommendation checks for an explicit technology term before offering
one of those guides. It abstained on all 60. A task may omit the relevant
framework or mention an unrelated one. Treat these checks as diagnostics.
The effect on Muse remains unknown.

### Would running existing tests solve the repair problem?

Only partly. We replayed [all five applicable edits](../artifacts/research/2026-12-27/ordinary-tests/README.md#would-those-tests-have-caught-muses-earlier-mistakes)
from the installed study against unmodified project tests. A targeted
suite detected six regressions in one edit. The other three unresolved
edits passed every targeted check. Muse received none of this feedback.
These results expose two distinct needs.

- **Reproduce the reported behavior.** Trace the contract to a failing
  assertion on the original code. Check a neighboring case that a
  superficially plausible fix could break. If reproduction fails,
  keep that uncertainty visible.
- **Preserve working behavior.** Check the same relevant project tests
  before and after the edit. Retain the identity of the tested code
  and tests. A green run cannot establish that the reported defect
  is gone.

We then [replayed the public examples](../artifacts/research/2026-12-27/issue-reproduction/README.md)
on the exact same edits. Two of those three unresolved edits still
exhibited the reported behavior. The third passed its example, an
adjacent case and all targeted tests. It failed the publisher's new
case. Even the combined checks missed a real failure.

**Avoid automatic activation from a list.** We [repeated the routing
check](../artifacts/research/2026-12-27/existing-test-repair/controls.json)
with permissions to read code and tests, edit production code and run
tests. Ordinary search returned a first result on 56 of 60 unrelated
math questions before the update and all 60 afterward. The newly
eligible test-driven guide came first on 46. With `--recommend`, both
versions returned nothing on all 60. That mode also abstained on
three of four complete repair reports and offered a different guide
on the fourth. Describe the operation narrowly and inspect the match.

The [test-driven guide](../included/improved/skills/tdd-workflow-current/SKILL.md)
already asks for these checks. A text change cannot grant execution.
In a [paired review](../artifacts/research/2026-12-27/muse-review/README.md)
both conditions saw the same original draft, ordinary test results and
public issue outcomes. Each solved 1/4. The guided reviewer kept two
drafts. One still exhibited the reported failure. The other passed
both checks but failed an independent case. Rewriting both drafts
without guidance also failed. Both reviewers solved the third issue.
On the fourth both reached the token limit without an applicable edit.

Separate these problems in future trials. Record whether the reviewer
acted on an observed failure, whether the proposed edit applied and
whether independent tests passed. Recheck the delivered bytes even
when a draft passed. Give both conditions the same tools and budget.
The comparison cannot establish whether feedback itself helped.

### Did the reported failure actually recover?

The [verification guide](../included/improved/skills/verification-loop-shell-status/SKILL.md)
can now require an exact pytest case to change from failure to pass.
Use `--require-fix` with the JUnit class and name, including any
parameter suffix, and supply both observed process exits. Select the
case before making the change. Verify the original assertion yourself.

In [eight comparisons](../artifacts/research/2026-12-27/repair-verification/README.md)
a failing run followed by a passing run could also mean a different
case recovered, setup started working or an expected failure had passed
unexpectedly. A successful transition can coexist with a regression.
The [test-driven guide](../included/improved/skills/tdd-workflow-current/SKILL.md)
now gives a separate decision for each kind of evidence. Neither
revision has a confirmed effect on model performance.

### Does search surface the assigned Python guide?

We replayed all 24 original unassisted Python requests through the
[product ranker](../tools/_package_ranking.py). The same catalog ID
appeared first in 3/24 original searches and within five in 13/24. In
maintained search it appeared within five in **0/24**. Both the text
and the competing documents differ between those indexes. This is a
check of whether search recovers the study assignment. No one independently
established that this assignment was the best choice for each request.

The [search implementation](../tools/_installed_search.py) scores words
and adjacent pairs from names, descriptions and full instructions.
Removing decimal terms from the queries changed the first result for
11/24 maintained searches. Some numbers carry essential requirements.
This sensitivity does not justify deleting numbers, changing weights
to favor Python or rewriting a description to match these prompts.
Users can also supply shorter task descriptions. Measure those separately.

### Reproduce the audit

Use a checkout with the audited revision and [Python pilot inputs](evalplus.md).
Set `$pythonAssets` to the directory containing the two pinned EvalPlus
archives. From the repository root run

```powershell
python tools/report_muse_delivery.py --assets $pythonAssets --check --json
```

This offline check reads Git objects and public scores. It needs no
model, answers or private transcripts. Positions follow the original
alternating assignment order. A null position means no lexical match.
[Evidence and replay limits](../artifacts/research/2026-12-27/muse-delivery/README.md)
explain how to interpret the comparison.

## What independent studies suggest

The studies below use different task populations, models, interfaces
and measures. Several are research preprints. Treat mechanisms as
hypotheses and keep their numbers separate from local outcomes.

| Question | Evidence and consequence |
|---|---|
| Can guidance help? | [SkillsBench paper, revision 4](https://arxiv.org/abs/2602.12670v4) reports a 16.6 percentage point average gain across 18 model and harness combinations with curated skills. [SWE-Skills-Bench](https://arxiv.org/abs/2603.15401) found no statistically significant effect for 92 of 98 skills. The latter derives requirements from each skill. Neither result predicts the effect of browsing this catalog. |
| Does discovery matter? | [Skill usage in the wild](https://arxiv.org/abs/2604.04323) reports weaker gains under realistic retrieval. [SkillRouter](https://arxiv.org/abs/2603.22455) finds useful evidence in skill bodies. [Demystifying Agent Skills](https://arxiv.org/abs/2608.14036) distinguishes selection from actual use. Record all three steps. |
| What should ranking consider? | [Downstream utility](https://arxiv.org/abs/2610.08875) found that support for operations required by a task mattered beyond topical relevance. Separate what the task needs from what the agent can do. Verify the effect in the target application. |
| Does efficiency imply a better result? | [Coding agent experiments](https://arxiv.org/abs/2609.30725) found that the cost effects of extra retrieval and generated procedures varied across configurations. Keep token counts and repeated work as diagnostics. Judge quality on the submitted artifact. |
| What if the model is smaller? | [Skill Transfer](https://arxiv.org/abs/2611.18624) reports missing implicit steps for some weaker models. [Cross-task transfer](https://arxiv.org/abs/2608.20274) favors procedures for recurring subtasks in its setting. Give observable decision criteria. A smaller model can also struggle to follow a guide. |
| Why can more context hurt? | [Web development experiments](https://arxiv.org/abs/2608.23067) distinguish distraction from misleading content. [Repository context experiments](https://arxiv.org/abs/2602.11988) find little general success benefit, while [an efficiency study](https://arxiv.org/abs/2601.20404) reports shorter median runtime. [A controlled comparison](https://arxiv.org/abs/2607.27250) describes implementation failures despite adequate repository knowledge. Treat speed and correctness separately. |
| How can we diagnose a skill? | [SkillEval](https://arxiv.org/abs/2608.06891), [Skill Coverage](https://arxiv.org/abs/2606.20659) and [large-scale skill evaluation](https://arxiv.org/abs/2606.17819) examine document properties, exercised instructions and behavior. These can guide an edit. They cannot substitute for an independent task outcome. |
| What transfers? | [AFTER](https://arxiv.org/abs/2606.23127) separates local improvement from transfer. [A component ablation](https://arxiv.org/abs/2612.12725) attributes large gains partly to task-specific location hints. Keep such hints out of reusable guides. |
| Should a model revise its own edit? | [Self-repair experiments](https://arxiv.org/abs/2306.09896) find variable returns from model-generated feedback. [Repair-loop experiments](https://arxiv.org/abs/2607.05197) show sensitivity to feedback design and iteration limits. Freeze both before collecting responses. |
| What should a test establish? | [SWT-Bench](https://arxiv.org/abs/2406.12952) studies reproducing real issues. [TestPrune](https://arxiv.org/abs/2510.18270) uses existing tests for reproduction and patch validation. [Beyond Fail-to-Pass](https://arxiv.org/abs/2607.19843) finds cases where a generated test and fix share the same mistake. Keep independent grading even after a test changes from failing to passing. |
| What can a failed edit teach us? | [PAIR-Bench](https://arxiv.org/abs/2607.01360) tracks progress and regressions across revisions. In the [installed guide study](muse-installed.md), both conditions see only production-source feedback. Keep improvements in edit applicability separate from the publisher's final verdict. |

Two findings qualify how to interpret failures. [The Regression Tax](https://arxiv.org/abs/2607.22520)
reports that even an unused description can change behavior in office
automation. [A study of skill-induced failures](https://arxiv.org/abs/2608.11888)
found cases where relevant guidance displaced task requirements. These
are possible explanations to test here. A paired loss alone cannot
distinguish them from ordinary variation. Keep baseline-only successes
separate from failures shared by both conditions.

## Development priorities

1. **Match evidence to what users install.** Pin the package manifest,
   guide, linked resources and installed entrypoint. Record what the
   agent could access and what it actually read. Compare the same Muse
   deployment without the skill and with it. Match ordinary tools, time
   and generation limits. Label text-only studies separately.
2. **Choose tasks independently.** Use original publisher populations
   with relevant operations and executable grading. Check feasibility
   on development tasks. Retain every assigned outcome, including easy
   successes and failures in both conditions. Never select final items
   because of an observed baseline miss.
3. **Test discovery separately.** Use fresh user tasks with independently
   assessed acceptable guides and cases where none applies. Compare
   by-name access and task search offline. Report missed applicable
   guides and irrelevant suggestions. Run a separate paired study of
   ordinary discovery only when the installed path is supported.
4. **Fix the first demonstrated failure.** Distinguish missing access,
   absent evidence, a wrong decision, failed delivery and grader drift.
   Make one general change, state a counterexample and verify preserved
   behavior. Use existing tools for mechanical checks when both conditions
   have them. [Anthropic's design guidance](https://www.anthropic.com/research/equipping-agents-for-the-real-world-with-agent-skills)
   and [OpenAI's evaluation guide](https://developers.openai.com/blog/eval-skills)
   describe staged access and repeatable outcome checks.
5. **Confirm on untouched work.** Freeze each candidate before viewing
   new tasks. Keep [development identities](../data/muse_development_tasks.json)
   out of confirmation. Report paired gains, losses and uncertainty per
   family. Require [at least 2,000 distinct pairs across four established
   benchmarks](muse-benchmarks.md#final-benchmark-coverage) and enough
   evidence for each specific claim. Do not rank skills by token use.
