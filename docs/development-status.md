# Development status and implementation handoff

Continue single-session development on `main`. Check the current commit
before applying any dated result.
[Work order](../data/development_plan.json) · [Implementation plan](improvement-plan.md) · [Review queue](improvement-plan.md#next-bounded-cpu-review-queue)

## Deployment decision for 29 December

**First decision.** Hold expansion of automatic delivery. On the [fresh sample](../artifacts/research/2026-12-29/screened-python-results/README.md),
the HumanEval+ gain depended on one answer, MBPP+ tied and the MBPP
base-only loss repeated in both orders. Search offered nothing on 24
requests. The [next control run](../artifacts/research/2026-12-29/procedure-qualification/README.md)
found that the EvalPlus release rejects its own HumanEval/32 reference.
Do not score the two-suite design. Only the [separate MBPP+ study](../benchmarks/agent-effectiveness/development/muse-python-procedure/README.md)
qualified for collection. Measure discovery separately. Follow
the [implementation sequence](improvement-plan.md#implementation-sequence-by-expected-impact).

**Early alpha. Keep deployment on hold.** The collection supports
controlled development experiments. A successful
installation cannot establish that the agent selected a useful guide or
solved more tasks. There is no defensible deployment percentage or date.

| Evidence | Verified scope | What would change the decision |
| --- | --- | --- |
| [Skill review](../data/improvement_ledger.json) | 673 entries across 15 categories. Research complete for 140 and revision complete for 74, including the [Next.js cache review](../artifacts/research/2026-12-29/turbopack-cache/observations.json). Nine evaluations in progress, none complete. | Close the nine scoped evaluations first. Require an independent task, exact installed bytes and an evaluated outcome or document the specific missing capability. Resolve remaining entries by category. |
| [Maintained versions](../data/improved_skills_manifest.json) | 132 packages marked unbenchmarked. Of 130 portable guides, 29 now declare 86 procedures. The [four latest testing reviews](../artifacts/research/2026-12-29/test-evidence/README.md) include controls for omitted tests, incomplete trials and misleading browser results. | Match the tested revision and delivered instructions to each package. Record explicit use and automatic selection separately. Never transfer an earlier score to a changed version. |
| [Paired development](muse-order.md) | 196 earlier pairs. On [24 different tasks](../artifacts/research/2026-12-28/revised-python-results/README.md), the revised guide gained 8.33 points on HumanEval+ and 12.50 on MBPP+ with explicit delivery. MBPP base-only results fell 8.33 points. | On [another 24 tasks](../artifacts/research/2026-12-29/screened-python-results/README.md) HumanEval+ gained 4.17 points and MBPP+ tied. The library made no recommendation in either sample. |
| [Independent evidence](muse-benchmarks.md#final-benchmark-coverage) | Zero qualifying tasks and zero qualifying suites. The [earlier draw rehearsal](../artifacts/research/2026-12-29/publisher-draw/README.md) preceded eight [automatic exclusions](../data/muse_publisher_reservations.json). After [24 screened tasks](../artifacts/research/2026-12-29/screened-python/README.md) and [48 matched assignments](../benchmarks/agent-effectiveness/development/muse-python-procedure/allocation.json), 4,050 unshared prompts remain. Of these, 194 require further review, leaving 3,856 candidates. [Reasoning controls](../artifacts/research/2026-12-29/publisher-reasoning/README.md) exercised grading on 1,864 pairs. [Strict IFEval controls](../artifacts/research/2026-12-29/publisher-ifeval/README.md) covered 499 more. Both used synthetic replies. [EvalPlus](../artifacts/research/2026-12-29/publisher-evalplus/README.md) ran native controls on two tasks. The [restricted BigCodeBench screen](../artifacts/research/2026-12-29/publisher-bigcodebench/README.md) leaves 2,980 candidates across six suites before further review. | Verify rights, overlap and native grading. Register at least 2,000 distinct tasks across at least four established benchmarks. Adjust for related tasks and multiple claims. No development repeats count. |
| Distribution | The [Python project](../pyproject.toml) declares an empty package list. The [skill archives](installation.md) are a separate deliverable. | Define the intended payload, notices and supported hosts. Verify isolated installation, relocation, rollback and cleanup on a clean host. Compare actual contents to the proposed revision. |
| Hosted checks | On [78575e22](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/78575e229a9ff0f7b8058b975f9996e4615970fe), seven of ten push workflows passed, including [offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52565245490). Three gates reported findings. Two earlier failures remain unverified on this push. | Resolve the failures below. Require terminal acceptance of every applicable workflow on the candidate, including coverage processing and jobs outside the push subset. |

### Hosted failures and repair order

The earlier [inventory at acb46005](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/acb460059f4440735ccfa5397a08d9c2da73e4b3)
covered 48 active workflows across multiple revisions. It recorded 43
passes and five failures. The release workflow remained disabled.
[Design search](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52343393504)
passed on all eight targets. [Profile cleanup](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52166576707)
also passed after its earlier failure. Recheck the [run history](https://docs.github.com/en/rest/actions/workflow-runs)
by workflow path and event. A newer scheduled pass cannot clear a failed
push. Look up missing paths separately when the search reaches 1,000 runs.

**[Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52380296616)**
passed after the [Ubuntu scan timeout](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52350802788/job/161917655639)
and [Windows compiler timeout](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52376224232/job/162004820620).
The [Windows coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52380296616/job/162018813446)
recorded 8,682 passes and 138 skips. The [Ubuntu coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52380296616/job/162018813238)
recorded 8,553 passes and 267 skips. Both used Python 3.14.11. The
workflow also passed coverage processing and portable parity. The latest
compatible dependency job runs on schedule or manual dispatch. A push
does not exercise that job.

A later [Ubuntu 3.11 run](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52478007933/job/162345385145)
failed while copying a temporary Git repository. The fixture now
[finishes Git maintenance before copying](../artifacts/research/2026-12-29/package-fixture-maintenance/review.json).
The [same matrix job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52485575125/job/162370615283)
passed with Git 2.56.1. It recorded 8,670 passes and 267 skips.

The first three failures below recurred on
[e7612c90](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/e7612c907df90d162468bdb1b3bd6b1e909afbb7).
The [alert budget](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52533577440/job/162535913279)
counted 84 against two allowed. The [dependency audit](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52533577400/job/162532991620)
reported the same Pillow advisory and the [history scan](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52533577327/job/162532990012)
reported 674 matches. The other two failures come from separate runs.
Use each job's own revision.

1. **[CodeQL alert budget](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52496620632/job/162411191699).**
   The analyses ran. The gate counted 84 open alerts against a limit of
   two. In the earlier inventory all 84 mapped to 23 files in 13 locked skill directories from
   eight sources. Reconcile the original alert IDs privately by source
   revision. Start with the two projects below. A repaired overlay does
   not correct an alert in an unchanged mirror.
   - The PowerPoint source accounts for 50. Compare the pinned v6.6.0
     with [v8.3.0](https://github.com/hugohe3/ppt-master/releases/tag/v8.3.0).
     The [recorded hold](../data/source_admission_holds.json) concerns
     a different candidate. Require a fresh source, license, resource
     and compatibility review. Keep the [editor notice](ppt-master-security.md).
   - The DevOps source accounts for 17. Its [latest stable release](https://github.com/akin-ozer/cc-devops-skills/releases/tag/v1.0.0)
     still matches the pin. Require corrected upstream content before
     refreshing it. Even fixing both groups would leave 17 alerts across
     six other sources. Verify each affected package, regenerate from
     accepted upstream revisions and reconcile the same IDs after analysis.
     A missing analyzer or excluded path cannot establish closure.
2. **[Dependency audit](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52496620510/job/162407773860).**
   The local replay checked 195 locked versions and reproduced the sole
   finding, CVE-2026-137940 for Pillow 13.0.0 in three locks. Follow the
   [Pillow update procedure](#p7-dependency-and-workflow-maintenance).
   Keep the dependency gate blocking until all three environments pass.
3. **[Secret scan](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52496620516/job/162407774691).**
   Gitleaks reported 674 historical matches. This does not identify 674
   distinct secrets. Keep raw diagnostics private. Reconcile occurrences
   by detector, distinct content and introducing revision. Preserve a
   mapping from every reported occurrence to its disposition. Escalate
   confirmed exposure for revocation before considering history changes.
   A clean current patch cannot clear historical matches. Require full
   history verification and keep the original detector coverage.
4. **[Windows baseline discovery](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52166576635/job/161311584583).**
   The worker lacked the process container API. The [standard hosted
   inventory](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
   lists Windows 11 on Arm64. This trial requires x64. No repository
   runner was registered at review. Qualify an isolated compatible x64
   worker with the [existing controls](native-benchmark-controller.md#screen-a-worker-before-context-capture)
   before changing the workflow target. Require all 19 scripted sessions.
5. **[Native controls](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52166576577/job/161311584496).**
   The latest stable LLVM release differed from the pin. After the P8
   hold ends, requalify the official archive and its consumers together.
   Preserve the latest-release check.

The read-only source check resolved 11 current pins and 14 newer
revisions among 31 lock records. Four owner sources stayed outside
the check. Two EvoLinkAI repository lookups returned HTTP 404 through
both authenticated and public requests. Preserve their provenance and
verify the source identities before any replacement. Of the 84 open
alerts, 65 map to six sources with newer revisions. The remaining 19
map to two sources already current under their selection policies.
An update may resolve **none** of these alerts. Check the original
inventory after each admitted source change. Require a reviewed upstream
correction for anything still present.

The inventory describes existing hosted results. Keep the P8 boundaries
on scanner and history changes. Preserve all thresholds and workflow
failures. A later source release or an advisory listing alone is
insufficient evidence that a problem has been resolved.

### Sequence for the next candidate

- **P7 and P9.** Reconcile each failing job with the exact source tree.
  Prepare affected lock graphs and source candidates separately. Verify
  each installation and workflow before combining changes.
- **P1–P5.** The revised Python comparison found gains with explicit
  delivery, one full-suite regression and no automatic offers. Test
  relevance and abstention on independently labeled tasks before changing
  the default recommendation policy. Keep the earlier BigCodeBench
  interruption sealed. For repository repairs, give both
  conditions the same public feedback and confirm the failing behavior
  separately from ordinary tests.
- **P3 and P6.** Work by candidate. Check delivery, withheld
  recommendations, independent grades and practical regressions before
  using untouched tasks. The filtered library cohort allows at most
  108 balanced fresh tasks. Under the [illustrative assumptions](muse-benchmarks.md#how-much-confirmation-is-enough),
  the chance of clearing both rules at that size is 58.16% for one
  claim or 36.15% per claim across four Bonferroni-adjusted comparisons.
  These are planning calculations. Increase independent coverage through
  separately justified populations before sampling.
- **P10 and P11.** Complete the compatibility and layout review after
  the evidence gates. Reproduce the final package, documentation,
  approvals, native results and hosted checks from one revision. Report
  residual gaps to the owner. Do not tag or release.

Recheck the [work order](../data/development_plan.json) with
`python tools/report_development_plan.py --task P11 --blocking --json`.
Recount skill stages with `python tools/manage_improvement_ledger.py --check --json`.
Stages overlap. Never add their percentages or infer completion from
the number of work packages.

## Release decision and next implementation steps

**Hold release.** The current evidence supports local package and SDK behavior.
Only [Muse without skills vs. Muse with a skill](muse-benchmarks.md) is active.
The [first paired run](../artifacts/research/2026-12-26/muse-pairs/README.md)
recorded 40 ties. All raw answers passed. After publisher extraction
each condition passed 39 of 40. On [12 separate IFEval tasks](../artifacts/research/2026-12-26/muse-ifeval/README.md),
Muse completed 10 prompts without guidance and 9 with it. The one loss
coincided with truncation. On the [remaining 28 eligible prompts](../artifacts/research/2026-12-26/muse-ifeval-followup/README.md),
the shorter guide tied at 23/28.
Keep these guides opt-in. See the [evidence limits](benchmark-validity.md).

The [AIME 2025 comparison](../artifacts/research/2026-12-26/muse-aime/README.md)
recorded 10/30 versus 17/30 exact matches under local settings. The last
digit sequence in each of the nine corresponding baseline misses already
matched the key. On [AIME 2026](../artifacts/research/2026-12-27/muse-aime26/README.md)
both arms had the same explicit format. Each scored 16/30.
The complete replacement after a restart
missed its advancement rule. The first two questions may have been
seen before. Keep the guide experimental. Avoid further tuning on either year.

The [original chart](skill-effectiveness.md) contains 140 pairs.
Only 24 received text matching a portable guide. A separate
[installed Python study](../artifacts/research/2026-12-27/muse-python-transfer/README.md)
assigned the installed guide on 24 new tasks. HumanEval+ tied at
11/12. MBPP+ rose from 8/12 to 9/12. In the [repeat](../artifacts/research/2026-12-28/python-order-results/README.md),
the guided MBPP+ score stayed at 9/12 while the baseline changed
from 8/12 to 9/12. HumanEval+ tied in both orders. The study
rebuilds the [pinned guide](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/1a775a53cca98aad1520cf370e5a2e2a6c0d44fd/included/improved/skills/python-ordered-work/SKILL.md).
The [revised guide](../artifacts/research/2026-12-28/ordered-transformations/README.md)
now supports [reasoning from the supplied request](../artifacts/research/2026-12-28/prompt-procedure/README.md)
without project access. Offline search offered the guide on 2 of 48
previously used full Python requests. The [revised comparison](../artifacts/research/2026-12-28/revised-python-results/README.md)
recorded three full-suite gains in both orders. The one loss appeared
only when the guide came first. First-ranked results lacked action
declarations on 14 tasks and needed unavailable actions on ten.
Permission filtering alone would return the same guide for every task.
Keep these results separate from the earlier task populations.

The [BigCodeBench follow-up](../artifacts/research/2026-12-28/muse-library-results/README.md)
used the earlier guide. Muse improved on five tasks, regressed on one
and tied on 26. Both groups gained passes. All 64 grades replayed.
Every difference occurred when the guide came first. The
[order diagnostic](../artifacts/research/2026-12-28/library-order-interruption/README.md)
stopped during request 36 when the shared host reached its memory limit.
It produced no grades. Keep the guide fixed. Resolve capacity and order
effects before drawing independent validation tasks.

These development samples and repository repair studies do not count toward the
[final benchmark requirement](muse-benchmarks.md#final-benchmark-coverage).

The [SWE-bench Multilingual controls](../artifacts/external-benchmark-integrations/swe-multilingual-v1/README.md#can-a-real-repair-be-graded)
reserved 27 repositories. One of three development environments reproduced
the expected failure and passed every test after the publisher repair.
Keep the other two on hold. Neither arm repaired the [clean task](../artifacts/research/2026-12-27/muse-repair/README.md). The
unguided edit changed nothing. The guided patch applied and reproduced
the original failure on two independent checkouts. Retire this issue.

On the [seven subsequent Carbon issues](muse-navigation.md), unguided
Muse solved one and guided Muse solved none. The [PHP-CS-Fixer study](../artifacts/research/2026-12-27/muse-transfer/README.md)
recorded 1/4 versus 0/4 with a revised guide. Six environments remain
on hold. Retire both projects from new efficacy claims.

The [installed guide replay](../artifacts/research/2026-12-27/muse-installed/README.md)
added optional selection and mechanical review to the same four tasks.
Only one of four final guided edits applied. Without guides, all four
applied and one resolved the issue. Two grading runs agreed on the same
captured bytes. Muse selected the test-driven guide every time without
access to a runner. Keep this menu experimental.

The [source lookup comparison](../artifacts/research/2026-12-27/muse-lookup/README.md)
moved one eligible procedure ahead of source selection. Both arms
solved the same one of two fully scored issues. Two pairs remained
incomplete on repeated grading. The [capture and replay
procedure](muse-benchmarks.md#replay-the-search-experiment-without-another-model-run)
executes both conditions before interpreting their logs. Use it for
reviewed historical inputs. Preserve the original scores. Before new
inference, verify parser compatibility on the proposed environments
and specify how missing case records affect the final analysis.
A separate [project test control](../artifacts/research/2026-12-27/ordinary-tests/README.md)
found seven of eight expected test files on neutral edits. All four
checkouts detected a known incorrect format name. The same selection
rule caught six regressions on one of four unresolved [earlier
submissions](../artifacts/research/2026-12-27/ordinary-tests/submissions.json).
The other three passed. Require separate reproduction of the reported
behavior before treating feedback as evidence for a fix.

An [offline replay of eight drafts](../artifacts/research/2026-12-27/draft-feedback/README.md)
found two editor rejections, two drafts with assertion failures, one
with test errors and three that passed ordinary checks. Only two final
patches matched the tested drafts. No feedback went to Muse.

A [separate reproduction](../artifacts/research/2026-12-27/issue-reproduction/README.md)
caught two failed final repairs that passed ordinary tests. A third
failure passed both checks. Independent grading remains essential.

A [review of the same four drafts](../artifacts/research/2026-12-27/muse-review/README.md)
gave both conditions identical ordinary test and public example feedback.
Both solved 1/4. Guided Muse kept two drafts that failed grading.
Unguided revisions on both also failed. Both answers on the remaining
unsolved issue hit the output limit. Keep the guide experimental.

The [revised verification procedure](../artifacts/research/2026-12-27/repair-verification/README.md)
checks whether the named failing case recovered and whether other cases
regressed. It still needs an independent Muse comparison. The supplementary
[SWE-Gate inventory](../artifacts/research/2026-12-27/swe-gate/README.md)
found repeated defects and an unresolved publisher check. It contributes
zero confirmation tasks.

Before another comparison, qualify each new project's test selection,
failure reproduction and edit format. Verify the review can distinguish
a known failure from missing evidence. Freeze the delivery method and
budget for both conditions. Use fresh tasks for transfer and reserve
the confirmation set. Keep publisher inputs separate from review.
Earlier deployments below cannot serve as Muse baselines.

The [SkillsBench comparison](research-skillsbench-native.md#did-either-skill-improve-the-result)
tested the two packaged guides and shorter drafts on one exposed task.
Neither draft met its advancement rule. Verify skill IDs against the actual
requests before inference. Exclude this task from confirmatory samples.

The [EvalPlus pilot](evalplus.md) compared Python guidance on two public
sequence-processing subsets. The longer guide showed no advantage. Verify the
shorter revision on new tasks before drawing conclusions. Freeze the
delivery format before inference and report raw and publisher-extracted
answers separately.

The [second TestEval pilot](recognized-skill-benchmarks.md#how-did-the-revised-guide-perform-on-fresh-tasks)
found no fault-detection advantage on 12 fresh public tasks. The
[guide used in that pilot](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/adcd3f3d0e9e4455593e4badb7edf1d2fb42064c/included/improved/skills/tdd-workflow-current/SKILL.md)
used more total tokens than either control. Both pilot cohorts are now
exposed. Keep them for regression checks only.

The current testing guides are experimental. The
[December 26 controls](../artifacts/research/2026-12-26/testing-guidance/controls.json)
show how a suite can lose a case without changing its totals and how a
passing assertion can miss incorrect results. The new pytest comparison
checks case identities and reported outcomes. Evaluate the revised guides
against unguided Muse on unseen tasks before claiming a model benefit.

The [reference feedback study](testeval-reference-feedback.md) checked
test-body calls and gave each second-cohort reply one revision. The revised
guide still showed no advantage. Keep it experimental. The
[workspace rehearsal](testeval-reference-feedback.md#rehearse-a-file-based-test-session)
replayed 36 scripted reference runs on the 12 exposed tasks. It distinguished
all 12 passing cases that skipped the supplied method from the 24 cases that
called it. [Control results](../artifacts/research/2026-12-26/testeval-workspace/review.json)

The [sealed workspace](testeval-reference-feedback.md#seal-and-grade-the-final-tested-file)
controller then delivered the exact tested bytes for all 12 tasks. All 12
publisher grades and 24 altered-program outcomes were recomputed from
the native reports offline. Four
deliberately stale submissions were rejected before private grading.
[Scripted control results](../artifacts/research/2026-12-26/testeval-sealed-workspace/review.json)

The [case comparison](testeval-reference-feedback.md#compare-two-public-attempts)
found changes in failure identity, case order, method calls and case membership
that left the aggregate feedback unchanged. The controller now checks each
case in order before accepting a sealed grade. All 12 earlier receipts
[replayed successfully](../artifacts/research/2026-12-26/testeval-case-comparison/review.json).

Before spending a fresh cohort, verify that an isolated agent can inspect
the component, run tests and revise its work using public feedback. Capture
the worker's tool calls and shutdown independently. Keep the altered programs
and grader output private. Give both conditions the same tools and budget.

1. **Freeze one candidate.** Bind the source tree, skill payloads, runner and grader
   to one manifest. Verify the patch on a clean checkout. Invalidate affected
   results when any input changes. Run full regression and hosted checks on the
   eventual published head before relying on them.
2. **Qualify isolation before spending model runs.** Use the approved Muse route in
   a clean environment. Capture the effective instructions and available skills
   for the unguided and collection conditions. Reject a baseline
   that can discover unrelated host skills. Require a publisher grade on each arm
   of a matched pilot under identical budgets before expanding the study.
3. **Separate package delivery from scoring.** Keep the locked mirror read-only.
   Put corrections in maintained packages. Execute reviewed examples against
   pinned dependencies with explicit boundaries between local fixtures and live
   services. [Cosmos example replay](../artifacts/research/2026-12-18/cosmos-references/README.md)
   covers the synchronous request path. Live service behavior remains open.
4. **Decide on held-out outcomes.** Freeze task IDs, exclusions, minimum effect,
   uncertainty method and cost limits before evaluation. Compare paired publisher
   scores against the matched baseline, report interruptions and resource costs, and
   restrict claims to tested models and tasks. Use development failures for
   redesign and reserve unused tasks for confirmation. Keep publication on hold
   when a comparison is inconclusive.

## Implementation order for the next candidate

| Boundary | Implementation and exit check |
| --- | --- |
| Source to installation | Reconstruct the exact candidate from its parent in a clean checkout. Compare file digests, build the portable library twice and verify both installations without a host profile. |
| Installation to agent | Inventory the effective instructions and tools inside each Muse session. Reject extra skills in either condition. Check teardown after a timeout as well as a normal exit. |
| Agent to grader | Capture relative paths, lengths and digests before transferring outputs. Compare the staged inventory with the original. Record any transformation as a separate diagnostic control. Replay missing dependencies, missing files and the publisher reference in the specified environment. |
| Grader to study | Require a valid native report and the frozen case inventory. Record task deliverable checks separately from the publisher score. Exclude unsuitable tasks before sampling. Run one matched two-condition pilot, then freeze the analysis and untouched confirmation set. |
| Study to release decision | Report paired differences, uncertainty, costs and missing attempts for each condition. Recheck the final source and hosted jobs together. Keep unsupported claims out of the release decision. |

The [SkillsBench replay](research-skillsbench-native.md#skillsbench-v11-replay)
shows why the transfer check matters. A filename change alone changed the
reward. Develop these checks in the shared runner so individual skill packages
cannot silently repair submissions or change the scoring rules.

## Current position

See the [deployment decision](#deployment-decision-for-29-december) for the
latest reviewed revision. The following checkpoints preserve earlier failures.

At [fddd9f6a](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/fddd9f6aedff3b5f1710ee16500e4900434eaad3),
all five [validation jobs](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52288524650)
passed, including the Python inventory checks. The workflow was cancelled
because [Windows report compatibility on Python 3.13](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52288524650/job/161706127858)
was cancelled during checkout. The later [validation run](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52314194454) passed. The
[dedicated inventory workflow](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52286822470)
passed on the preceding revision. The three scanner failures remain open.

At [5a288aa7](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/5a288aa7517c3a2a9e5b0c128e816c0f2189cc78),
six of ten push workflows passed.
[Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52268858471)
found a stale input digest in all five Python inventory checks. Fresh
runs on the five target environments yielded 124 passes and one expected
skip. See the [requalification](../artifacts/repaired-skill-readiness/docs-from-code-python-inventory-v1/qualification.json).
[pip-audit](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52268858576),
[Secret scan](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52268858549)
and [CodeQL](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52268858515)
also failed. These remain open.

At [1a775a53](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/1a775a53cca98aad1520cf370e5a2e2a6c0d44fd),
seven of ten push workflows passed, including
[offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52170727998).
[pip-audit](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52170727979),
[Secret scan](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52170727955)
and [CodeQL](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52170727951)
failed. Windows baseline discovery and native fuzzing did not run on
that push. Their earlier failures remain open.

At [4e1fbddb](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/4e1fbddbe4abdc0a5cd83b05211303cf4e3c6d60),
11 of 16 push workflows passed. [Windows backend validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52166576618/job/161311584983)
passed after the [output capture fix](../artifacts/research/2026-12-27/windows-capture/README.md).
Five workflows still failed.

| Workflow | Last observed failure |
| --- | --- |
| [Windows baseline discovery](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52166576635/job/161311584583) | The hosted worker lacked the process container API. Qualification stopped before CLI setup. |
| [Native fuzzing contracts](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52166576577/job/161311584496) | The pinned LLVM release no longer matched the latest stable release. |
| [pip-audit](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52166576621/job/161311584811) | The audit flagged Pillow 13.0.0 in three locks and listed no fix. See [dependency maintenance](#p7-dependency-and-workflow-maintenance). |
| [Secret scan](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52166576679/job/161311584973) | The Git history check failed. |
| [CodeQL](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52166576770/job/161313794881) | The open alert count exceeded the allowed limit. |

Keep the gates enabled and the remediation hold in place. Recheck all
applicable jobs against the release candidate. An earlier workflow pass
cannot establish that a later revision passes.

- Run `python tools/manage_improvement_ledger.py --check --json` for current research, revision and evaluation counts under `phase_totals`. The [maintained manifest](../data/improved_skills_manifest.json) tracks packaged work separately. A packaged skill may still need evaluation.
- Four maintained Azure Storage examples cover blob downloads, file listings, byte offsets and queue receipt renewal. [Example checks](../artifacts/research/2026-12-18/storage-examples/README.md) [Findings and SDK replay](../artifacts/research/2026-12-18/storage-contracts/README.md)
- The [Python Service Bus skill](../included/improved/skills/azure-servicebus-python/SKILL.md) includes a replay exercise with SQLite and a read-only dead-letter inspection example. Offline checks cover lock expiry, a lost completion response and concurrent redelivery. Live broker and model trials remain open. [Evidence](../artifacts/research/2026-12-15/servicebus-python-delivery/review.json)
- The [Python Event Hubs skill](../included/improved/skills/azure-eventhub-python/SKILL.md) includes ordered batching and checkpoint examples. The sync and async guides ran with real SDK clients and simulated delivery. Live restart, ownership transfer and independent model comparisons remain open. [Evidence](../artifacts/research/2026-12-15/eventhub-python-delivery/review.json)
- The [GPU workload skill](../included/improved/skills/gpu-workload-evaluation/SKILL.md) includes a CPU simulator check and an optional hardware probe. On one Windows host, NumPy won at 257 elements and OpenCL at 262,144 and 1,048,576. The ordering changed at 65,536. These are measurements of one vector operation. Agent effectiveness remains untested. [Method and measurements](../artifacts/research/2026-12-14/gpu-workload-evaluation/review.json)
- The frozen publisher development cohort contains 12 tasks and 36 scheduled slots. The retained preflight records zero common admissions and zero counted attempts. Three tasks declare both the original build and unit-test stages. [Frozen selection](../benchmarks/agent-effectiveness/development/swe-skills-pilot-v1/selection.json) · [Publisher preflight](../artifacts/research/2026-11-13/cohort-execution-preflight/matrix.json)
- Native CPU controls exported, verified, and extracted all 29 portable maintained packages together in a 268-file ZIP payload. The archive preserves original instructions, notices, and raw Git identities. Aggregate distribution licensing and Python distribution contents still need an owner decision. [Architecture review](repository-architecture-review.md) · [Maintained delivery evidence](../artifacts/research/2026-12-03/portable-package-verification/controls.json)
- [Codex 0.180.0](../artifacts/research/2026-12-26/codex-0180/README.md) passed 32 Windows context checks and the Linux scripted worker checks. Windows activation passed for the 126-guide library router and a 40-guide direct selection. The full direct installation hit the process limit at startup. Clean Windows discovery and signed-in evaluation remain open.
- Codex 0.177.4 passed fresh installation, verified reuse, and all 21 native context checks. Its app server discovered six skills in each isolated package and zero in the empty control. The original Black grader scored the scripted edit 19/19, a deliberately flawed edit 11/19, and the unchanged tree 0/19. The native boundary qualification covers anonymous scripted controls. The signed-in comparison remains pending. [Codex qualification](../artifacts/research/2026-12-13/codex-0177-runtime/review.json)
- Windows subject dependency setup and the original Black grader passed from a relocated artifact path containing spaces and Unicode. The dependency checker and the subject shell loaded native Python extensions beyond the Windows legacy path limit. [Windows relocation controls](../artifacts/research/2026-12-13/windows-native-dependency-paths/review.json)
- uv 0.13.15 passed cold setup and reuse for both managed Windows Python profiles and offline replay of the Linux development, runtime and reporting locks. Native benchmark installs use a private temporary cache. [Installer qualification](../artifacts/research/2026-12-13/uv-01315-managed/review.json)
- Semantic search now limits Git to requested literal paths. On the Windows-mounted WSL checkout, the original three-file inventory hit its 60-second timeout and scoped inventory completed in 0.288–0.294 seconds across three runs. Native Linux indexing and search passed on the same checkout with the socket on a Linux filesystem. [Source inventory and native search controls](../artifacts/research/2026-12-13/scoped-semantic-inventory/review.json)
- The maintained property-testing skill now covers fixture lifetime and reproducible failure replay. Eight oracle checks, seven Hypothesis fixture and replay checks, and 120 fast-check state sequences passed. All six deliberate defects replayed. [Property-testing qualification](../artifacts/research/2026-12-13/property-testing-replay/review.json)
- TestGenEval's original reporter was exercised with matching complete and incomplete log rosters. The results retain omitted rows and clipped coverage declines as reporting findings. [TestGenEval reporter controls](../artifacts/research/2026-12-13/testgeneval-reporter/review.json)
- TestGenEval's original evaluator reproduced five scripted outcomes in two fresh containers. A separate public Marshmallow development task produced three matched Qwen3.5 9B predictions with fixed budgets. The retained results cover the three treatment conditions and keep native correctness, coverage, mutation, and token outcomes separate. [Native evaluator controls](../artifacts/research/2026-12-14/testgeneval-native-evaluator/review.json) · [Measured development trial](../artifacts/research/2026-12-14/testgeneval-marshmallow-qwen35/review.json)
- The first six frozen output-budget conditions ran on a published pvlib task. The publisher grader recorded test acceptance and filtered coverage. The independent mutation control was interrupted at 173 of 2,191 jobs. [Budget comparison and replay](../artifacts/research/2026-12-14/testgeneval-pvlib-budget-study/REPRODUCE.md)
- A second frozen block ran six pydicom conditions across both output budgets. An independent publisher mutation checkpoint advanced from 3 to 6 of 831 jobs across fresh leases. [Budget comparison and checkpoint replay](../artifacts/research/2026-12-14/testgeneval-pydicom-budget-study/REPRODUCE.md)
- The 24-slot TestGenEval Lite frame records 24 attempted requests and 24 native acceptance and coverage results. Astroid required a 53,248-token context for the complete original input. PyVista fit 32,768 tokens. [Astroid results](../artifacts/research/2026-12-14/testgeneval-astroid-budget-study/REPRODUCE.md) · [PyVista results](../artifacts/research/2026-12-14/testgeneval-pyvista-budget-study/REPRODUCE.md)
- Three saved pydicom predictions completed all 831 native mutation jobs each. The filtered mutation results cover one task and one seed. Every frozen output still failed unfiltered acceptance. [Native mutation comparison and replay](../artifacts/research/2026-12-14/testgeneval-pydicom-full-mutation/REPRODUCE.md)
- The official Codex CLI ran a matched Qwen3.5 9B comparison on the public Black task. 2 conditions received diagnostic grades. Windows tool-launch quota failures affected all three arms. [Black comparison and replay](../artifacts/research/2026-12-14/black-native-qwen35-comparison/REPRODUCE.md)
- Windows job notifications now mark process-limit interruptions explicitly. The Black rerun retained 2 such observations and 0 original publisher grades. [Runner qualification and matched rerun](../artifacts/research/2026-12-14/windows-agent-process-limit/REPRODUCE.md)
- Controlled Windows shell trials reproduced stalled launches under deep temporary paths. The runner now chooses a path within the measured budget. The recovery completed 7 exits across 8 tool calls, including the poll of a yielded command. [Windows shell path qualification](../artifacts/research/2026-12-14/windows-native-shell-paths/REPRODUCE.md)
- The unguided trial earned 19/19 on the short-workspace Black comparison. The property-testing and Karpathy trials reached their shared 480-second limit and remained unscored. The baseline reached the accuracy ceiling for this task. [Short-workspace benchmark and replay](../artifacts/research/2026-12-14/black-native-short-workspace-study/REPRODUCE.md)
- The revised property-testing instructions used 302 fewer input tokens per case than the earlier maintained revision across four matched TestGenEval tasks. All four conditions failed unfiltered acceptance on all four tasks. The revision remains experimental because this study did not meet its development advancement rule. [Four-condition TestGenEval study](../artifacts/research/2026-12-14/testgeneval-property-guidance-revision/REPRODUCE.md)
- The [PBT-Bench comparison](pbtbench.md) has a verified metadata inventory and an offline analyzer. None of the 900 planned assignments has run. The next steps are independent runner controls and a verified subject route. [Metadata and arithmetic checks](../artifacts/research/2026-12-15/pbtbench-frame/review.json)
- The [diagnostic comparison](../artifacts/research/2026-12-15/testgeneval-diagnostic-comparison/REPRODUCE.md) found zero repairs with either numeric feedback or a draft excerpt across 12 pairs. The [testing skill](../included/improved/skills/property-testing-current/SKILL.md) now distinguishes an incorrect expectation from an implementation defect and checks for lost detections. This revision has functional controls only.
- The [focused repair study](../artifacts/research/2026-12-15/testgeneval-focused-repair/REPRODUCE.md) recorded 0/24 recoveries. Thirteen responses could be applied. Four lost a previous pass. No revision demonstrated detection of a new fault.
- The [revision study](../artifacts/research/2026-12-15/testgeneval-revision-feedback/REPRODUCE.md) recorded 0/20 intact passes. With feedback, the experimental instructions and ordinary prompt produced identical files on all four tasks. The candidate remains experimental.
- The [intact-file follow-up](testgeneval.md) ran all 32 submissions from both TestGenEval comparisons. Ten failed during collection and 22 had failing test calls. The 30 passing rebuilt suites contained selected fragments. Verify the separate whole-file results with `python tools/validate_intact_test_runs.py --check`.
- The Linux crawler admission verified 97 installed distributions, 87 provider source files, and 289 browser files. Six official public pages had native, scope-reviewed captures in that qualification. [Linux crawler controls](../artifacts/research/2026-12-02/linux-crawler-admission/controls.json)
- The Linux crawler installer passed cold setup with networking disabled, reuse, and relocation with a space and a non-ASCII character in the path. Fresh browser download and a public page capture passed separately. Two independent offline source builds reproduced the exact wheel used by that installer. [Linux setup controls](../artifacts/research/2026-12-02/linux-crawler-setup/controls.json) · [Linux build controls](../artifacts/research/2026-12-02/linux-wheel-builder/controls.json)
- The distribution inventory checked 29 of 31 pinned upstream trees. The retained Git mirror reconstructed the video skill's exact original root tree and MIT notice. The music scope retains its recorded package notice and still lacks an exact upstream root tree. Both source-lock notices match the original Git blobs and cover 27 catalog entries. Another 32 mirrored skill packages include conventional notice text files. All 30 maintained overlay notices match their recorded normalized digests. Two of those notices have distinct raw Git digests. [Distribution inventory](../artifacts/research/2026-12-01/release-distribution-scope/distribution-inventory.json) · [Source notice recovery](../artifacts/research/2026-12-04/exact-research-and-evaluator-receipts/source-notice-controls.json)
- Release publishing is manually disabled. The owner separately authorizes any release, tag, or reactivation. P8 retains the scanner, alert, and history hold. [Release workflow](../.github/workflows/release.yml) · [Release criteria](improvement-plan.md#p11--exact-revision-readiness-evaluation-without-releasing)

## Published development checkpoints

The checkpoint record lists each commit and its verification results. [Development checkpoints](development-history.md#published-development-checkpoints)

## Integration evidence

Catalog reference validation rejects blank identities, required text and assignment scenario IDs. README snapshot diagnostics require one complete heading and distinct expected rows, even when a repeated count is malformed. Nine new regressions and eight existing reference tests passed. Both complete valid CLI reports matched exactly for 673 entries, 19 tracks and 718 scenarios. All ten native input files remained unchanged. [Catalog validator controls](../artifacts/research/2026-12-05/catalog-validator-metadata-contracts/controls.json)

Catalog naming and conflict maps now require distinct nonempty skill identities. Installation names and generated paths are planned before any record update. Sixteen regression cases and eleven existing naming/projection tests passed. The exact 673 catalog entries, 76 conflict members, 80 selected entries and all three generated manifests replayed byte for byte; neither mirror nor source lock changed. [Catalog naming controls](../artifacts/research/2026-12-05/catalog-name-projection-contracts/controls.json)

Maintained-overlay direct calls reject ambiguous selected records and malformed or duplicated current catalog identities. All 16 metadata regressions and 40 existing overlay tests passed. The exact 673-entry catalog and 35-record overlay manifest remained unchanged; five valid and existing diagnostic outcomes matched, including a repeated selection of the wiki-changelog package. No provenance, package admission, or evaluation result changed. [Overlay metadata controls](../artifacts/research/2026-12-05/overlay-metadata-contracts/controls.json)

Complete upstream skill snapshots now reuse directory path ranges and same-named entrypoint indexes. A 200-skill synthetic comparison over 1,623 captured entries reduced full entry enumeration from 417,484 to 1,623. All comparison records and direct captured-order inventories matched; the incomplete-tree fallback stays unchanged. All 24 focused comparison tests passed without network or model execution. [Upstream snapshot controls](../artifacts/research/2026-12-05/upstream-skill-snapshot-index/controls.json)

The chart renderers share exact task and condition validation, stream snapshot counts and reuse one-pass attempt counts. All ten SVGs matched byte for byte in the locked native reporting runtime; 48 plotting tests passed. The wide control reduced token-row reads from 440 to 80 and sensitivity reads from 400 to 40. The streamed synthetic 1,000-attempt control retained at most two live records instead of 1,000. No score or chart meaning changed. [Chart controls](../artifacts/research/2026-12-05/chart-input-streaming-contracts/controls.json)

The paired outcome report reuses exact binomial coefficient sums and identical confidence bounds. All 1,772 tail cases, 290 interval cases, five independent beta references and ten analysis outputs matched. In the 1,000-task candidate-only-one case, the exact upper tail uses one prefix term instead of 1,000 combination terms. A symmetric interval reuses two instead of four bound calls. Direct report identities and integer counts are validated; no score threshold changed. [Paired outcome controls](../artifacts/research/2026-12-05/paired-outcome-numerical-contracts/controls.json)

The source review report now offers a separate recognized-source and other-text breakdown without changing default output. Gap cursors must identify an exact uncovered committed source, and work-order summaries own independent requirement lists. Nine existing CLI outputs and two valid gap pages matched. Two previously fully reviewed provider files retain their exact unchanged line ranges after docstring insertion. The continuation guide documents the distinct denominators. The provider checkpoint also retains its extra out-of-scope native archive qualification failure without changing or rerunning that workflow. [Review report controls](../artifacts/research/2026-12-05/review-report-scope-contracts/controls.json)

Additional completed integration controls are retained with their exact evidence links. [Continuation history](development-history.md#additional-integration-controls)

Earlier integration controls retain the measured results and their source links. [Integration history](development-history.md#earlier-integration-controls)

The detailed component controls are available alongside the published checkpoints. The work order below describes the current prerequisites and open implementation steps. [Component qualification evidence](development-history.md#component-qualification-evidence)

## Work-order status

A proposed coverage-input checkpoint passed local tests but was not approved for publication because the test file contains work outside the current permitted scope. The published coverage implementation is unchanged; retain the candidate privately and do not retry its publication.

| Package | Status | Next acceptance evidence |
| --- | --- | --- |
| P0 Baseline and scope | Complete | Retain the original assessment and update exact-revision observations alongside new checkpoints. |
| P1 Representative execution | Active | A qualified on-demand Muse route with measured resource use. Verify tool actions separately from single responses. |
| P2 Publisher task admission | Active | Complete source-tree restoration, publisher image and dependency identity, every original evaluator stage, and common admission for all retained task conditions. |
| P3 Whole-skill improvement | Active | Source-bound resource dispositions, portable supported changes, exact client activation, and independent evidence per maintained candidate. |
| P4 Native comparison tooling | Active | A separate public task and its independent scorer through the actual native boundaries, with every setup and execution outcome retained. |
| P5 Development comparison | Active | A separately frozen candidate, prospective paired Muse blocks, one unguided baseline, and independent scores that account for failures and missing attempts. |
| P6 Untouched confirmation | Pending | Frozen independent confirmation once its candidate's P3 and P5 gates are met. |
| P7 Dependency and integration work | Active | An exact platform graph and native compatibility evidence per changed dependency, with continuing true latest-compatible results. |
| P8 Scanner and history work | Held | Explicit owner scope restoration, then exact official inventories and verified remediation within the granted scope. |
| P9 Development publication | Active | Exact prepared tree, connector identity and expected-head update, plus terminal job and artifact evidence. |
| P10 Final architecture pass | Pending | Closure of the plan's prerequisites, observed consumer edges, and verified compatibility migrations. |
| P11 Release-readiness audit | Pending | Exact final evidence across requirements, native confirmation, distribution, protections, held gates, and owner decision. |

The effective ledger and the work order distinguish research, implementation, and model evaluation. Each review remains bound to its source signature. Use the executable queue when adding evidence or selecting the next reviewed package. [Skill improvement method](skill-improvement-method.md) · [Work order](../data/development_plan.json)

## Callable and documentation review

The static import inventory parsed 56,923 lines across 191 Python tool modules and found 0 eager import cycles. [Exact architecture controls](../artifacts/research/2026-12-05/catalog-validator-metadata-contracts/controls.json)

The syntax audit inspected 1,414 committed Python files on CPython 3.12 and 3.14, plus 541 YAML, TOML, shell, JavaScript, and TypeScript files, covering 550,042 input lines. Both Python vendor templates compiled after the documented substitutions. The pinned Cosmos source has a documented syntax error and a maintained helper. This is parse-only coverage, not manual review or runtime validation. [Syntax controls](../artifacts/research/2026-12-05/catalog-validator-metadata-contracts/controls.json) · [Cosmos helper](development-implementation-guide.md#cosmos-db-python-helper)

The [current review queue](improvement-plan.md#next-bounded-cpu-review-queue)
separates exact source-line coverage from inventory and syntax checks. Recompute
it after edits because even a one-line change gives the file a new digest.
[Review commands](development-implementation-guide.md#whole-repository-code-and-architecture-review) · [Documentation guide](documentation-guide.md) · [Earlier controls](development-history.md#callable-and-documentation-review)

## Installation and developer setup review

Follow the platform setup guide for a clean checkout. Export, verify and extract a maintained package through the documented commands before recording installation evidence. [Development setup](development.md#set-up-validation-from-a-fresh-clone) · [Installation](installation.md) [Earlier controls](development-history.md#installation-and-developer-setup-review)

## Reporting and command examples

Replay archived trials against their recorded inputs and compare exact report bytes. Verify Markdown example commands in the environment declared by each guide. [Trial replay](agent-trial-protocol.md#replay-the-archived-report) · [Coverage](coverage.md#run-tests-with-coverage) [Earlier controls](development-history.md#reporting-and-command-examples)

## Catalog recovery and package graphs

Review generated file changes and the declared dependency graph before publishing. Use the recovery commands after an interrupted catalog rebuild and retain its pending stage when validation fails. [Recovery guide](development.md#catalog-rebuild-requires-upstream-checkouts) · [Graph registry](../data/dependency_graphs.json) [Earlier controls](development-history.md#catalog-recovery-and-package-graphs)

## Source-lock validation

Validate committed mirror data offline. Use the strict live mode when a change depends on an exact pinned upstream checkout. Preserve the observed source revision and notice alongside the result. [Source-lock guide](development.md#catalog-rebuild-requires-upstream-checkouts) · [Build and install evidence](#locked-release-build-and-source-archive) [Earlier controls](development-history.md#source-lock-validation)

## Publisher cohort follow-through

The normal TestEval reply command retains the original JSON grade for incomplete measurements and returns exit 1. The native capture controls exercised both submission routes with new nested directories. The archived 36 public control grades replayed exactly across 12 tasks. [Collector controls](../artifacts/research/2026-12-04/testeval-collector-incomplete-results/controls.json) · [Final-message instructions](recognized-skill-benchmarks.md#grade-a-native-final-message)

The two public selection checks reproduced 36 planned attempts each. A valid 1,037,666-byte TestEval frame produced a 1,081,830-byte receipt that the revised command verified without writing. The pinned Flink replay matched all 644 reference records. Searches for each last finish timestamp fell from 875 to 644. [Selection and reconstruction controls](../artifacts/research/2026-12-04/native-task-selection-commands/controls.json)

Run the CPU-only cohort report to inspect exact task identities, original evaluator order, and scheduled conditions. The JSON can support a per-task checklist without reopening the large preflight matrix. [Cohort command](../tools/report_publisher_cohort.py) · [Recorded report](../artifacts/research/2026-12-01/publisher-cohort-status/cohort-report.json) · [Pinned source-tree inspection](../artifacts/research/2026-12-01/publisher-cohort-status/source-topology.json)

```sh
python tools/report_publisher_cohort.py
python tools/report_publisher_cohort.py --json > .venv/publisher-cohort.json
```

The cohort report verifies schema versions, publisher revision and integer
counts before rendering the frozen schedule. The text and JSON controls retain
the original evaluator order and all 36 scheduled slots.
[Input controls](../artifacts/research/2026-12-03/evidence-cli-contracts/controls.json)

### Restore the original filesystem contract

The revised verifiers reproduced 3,920 publisher CSV pairs and retained
the exact output bytes from five archived build controls, four ordered aggregate
controls, and four pytest controls. The original build verifier and its tests
retain their historical source digests.
[Verification controls](../artifacts/research/2026-12-04/exact-research-and-evaluator-receipts/verifier-controls.json)

1. Bind each admitted source snapshot to the original repository, commit, tree, paths, and mode inventory. The full pinned trees contain executables in 11 projects and symlinks in five, with zero Git submodule entries. Metabase has 17,897 tracked leaves and GitLab has 65,786. Both exceed the 16,384-file legacy ceiling. The Metabase control restored its complete source under an explicit version 2 policy. GitLab restored all 65,786 blobs using 65,787 transport parts under an explicit version 3 policy.
2. The POSIX projection binds Git executable bits and verbatim link targets to the existing v1 byte capture. Ten complete pinned trees have passed Linux handoff controls, including the [Faiss source transfer](../artifacts/research/2026-12-18/publisher-source-restoration/README.md). The five smaller recent controls used empty baselines to transfer 1,606 blobs, including 17 executables and two symlinks. Verify the topology receipt in the native controller before invoking a task. [Transfer guide](native-source-topology.md) · [Five complete handoffs](../artifacts/research/2026-12-02/pinned-cpu-source-roundtrips/roundtrips.json)
3. Use a prospectively qualified large-file projection for tasks that need it. The complete pinned TanStack tree passed a 2,351-part handoff and restored 2,349 Git blobs. Scoped tests also restored the 10,003,571-byte Prometheus fixture and the 22,288,212-byte Nx asset. The complete Prometheus and Nx trees were reconstructed and verified against their pinned Git roots. Both contain a root `AGENTS.md` prohibited by the workspace context policy. Preserve the source and record both refusals until an independent protocol qualifies the instruction boundary. [Large-file evidence](../artifacts/research/2026-12-02/native-large-files/review.json)
4. Qualify Windows capture and handoff separately. Check metadata for ordinary executables and in-tree links on both sides, verify the final tree identity, and run the task's normal invocation. Retain the exact outcome when a source requires a link topology or filesystem behavior outside the supported scope.
5. Use only the selected source scope and original dependency graph for publisher execution. Verify source path handling, runtime ownership, and original evaluator behavior. The restored pydicom source built a wheel with hash-pinned Flit Core and read back a synthetic DICOM sample. Two runs produced identical receipts, wheel hashes, and DICOM hashes. [Transfer implementation](../tools/transfer_benchmark_submission.py) · [Native trial planning](../tools/_native_trial_plan.py) · [Pinned source-build evidence](../artifacts/research/2026-12-02/pinned-cpu-source-roundtrips/review.json)

#### Repeat a pinned Linux source handoff

Fetch the exact public commit for the selected task into a scratch Git directory. Supply that Git directory and choose a new output directory. The runner compares the tree ID and every restored blob and mode, then writes `result.json`. The pydicom control also needs the [hash-pinned Flit Core installation](../artifacts/research/2026-12-02/pinned-cpu-source-roundtrips/pydicom-build-lock.txt) in its isolated Python environment.

```sh
uv pip sync --offline --require-hashes --no-index --find-links /verified/wheels \
  --python /path/to/isolated/bin/python \
  artifacts/research/2026-12-02/pinned-cpu-source-roundtrips/pydicom-build-lock.txt
/path/to/isolated/bin/python artifacts/research/2026-12-02/pinned-cpu-source-roundtrips/reproduce.py \
  --task pydicom-dicom-parsing --git-dir /path/to/pinned/pydicom.git --output /new/result-directory
```

### Complete the runtime and evaluator evidence

1. Use the exact cached publisher Python image for eligible CPU work. Check native tool and dependency identities under the original setup commands. The retained Go OCI archive has 1,734,397,952 bytes of expanded layer tar data. The current VFS engine had 487,784,448 available bytes in an isolated storage probe. Restore the archive on an isolated engine with room for its expanded layers and storage-driver copies, then verify the expected image ID and ordered layer identities before building.
2. Resolve the two publisher Node image references through an authorized source. Retain original manifest and configuration digests, dependency lock bytes, and actual native versions. The qualified modern Node replay has its own identity and evidence.
3. Qualify each ordered stage on the same restored submission tree. Retain raw build exit and timeout evidence, complete pytest console and JUnit, the original evaluator outputs, and independent replay receipts. Integrate the controller's receipt assembly and run the standalone aggregate verifier on each full two-stage task. Four native CPU controls already match the original publisher's order, pass counts, failure and timeout handling, and three-decimal rounding. [Aggregate verification](publisher-aggregate.md)
4. The pinned Bats tree restored on Linux with all 376 tracked blob identities, 32 executables, and 10 symlinks verified. Bats 1.13.0 passed a one-case smoke test through its upstream CLI. The original publisher verifier remains blocked. Its purity test rejects the required function name's substring and its dynamic test reads an array after mutating it in a subshell. Preserve the frozen task, verifier, and slots. If a publisher-corrected verifier becomes available, qualify it under a separately frozen prospective protocol. [Native source restoration](../artifacts/research/2026-12-01/publisher-aggregate/bats-source-restoration.json)
5. Keep the configured Faiss GPU build in its original scope. The development CPU host covers source and replay controls. Complete the actual GPU target, original build score, and original unit-test score under a qualified compatible profile when that hardware is available. [Publisher execution plan](benchmark-execution-plan.md) · [Build score validation](benchmark-build-results.md) · [OCI recovery evidence](../artifacts/research/2026-12-01/native-oci-archive-recovery/review.json)

### Per-task implementation priorities

| Frozen task | Ordered publisher stages | Next native work |
| --- | --- | --- |
| Clap CLI patterns | Unit test | Use the verified ripgrep source handoff. Qualify the pinned Rust image and independently replay the original verifier. |
| Prometheus configuration | Build and unit test | Finish the original Go build and test graph and bind both stage receipts to the same restored tree. |
| Vector index tuning | Build and unit test | Complete the original Faiss GPU-enabled build and scorer under a compatible GPU profile. |
| Clojure write | Unit test | Retain the static baseline receipt. Qualify the full publisher runtime and dependency graph for common admission. |
| pydicom DICOM parsing | Unit test | Use the verified source handoff and wheel control. The v5 scripted diagnostic uses the original 300-second timeout. Retain the original environment and independent execution evidence for admission. |
| Nx workspace patterns | Build and unit test | Use the declared publisher Python base. Qualify the Node and pnpm 10.28.2 dependency setup and both evaluator stages on the complete workspace. |
| Go monads | Unit test | Restore the exact publisher Go archive, run the original locked setup, and verify its native package graph and score. |
| Bats shell testing | Unit test | Carry the qualified Linux source snapshot through the native handoff. Qualify any future corrected publisher protocol separately. |
| TanStack Query patterns | Unit test | Resolve the exact Node image, preserve links and workspace identity, and qualify the full original test graph. |
| GraphQL schema design | Unit test | Use the verified Apollo source handoff. Reconcile the original publisher runtime with the retained dependency and compile controls, then replay the original score. |
| GitLab CI patterns | Unit test | The pinned source and 720 gems are available. The derived image verifies 80 Ubuntu packages and three Rust graphs resolve offline. Bind the verified bundle and original grader to the declared comparison runner. |
| Mypy type checking | Unit test | Reuse the verified interpreter and Pytest controls. Freeze the selected Mypy graph and complete execution admission before counted attempts. |

The source mode inventory describes the files at each pinned project tree. A mode count is an input to native qualification. Required execution semantics depend on the task's actual commands. [Mode inventory](../artifacts/research/2026-12-01/publisher-cohort-status/source-topology.json) · [Recorded cohort](../artifacts/research/2026-11-13/cohort-execution-preflight/matrix.json)

## Other implementation work in order

### P1, P4, P5, and P6

1. Verify the shared Muse runtime under the private on-demand guide. Keep each request independent. Keep personal files, credentials, and development history outside that profile. Retain isolated cleanup and teardown evidence. [Benchmark subject policy](benchmark-subject-policy.md)
2. Finish one representative native calibration from setup through independent scoring. Retain original command outcomes even when the subject fails or a dependency blocks execution. [Native benchmark controller](native-benchmark-controller.md)
3. Select an independent public development task that exercises the general skill behavior. Qualify its original task and scorer, then freeze matched comparison conditions and exposure rules prospectively. Run the conditions serially and retain the complete planned table. [Benchmark execution plan](benchmark-execution-plan.md)
4. Once the candidate passes its scoped development criteria, run confirmation on untouched tasks with the same independent score rules. Recompute comparisons and retained plots from source-bound native outcomes. [Improvement plan](improvement-plan.md)

### P3 and delivery

The maintained strategic compaction entry uses 307 pinned WordPiece tokens compared with 533. Loading the entry and both optional references used 745 compared with 765. An isolated Linux replay confirmed that a timed observation leaves the same job alive, then matched its successful terminal artifact. [Compaction controls](../artifacts/research/2026-12-04/strategic-compact-handoff-and-tokens/controls.json) · [Maintained guide](../included/improved/skills/strategic-compact-resume/SKILL.md)

The maintained Loki package writes `0s` for explicit zero retention across the supported profile matrix and retains the deployment defaults for omitted values. Loki 3.7.11 accepted 15 configurations and rejected a malformed duration. Both metadata database formats keep the selected object store. The scoped entrypoint uses 532 pinned WordPiece tokens. [Loki controls](../artifacts/research/2026-12-04/loki-storage-retention-contract/controls.json)

The maintained authoring skill entrypoint dropped from 713 to 450 pinned WordPiece tokens. Reading the entrypoint and optional review instructions together dropped from 1,056 to 818 tokens. The documented commands generate the review and check both missing and current outputs. [Authoring controls](../artifacts/research/2026-12-04/authoring-skill-progressive-disclosure/controls.json)

1. Start from the bounded queue. Use the exact source signature for the next review and inspect every declared file, required resource, provider dependency, and license. Link the evidence to the current Git revision. [Review method](skill-improvement-method.md)
2. Keep provenance and notices beside each maintained change. Refresh the selected package hashes for entries in the maintained manifest. Update the package's repair record for a separately qualified repair. Use the committed inventory report when a transfer or detached client needs raw bytes and Git modes. [Overlay CLI](../tools/validate_improved_skills.py)
3. Run a real native client or CLI against the isolated package and a deliberate relocation case. Verify discovery, complete resources, and expected errors. Bind any score or comparative outcome separately through the existing evaluation protocol. [Installation](installation.md)
4. For a maintained ZIP variant, begin with one explicitly selected owned package. Bind its raw tree, recorded normalized hashes, provenance, notice, and one discovery route to the archive manifest. Exercise export, verification, extraction, and activation. Keep the baseline v1 archive reader and historical replay fixtures available. Aggregate licensing and the intended Python distribution remain explicit owner decisions. [Architecture review](repository-architecture-review.md)
5. Use the distribution inventory to resolve applicability per repository, pinned revision, skill, and nested resource. A three-skill ZIP control carried both declared source notices and the MCP Builder package-local notice through extraction. Determine which obligations apply to the wider release payload. Record how each export carries the required files and links. The current Python metadata declares empty package and module lists and has no project license fields. [Distribution inventory and ZIP control](../artifacts/research/2026-12-01/release-distribution-scope/distribution-inventory.json)

```sh
python tools/manage_improvement_ledger.py --list-open research --limit 3 --summary
python tools/validate_improved_skills.py --package-inventory anthropics-skills-skills-mcp-builder-skill-md --json
```

### Component implementation steps

Use the component guide when you need the existing commands, native control
results, or dependency decisions for a specific change.

| Work | Implementation details |
| --- | --- |
| Maintained skills and resource closure | [Skill checks](development-implementation-guide.md#maintained-skill-controls) · [Architecture and source audit](development-implementation-guide.md#whole-repository-code-and-architecture-review) |
| Tool and dependency qualification | [P7 dependency work](development-implementation-guide.md#p7-dependency-and-workflow-maintenance) · [Linux crawler](development-implementation-guide.md#linux-crawl4ai-component-qualification) · [Linux CocoIndex](development-implementation-guide.md#linux-cocoindex-setup-and-daemon-diagnostics) |
| Source and artifact transfer | [Large-source handoff](development-implementation-guide.md#complete-large-source-handoff) · [Native image and Go SDK](development-implementation-guide.md#native-image-identity-and-publisher-go-archive) |
| Native execution, verification and cleanup | [Attempt evidence](development-implementation-guide.md#native-attempt-evidence-and-cleanup) · [Run isolation and outputs](development-implementation-guide.md#native-receipts-and-isolated-output-paths) · [Trial report verification](development-implementation-guide.md#matched-trial-report-verification-and-output-preparation) |

### P7 dependency and workflow maintenance

On 28 December the [upstream advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9)
named 13.1.0 as patched. [PyPI](https://pypi.org/project/pillow/) and the
[official releases](https://github.com/python-pillow/Pillow/releases)
still offered 13.0.0 as the latest stable version. Both version-specific
endpoints returned HTTP 404 for 13.1.0. No earlier version cleared the
published affected range.

Use the [Pillow update planner](../tools/plan_pillow_update.py) in a
validation environment. Save the version-specific JSON document from
`https://pypi.org/pypi/pillow/<version>/json` outside the checkout.
Keep its original bytes. First verify the locked version with its own
document. For the candidate, download the standard CPython x64 Windows
and manylinux wheels for each [report interpreter](../.github/workflows/offline-validation.yml)
from the official PyPI release into a separate directory. Keep their
original filenames. Include each distinct manylinux build. Supply a
new patch path. Run Git in a checkout with the repository attributes
so that lock line endings survive on Windows.

```sh
python tools/plan_pillow_update.py --version "$current" --metadata "$current_json" --check --json
python tools/plan_pillow_update.py --version "$candidate" --metadata "$candidate_json" \
  --current-metadata "$current_json" --wheel-dir "$downloads" --patch "$patch" --json
git apply --check "$patch"
```

The planner reads local files. Confirm the origin of both PyPI documents.
Before writing a patch it reproduces the current records, checks the
candidate's interpreter and platform tags and hashes every target wheel
against the release document. A metadata-only check reports zero verified
wheels. Inspect the diff in isolation. It preserves the report lock's CRLF
and both tool locks' LF. The two proposed runtime digests are for comparison only. Keep the
admitted profile unchanged until the new Linux runtime passes its controls.

The declared graphs require Pillow through Matplotlib 3.11.2 for reports,
Crawl4AI 0.9.6 for browsing and python-pptx 1.0.2 for presentations.
Removing one pin would leave a transitive dependency. When a stable
corrected build is available, check the advisory and actual wheel
availability for every supported target. Regenerate all three hashed
locks and dependent admission records. Run
`python -m pytest -q tests/test_crawl4ai_source.py` before rebuilding.
The [wheel verifier](../tools/verify_crawl4ai_wheel.py) derives both
platform locks. A Pillow change affects the full Linux runtime digest
even if the crawler wheel itself stays the same. Requalify the Linux
installation before accepting that digest. Resolve the combined report,
test and coverage environments. Run a report render, an isolated
crawler capture and the native presentation controls. Repeat the
locked installations and dependency audit before accepting the change.

Use exact official artifacts and run the compatibility controls for each
affected platform before changing dependency pins. The uv 0.13.12 checkpoint passed Windows setup, both provider controls, and all five validation lanes in the retained retry. Repeat a cold crawler setup on a separate supported Linux host and capture the browser prerequisites and live result. The hosted freshness check still reports the already-qualified setup-uv v10.4.2 pin in the disabled Release workflow. Its pin-only publication was previously denied. Preserve the existing workflow without retrying the change, dispatching, or enabling it. A separate owner decision remains necessary. [Windows setup](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/47304897857) · [Coverage retry](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/47304897856/job/144975839763)
The LLVM 23.1.7 Windows AMD64 archive passed inspection on Linux. On December
26 the hosted control still pinned 23.1.6 and the latest stable release was
23.1.8. The Windows native-fuzzing qualification remains on hold.
[Dependency steps](development-implementation-guide.md#p7-dependency-and-workflow-maintenance) · [LLVM steps](development-implementation-guide.md#pending-llvm-windows-qualification)

### Locked release build and source archive

The offline release check compares committed payloads and modes, rebuilds the
wheel from the source archive, and verifies a locked installation. Apply
the replay to the exact proposed revision once its distribution contents
and license scope have been decided.
[Assembly and replay steps](development-implementation-guide.md#locked-release-build-and-source-archive)

### P8, P9, P10, and P11

1. Retain the scanner and history hold. Once the owner restores scope, capture current official inventories and reconcile the action pin misses, alert budget, and historical findings at an exact revision. Keep all pre-change and post-change evidence linked. [Held scope](improvement-plan.md#p8--held-security-and-scanner-work)
2. Check deterministic output and line endings before freezing a cohesive batch. Verify local tooling, native tests, and catalog and qualification validators. Prepare an explicit file inventory and compare Git blobs and the complete tree before updating the expected `main` head through the approved connector. Verify the published SHA and sync the local checkout. [Publication and checks](../CONTRIBUTING.md#quality-gates-must-pass-before-push)
3. Verify all triggered hosted runs for the exact push and record the attempts used. Check the five platform reports and bound coverage bundle when that matrix runs. Record held failures, retried infrastructure failures, and omitted path-filtered workflows with their actual outcomes. [Coverage evidence](coverage.md)
4. Use the architecture consumer map for the final consolidation after the required stages close. Preserve reproducible exports, schemas and unchanged output contracts. Verify actual clients and generated artifacts before migrating paths or rewriting the public instructions. [Architecture review](repository-architecture-review.md)
5. Audit R1–R12, the manual S01–S15 and AISC-01–AISC-06 dispositions, the full catalog and license scope, and current hosted and independent model evidence at the exact proposed revision. Record what remains open, and give the owner an explicit readiness finding. [Release criteria](improvement-plan.md#p11--exact-revision-readiness-evaluation-without-releasing)

## Single-worker verification commands

Use the pinned environment from the development guide. Local tests run without xdist workers. Keep complete reports and native receipts in ignored owned paths. [Development environment](development.md) · [Agent tool policy](agent-tools.md)

```sh
git fetch --no-tags origin main
git status --short --branch
git rev-parse HEAD origin/main
python -m pytest -q -n 0
python tools/validate_catalog.py
python tools/validate_source_lock.py --json
python tools/validate_native_qualification_index.py --check --json
python tools/manage_improvement_ledger.py --check --json
python tools/report_development_plan.py --task P11 --blocking --json
python tools/report_code_review_coverage.py --revision HEAD --review-gaps tools --limit 3
```

After each change, confirm the exact expected Git state, source signatures, and owned-process cleanup. Use compact search results to select the source locations, then retain the complete verified receipt. [Linux search and receipts](../toolchains/cocoindex-code/linux.md)
