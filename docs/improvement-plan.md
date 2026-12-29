# Development plan and release readiness

The collection is under development. It has not demonstrated a meaningful
advantage for [Muse with a skill over Muse without skills](muse-benchmarks.md). It is not ready for a commercial release. Do not
create a release or tag; the owner will decide publication separately.

Use this plan for dependencies and exit criteria. The
[active work order](../data/development_plan.json) tracks R1–R12 and P0–P11.
The [current handoff](development-status.md) tracks runnable work and owner
holds. [Development history](development-history.md) links exact-revision
results and the [17 November assessment](../artifacts/research/2026-11-17/repository-state/audit.json)
preserves its original findings. Development uses one worker on `main`.

## Does the collection improve Muse?

**The earlier gains did not generalize across both Python samples.**
On [24 fresh tasks](../artifacts/research/2026-12-29/screened-python-results/README.md),
the same installed text gained 4.17 points on HumanEval+ and tied on
MBPP+. One answer accounts for the gain. MBPP base-only results fell
8.33 points here and in the [previous study](muse-benchmarks.md#how-sensitive-are-the-python-gains).
Automatic search abstained on both samples. Keep automatic delivery on hold.

**Continue development.** As of 29 December 2026, no
registered confirmation results meet the [final assessment](#p6--confirm-meaningful-gains-on-untouched-material)
criteria. The minimum is 2,000 distinct tasks across at least four established
benchmarks. Check the [work order](../data/development_plan.json) for the
separate engineering gates. Closing those gates cannot establish uplift.

### Implementation sequence by expected impact

1. **Reduce regressions before expanding delivery (P1–P5).** The
   [screened repeat](../artifacts/research/2026-12-29/screened-python-results/README.md) found the same
   loss in both orders. Response format, extraction and truncation do
   not explain it. Stop tuning on these tasks. Test a general hypothesis
   on unrelated development material. Does delivering one complete
   procedure help more than supplying every section of a guide?
   - The [first matched draw](../artifacts/research/2026-12-29/procedure-qualification/README.md)
     stopped at the HumanEval/32 reference control. Retain all 48
     assignments. Use the [separate MBPP+ protocol](../benchmarks/agent-effectiveness/development/muse-python-procedure/README.md)
     to test the 24 qualified tasks with their original assignments.
     Resolve the reference failure against a reviewed publisher revision
     before using that HumanEval+ group. No replacement is permitted.
   - Define the task and available actions before selection. Require an
     explicitly authored, self-contained procedure with its prerequisites,
     limits and checks. Do not truncate arbitrary sections or drop shared
     constraints. Verify the delivered bytes in a fresh installation.
   - Before inference, freeze disjoint matched groups for whole-guide
     and focused delivery. Compare each against a fresh unassisted
     baseline on the same tasks. Include ordinary cases, underspecified
     contracts and tasks where the guide should abstain. Keep examples,
     grader inputs and solutions independent from guide design.
   - Prioritize repeatable task gains over prompt size. Report losses
     of previously passing behavior, including base-only regressions.
     Keep the prior default when results depend on one example or order.
     Compare across groups only under a prespecified randomized design.
   - [SkillsBench](https://arxiv.org/abs/2602.12670) motivates testing
     focused guidance. [Repository context research](https://arxiv.org/abs/2602.11988)
     gives a reason to check for harm. Neither study predicts a Muse score.

2. **Measure explicit delivery and discovery separately (P2–P5).**
   Use the approved shared Muse route only when its private preflight
   passes. Counterbalance order, repeat both orders on the same development
   tasks and keep each task as one observation. Give the baseline no
   catalog, wrapper, guide or previous answer. Hold messages outside the
   intervention, budgets, environment and access fixed. Compare explicit
   delivery first. Report native base and extended tests, losses, truncation,
   order changes and the effect of removing any one task. Stop expansion if
   a gain depends on one task or masks a material regression. Diagnose the
   behavior on separate examples and qualify the next version afresh.
3. **Test the installed product (P3–P5).** Before changing ranking, freeze
   independent relevance judgments for supported, ambiguous and unrelated
   requests. Check required actions with one permission removed at a time.
   Keep the same task and tool permissions when comparing automatic routing
   against no library. Log what was offered, opened, applied and graded.
   Count abstentions and wrong recommendations in the original denominator.
   If explicit delivery helps but routing fails, revise discovery and
   descriptions. If delivery itself fails, revise the procedure. Never use
   final answers to decide which skill applies.
   Use [SRA-Bench](https://arxiv.org/abs/2604.24594) to separate retrieval,
   incorporation and execution. [Its 1,140 software tasks](../artifacts/research/2026-12-29/screened-python-results/overlap.md)
   duplicate BigCodeBench under a different identifier scheme. They add
   no independent tasks or benchmark family to P6.
4. **Recover real repair performance (P1, P2, P4, P5).** In the existing
   repository repair runner, qualify identical source access, test feedback
   and edit budgets in both conditions. Prove a known fix passes and a
   regression fails the unchanged native suite. Record localization, patch
   application, resolution and preservation separately, including missing
   results. Resolve the two incomplete early lookup pairs before interpreting
   them. Use fresh repositories and issues for a transfer claim.
5. **Lock independent confirmation (P2, P6).** Advance only an unchanged
   candidate with replicated development gains and acceptable regressions.
   Freeze the target population, practical minimum gain, tolerable loss,
   power, related-task grouping and analysis per claim. Do not use unrelated
   domains to make up the sample size for one skill. Verify rights, native
   graders, control coverage, prior exposure and the published enrollment
   before collection. Reconcile all attempts, including controls, across
   batches. Report each suite separately. Unfavorable results reopen
   development on separate material.
6. **Complete the product and release checks (P3, P7–P11).** Work through
   the [category queue](#complete-category-work-queue) while model access is
   unavailable. Prioritize the nine open evaluations, honoring scope holds.
   Verify the portable archive independently of Python tooling. Exercise
   install, relocation, rollback and cleanup on clean supported hosts.
   Reconcile all workflow triggers, upstream pins, licenses, manual findings
   and held gates before the final structural pass. Repeat the exact-revision
   review after that pass. No release or tag is authorized.

The design separates [repeated trials and grader behavior](https://www.anthropic.com/research/demystifying-evals-for-ai-agents),
[discovery metadata and loaded instructions](https://agentskills.io/specification#progressive-disclosure)
and [build outputs and installed files](https://packaging.python.org/en/latest/flow/).
The advancement decisions above are project criteria for future studies.

## Next implementation decisions

1. **Validate transfer independently.** The [library study](../artifacts/research/2026-12-28/muse-library-results/README.md)
   met its development threshold. Preserve the exact installed version.
   The [order check](../artifacts/research/2026-12-28/library-order-interruption/README.md)
   stopped before grading. Preserve its records. Qualify host headroom
   before another study. Freeze the order schedule, collection blocks
   and interruption rules up front. Compare both orders on the same
   tasks and count each task once. Report order sensitivity separately
   from transfer. The [order breakdown](muse-order.md) shows why the
   current task subsets cannot estimate the effect of going first.
   The [completed Python repeat](../artifacts/research/2026-12-28/python-order-results/README.md)
   found one guided win in one order only. Retire these tasks from
   selection and tuning. Extended tests caught 16 failures that the
   base tests missed. Extraction changed no pass decisions.
   The [revised comparison](../artifacts/research/2026-12-28/revised-python-results/README.md)
   used 24 new tasks. Three guided wins held across orders, but the
   library recommended nothing. The [frozen lookup results](../artifacts/research/2026-12-28/revised-python-controller/review.json)
   show that 14 winners lacked declarations and ten needed more than
   `read-prompt`. The Python guide appeared in the unfiltered top five
   twice. Filtering first returned it on all 24 requests because it was
   the only eligible guide. Eligibility alone cannot establish relevance.
   Keep those prompts out of further selection and tuning. The [procedure review](../artifacts/research/2026-12-28/procedure-references/observations.json)
   found declarations in 15 of 130 installed guides. All 38 procedure
   IDs now appear in their instructions. The filter matched the declared
   requirements across all 512 action combinations. This checks the
   filter, not whether the required actions are sufficient in practice.
   For an explicitly chosen guide, [inspect its requirements](installation.md#choose-a-procedure-before-acting)
   with `--id ID --requirements`. Record the available actions separately
   from the guide's declared needs. Never count that inspection as a
   recommendation, delivery or successful task.
   Test each procedure with its minimum access, then remove one action
   at a time. Check what the agent actually does and where it stops.
   The [next review](../artifacts/research/2026-12-28/prompt-review/observations.json)
   added clarification and API contract comparison for text-only tasks.
   The support reply guide still requires explicit selection. After
   [separating Next.js review from execution](../artifacts/research/2026-12-29/turbopack-cache/observations.json)
   and [reviewing React refresh ownership](../artifacts/research/2026-12-29/react-refresh-ownership/review.json),
   110 of 130 installed guides still lacked declarations. The
   [backend delivery review](../included/improved/skills/backend-patterns-current/references/durable-jobs.md)
   added a fifth prompt-only option. The [Bash generator](../included/improved/skills/bash-script-generator-current/SKILL.md)
   and [shell validator](../included/improved/skills/bash-script-validator-current/SKILL.md)
   separate drafting and snippet review from code inspection, edits and
   execution. The [C++ build guide](../included/improved/skills/makefile-generator-cpp/SKILL.md)
   and [Makefile validator](../included/improved/skills/makefile-validator-current/SKILL.md)
   now distinguish a rule review from a verified rebuild. Four
   [testing guides](../artifacts/research/2026-12-29/test-evidence/README.md)
   now separate review of supplied evidence from running checks. The
   [project scope checks](../artifacts/research/2026-12-29/project-scope/README.md)
   also distinguish declarations, selection and observed results. Of 130
   installed guides, 33 declare 99 procedures. Review access requirements
   for the remaining 57 guides eligible for search suggestions and 40
   manual guides. Preserve explicit selection where required. Check
   availability separately from relevance and reported results.
   The [SkillRet overlap](../artifacts/research/2026-12-28/skillret-transfer/README.md)
   covers only five original guide texts. It supplies no direct labels
   for the three revised guides. Keep that small sample in development.
   The [request overlap check](../artifacts/research/2026-12-28/retrieval-cohorts/README.md)
   linked 38 of its 62 requests to earlier training rosters. Before the
   next retrieval comparison, exclude those families, incorporate later
   assignments and freeze the selected IDs. The [split-request study](../artifacts/research/2026-12-28/split-requests/README.md)
   used 4,096 of the 20,050 development candidates. The [field ranking
   comparison](../artifacts/research/2026-12-29/retrieval-fusion/README.md)
   used 4,096 more. Both alternatives lost labeled first results on
   both panels. Requiring agreement for a runner-up produced 52 labeled
   and 164 unjudged additional offers. Retain the current ranker and
   strict recommendations. Start future work from the 11,858 remaining
   IDs in that study's export and subtract subsequent assignments.
   Keep every training request separate from model confirmation.
   Compare top-result and permission-aware retrieval on independently labeled
   requests. Include unrelated and ambiguous requests. Report incorrect
   offers, useful offers, abstentions and unavailable actions separately.
   The [language filter replay](../artifacts/research/2026-12-29/scope-filter/README.md)
   reused earlier training panels as a diagnostic. Automatically requiring
   a language mention in guide metadata reduced top-three hits from
   1,518 to 553 among 1,645 requests. Even a fourth filtered preview
   after three ordinary ones underperformed ordinary paging. Keep scope
   filtering explicit. Do not infer mandatory terms from a request.
   Preserve the current default until the alternative demonstrates
   better relevance without relaxing action restrictions. Test explicit
   delivery on a separate population with extended and base checks.
   Before sampling, fix the eligible publisher tasks, overlap exclusions,
   minimum useful gain, sample size, uncertainty method and decision rule.
   The current filter allows at most 108 fresh tasks in equal groups.
   Check power before committing to a sample. The [larger planning
   example](../artifacts/research/2026-12-29/paired-study-size/README.md)
   shows how an observed gain can pass while the lower confidence bound
   remains inconclusive. Register other populations
   separately. Freeze requests before seeing answers. Keep every regression and
   unresolved pair. No development task can count toward confirmation.
2. **Separate missing evidence from bad reasoning.** The
   [case replay](../artifacts/research/2026-12-28/paired-python-cases/README.md)
   identified shared boundary assumptions and an unavailable import.
   On fresh development tasks, give both conditions identical access
   to the target environment. Measure whether the model checks uncertain
   calls, whether its answer improves and whether correct answers regress.
   Compare the revised guide separately. Never encode case answers in it.
3. **Test discovery separately.** The [discovery replay](../artifacts/research/2026-12-28/installed-task-batches/README.md)
   offered a guide for 4 of 80 earlier coding prompts. In 53 cases the
   top guide lacked a procedure declaration. The [limited availability study](../artifacts/research/2026-12-28/sparse-retrieval/README.md)
   found more unjudged offers than additional hits under both fallback
   rules. The split-request study increased the labeled share of
   additional offers from 20.1% to 47.1% but missed its threshold on
   both panels. Test user-specified goals against independent judgments
   before adding fallback behavior. Keep strict recommendations opt-in.
   In the [updated library](../artifacts/research/2026-12-28/sparse-retrieval/README.md#what-blocked-the-maintained-guides),
   48 of 52 undeclared winners on coding prompts were outside coding
   and testing categories. Test relevance before adding declarations.
   Use `--recommend --explain` with explicit actions to separate missing
   procedures from permission gaps. On fresh tasks, label
   relevant and unrelated guides independently, including cases where
   none should apply. Measure missed and mistaken choices before comparing
   outcomes with an unguided baseline free of catalog text.
4. **Review the remaining catalog by category.** The 29 December ledger
   covers 673 entries across 15 categories. Research is complete for 140,
   revision for 76 and evaluation for none. Start with the nine ongoing
   evaluations. The [App Configuration checks](../artifacts/research/2026-12-28/app-configuration/README.md)
   cover SDK requests only. Require an independent source, reproducible grader and
   evidence linked to the exact delivered version before closing each.
5. **Protect confirmation.** Exclude every development assignment. The
   [publisher inventory](../artifacts/research/2026-12-28/publisher-population/README.md)
   gives an upper bound. Review related tasks and licenses, qualify native
   graders with separate controls and size each comparison before sampling.
   For the six pinned sources, [replay the selection](../artifacts/research/2026-12-29/publisher-draw/README.md)
   and check all proposed task identities together before registering them.
   [Verify the request order](../artifacts/research/2026-12-29/publisher-windows/README.md)
   against the draw. Before inference, [register the verified schedule](muse-benchmarks.md#verify-the-frozen-registration)
   and check all plans from the published revision. An [offline rehearsal](../artifacts/research/2026-12-29/publisher-registration/review.json)
   verified 5,662 request bodies across five benchmarks. It registered
   no studies and measured no model outcomes. Replay the native graders
   on actual audited responses. Check [individual run and response fingerprints](muse-benchmarks.md#reading-a-mixed-benchmark-batch)
   across reviews, including readiness controls. Independently reconcile
   private timestamps and inspect cache use across collection boundaries.
   [Reasoning replay](../artifacts/research/2026-12-29/publisher-reasoning/README.md)
   covers GSM8K and three BBH groups. [Strict instruction replay](../artifacts/research/2026-12-29/publisher-ifeval/README.md)
   covers IFEval, including detector errors. [EvalPlus controls](../artifacts/research/2026-12-29/publisher-evalplus/README.md)
   cover both Python suites on two tasks. [BigCodeBench controls](../artifacts/research/2026-12-29/publisher-bigcodebench/README.md)
   exercised two tasks with 20 declared methods. The draw and enrollment
   now exclude [all eight reservations](../data/muse_publisher_reservations.json)
   by ID and prompt fingerprint. Qualify every selected reference
   and empty control. Independently validate a broader environment
   for the missing modules before changing the population. Report
   the restricted library results separately.
   Synthetic controls add no measured model results.
   Freeze a single deployment and model settings across all final plans.
   Review the [paired intervals](muse-benchmarks.md#how-reliable-is-the-difference)
   alongside the prespecified analysis of related tasks and minimum
   useful gains. Retain unfavorable plans and every incomplete attempt.
   Keep the final coverage requirement separate from pilot results, control
   counts and packaging checks. Reassess release readiness only after the
   remaining plan gates have evidence.

## Current repository overview

### Product, evidence and architecture

For current counts, run `python tools/manage_improvement_ledger.py --check --json`
and check that `errors` is empty. Each row of `phase_totals` covers the same
skills. Adding rows would count a skill more than once. Keep inapplicable
revisions separate from completed work.

The useful product is a searchable collection of task-focused skill packages,
with source provenance, explicit maintained overlays and evidence about their
supported behavior. The engineering system imports pinned public sources,
generates the catalog and entrypoints, records reviews, prepares isolated tools,
and evaluates artifacts. These functions must remain distinguishable to users.

| Area | Present state | What remains to establish |
| --- | --- | --- |
| Catalog | 673 skills, 15 categories, 30 contributing repositories, 80 selected entries | Complete source, resource, currentness and supported-scope dispositions for every entry |
| Locked sources | 31 lock records. The two affaan-m repository names resolve to GitHub repository 1136590548. | Review all upstream changes; inclusion does not certify quality or safety |
| Maintained candidates | The [manifest](../data/improved_skills_manifest.json) lists each package and its file digests | Check each package independently and measure its effect on task outcomes |
| Packaging repairs | 34 repair-manifest records plus two separate native-testing experiments | Keep packaging repair, functional correctness and model efficacy separate |
| Scenario definitions | 718 templates across 19 dataset tracks | Independent executable tasks, original evaluators and actual runs |
| Benchmark discovery | 18 registry methods at declared-source-probe stage | Qualified adapters and suite executions; historical smoke results are not suite scores |
| Model evidence | The [delivery audit](skill-effectiveness.md) found one portable guide among the 140 charted pairs. Only 24 received its text. | Distinguish automatic routing, voluntary selection and execution. Compare the delivered bytes with the installed package. |
| Repository repairs | [Carbon](muse-navigation.md) scored 1/7 versus 0/7. [PHP-CS-Fixer](muse-transfer.md) scored 1/4 versus 0/4 with a different guide. | The [installed replay](muse-installed.md) added mechanical edit feedback. Qualify ordinary test execution for both conditions before trying fresh issues. |
| Setup and ownership | Isolated managed environments, native process ownership and component controls | Complete supported fresh-host, relocation, recovery and dependency-graph qualification |
| Quality | Extensive tests, typing, deterministic validators and hosted controls | All applicable workflows accepted on the published revision, unresolved integration failures and held findings closed |
| Release | Explicit hold; no release authorized | All readiness gates, then an owner decision |

The [improvement ledger](../data/improvement_ledger.json) tracks the active
source revision of every skill. `python tools/manage_improvement_ledger.py --check --json`
also breaks down each stage by category. A source refresh can reopen a review
while preserving its earlier evidence. Completed research requires an inventory
and a scoped review for every package resource.

At [the 29 December snapshot](https://github.com/strmt7/ai_skills_collection_benchmarked/tree/e7612c907df90d162468bdb1b3bd6b1e909afbb7),
25,906 tracked paths referenced 24,569 distinct Git blobs. The inventory
verified each blob identity and all 388 work-order evidence references.
Of those paths, 17,675 were in the immutable skill tree and 4,392 held
artifacts. Python under `tools/` and `tests/` parsed successfully across
87,849 and 83,059 lines respectively. These checks cover file identity
and syntax. Behavioral review and publisher qualification remain separate.
The [17 November inventory](../artifacts/research/2026-11-17/repository-state/audit.json)
uses a different module scope.

| Boundary | Responsibilities and invariants |
| --- | --- |
| data/source_lock.json → catalog generator | Select pinned public inputs and deterministic allowed transformations; never tune mirrored instructions for benchmarks |
| included/skills/ | Immutable upstream baseline, including documented deficiencies |
| included/agent-ready/ and generated catalog pages | Portable routing and source metadata; generated outputs must remain synchronized |
| included/repaired/ | Explicit packaging/runtime repairs with original provenance; retain the original mirror |
| included/improved/ | Maintained candidates, research rationale, supporting resources and declared limits |
| data/improvement_ledger.json | Exact per-skill source signatures, research/revision/evaluation state and evidence |
| benchmarks/, evaluators/ and tools/ | Task selection, execution, native scoring and result validation; keep oracles outside subject access |
| toolchains/ and dev.ps1 | Verified isolated setup, bounded process ownership and actual public command contracts |
| artifacts/ and the [qualification index](../data/native_qualification_index.json) | Dated observations and exact current source qualification. The index binds [historical reviews](../data/native_qualification_history.json) by SHA-256. Review model outcomes through their benchmark records. |
| docs/installation.md and README | End-user discovery, requirements, setup and honest evidence; developer operations remain linked separately |

The package metadata currently declares version 0.2.0 with empty setuptools
package and module lists. This is not evidence of a published release or a wheel
containing an installed application. Define the intended source-clone, package
and optional-distribution contracts before commercial claims. No root LICENSE
file was found in the tracked inventory. Preserve upstream licenses and notices;
resolve licensing of maintained code and aggregate distribution explicitly.
Do not infer permission to relicense upstream material.

### Exact-revision quality observations

See the [current handoff](development-status.md#current-position),
[checkpoint table](development-history.md#published-development-checkpoints)
and [earlier qualifications](development-history.md#earlier-qualification-evidence).
Compare jobs by commit and trigger. A skipped job supplies no execution
evidence.

On 29 December 2026, the community baseline's main branch still matched
2c606141936f1eeef17fa3043a72095b4765b9c2 in
[multica-ai/andrej-karpathy-skills](https://github.com/multica-ai/andrej-karpathy-skills),
formerly forrestchang/andrej-karpathy-skills. This is a community Karpathy-inspired
repository, not a repository owned by Karpathy. That observation does not verify
all 30 contributing upstreams or prove baseline quality.

### Source review order

The [20 December inventory](../artifacts/research/2026-12-20/upstream-inventory/review.json)
compares the recorded branches and tags with upstream Git objects. Of 673
catalog entries, 70 had matching revision pins and 4 retained the verified
historical tag. Two EvoLinkAI repositories returned public HTTP 404 responses.
Keep those entries unresolved. The 73 entries under the security hold were
outside this comparison.

The [21 December follow-up](../artifacts/research/2026-12-21/upstream-releases/review.json)
checked all 11 remaining single-entry release endpoints. Eight repositories
were accessible without a latest release. Two repository lookups also returned
404, leaving their status unresolved. GitHub redirected two repository names.
Both destinations still resolved their locked commits. Review the renamed
infographic package before updating its lock. Its published release and branch
head matched each other, with 164 changed paths relative to the pin.

New inventory captures resolve branches and tags separately, even when they
share a name. Version 1 replays retain short names. Check `qualified_refs` in
the verification result before relying on a capture for release selection.

Prioritize the 524 entries on different revisions as follows.

1. **Check maintained dependencies first.** Microsoft accounts for 140 of
   the 198 entrypoints changed at their recorded paths. Start with packages
   used by the pilot. Review changed resources and licenses before importing
   instructions. Another 30 entries kept the same text but changed elsewhere
   in the package directory.
2. **Resolve paths before comparing revisions.** Of 214 missing paths, 43
   had a unique identical entrypoint elsewhere. Of those, 42 also matched
   the entire directory. Verify identity before adopting a move. For the
   remaining 171, start with the
   [scientific package comparison](../artifacts/research/2026-10-28/scientific-upstream-relocation-delta.json).
   It covers 134 original paths, including five missing after prefix relocation.
3. **Check shared dependencies before reusing evidence.** The other 82
   directories matched at the same path. A directory match does not establish
   that repository-level tools or external services still behave identically.
   Keep the mirror and source lock unchanged until review and regeneration.

### Principal problems and avoidable costs

1. **No demonstrated capability advantage.** Infrastructure, static counters,
   source proofs and coverage cannot answer the product's central question.
   Prioritize a qualified discriminating external comparison over optional runner
   features, decorative graphs or broader registries without executions.
2. **Incomplete per-skill and resource work.** Many reviews are partial; supporting
   programs, dependencies, examples, licenses and failure behavior need their own
   dispositions. An inventory is not a review, and a passing example is not a
   complete skill evaluation.
3. **No confirmed effect on new tasks.** The Muse controller can reconstruct
   requests and replay real publisher verdicts. The [installed study](muse-installed.md)
   offered guides after navigation, when source search was over and tests
   were unavailable. Separate three questions. Can the agent use the
   procedure now? Does the procedure change an observable action? Does
   that change improve the independent outcome? The [lookup comparison](muse-lookup.md)
   isolates the search step on exposed tasks. Reserve new material for
   transfer and confirmation under separately frozen conditions.
4. **Original task graphs are incomplete.** Node file-loader metadata access,
   Go, Faiss/CUDA, Nx/pnpm and complete original build/test/collection stages need
   qualification. An AMD GPU does not establish CUDA compatibility. Preserve the
   frozen frame rather than drop inconvenient tasks or alter their scoring.
5. **Qualification has missed real callers.** A successful native capture did not
   prove PowerShell pipeline behavior. Test the actual public consumer contract,
   including interruption, before broad suites and publication. Preserve both
   failing and passing source identities.
6. **Excess repeated I/O and private orchestration.** Earlier inventory and
   publication helpers scanned too widely. Keep ignored research out of navigation,
   use explicit tracked paths, reuse admitted caches and stage only reviewed files.
   Consolidate recurring qualified methods; retain failures and frozen inputs.
   A long check needs a durable start identity and terminal result, not an ambiguous
   progress file. This is targeted reliability work, not a new general framework.
7. **Documentation and workflow sprawl.** Map consumers, triggers, required checks,
   generators, public entrypoints and report precedence before removing or merging.
   Chronological status appendices have allowed old counts and pins to look current.
   The final refactor must establish one current plan and an indexed evidence archive.
8. **Distribution and licensing are unresolved.** Source-clone behavior, installed
   payload, platform promises, provider licenses and root-project terms need explicit
   acceptance. Do not label metadata installation as application installation.
9. **The supplied manual is not verified.** Its original 8,182,434-byte PDF hash
   was rechecked: e47cd7084b51ba5b8d8ef0f6b1cb9cb0812d90b46af328caec55705ed1b2304e.
   All 154 extracted pages remain inspected_claims_unverified; seven attachments
   are inventory-only or partial. Of 15 shared requirements, 11 are pending and
   four partial; six AISC actions include a held security item and an open efficacy
   item. Inspect relevant visuals and embedded claims; never adopt recommendations
   merely because they appear in the document.
10. **Commercial acceptance is blocked.** Per-skill closure, independent gains,
    complete portability/dependency graphs, hosted acceptance, coverage reconciliation,
    distribution terms and held security work remain. No credible completion
    percentage or release date follows from present counts.

## Execution order and state transitions

### First end-to-end decision

Run `python tools/report_development_plan.py --task P11 --blocking --json`
to inspect open dependencies. An active task can still have blocked steps.
Use these boundaries to decide which work to run next.

| Boundary | Demonstrate before advancing | Failure action |
| --- | --- | --- |
| Host to runner (P1) | On a clean worker record the effective instructions and skill inventory for each condition. Only the assigned intervention may differ. | If host skills appear, discard the preflight and correct worker isolation before invoking a model. |
| Task to grader (P2) | Replay the frozen publisher build and tests on original and reference states. Record the expected difference and identical resource limits for all arms. | Keep failed setup distinct from solution failure. Retain the selected task and reason in the admission report. |
| Runner to analysis (P4) | Complete one matched Muse development pair with publisher grades, task and environment digests, elapsed time and token usage. | Investigate missing evidence before scaling. Keep pilot outcomes out of confirmation. |
| Analysis to package (P5–P6) | Reproduce an observed failure on an independent development example. Change the maintained layer, rerun controls and freeze the candidate before confirmation. | Withhold an improvement claim if the held-out quality gain misses the prespecified criteria. |

The pilot proves that the measurement path works. A release recommendation
also requires the full P11 review on the same candidate.

### Dependency order

One development controller runs dependency-ready work. Benchmark subjects are
serial isolated test conditions under the approved exception, never delegated
developers or reviewers. Development tools are optional. Use only the shared
Muse profile for experiments. Keep model access details private.

The critical path for each benchmark study is its P1 execution route and P2
task qualification, followed by P4 development runs, P5 iteration and P6
confirmation. A study can proceed when its own dependencies pass. An unresolved
Faiss, Go or Node environment in the fixed SWE-Skills-Bench pilot does not hold
up another independently selected study. P6 requires P3 acceptance for the
candidate and resources it evaluates. P11 still requires the full catalog
disposition, final refactor, delivery checks and closure of held work. P9 repeats
for cohesive qualified batches.

| Package | Current state | Dependencies | Exit condition |
| --- | --- | --- | --- |
| P0: state and plan | Complete for the assessment | None | Source-bound overview and synchronized active work order |
| P1: model execution | Active | P0 | Qualified real model-to-tool-to-artifact route, isolation, cleanup and admission |
| P2: development protocol | Active | P0 | Each study's native task graphs and frozen comparison and analysis contract. The original pilot retains all 12 graphs. |
| P3: every-skill redesign | Active | P0 | Complete accounted-for research/resource/revision dispositions; evaluation still needs its gates |
| P4: development comparisons | Active | P1 and P2 for each study | Complete matched attempts and native scoring for the declared population |
| P5: iterative improvement | Active | P4 | Transferable revisions, controlled ablations and independent development transfer |
| P6: confirmation | Pending | P3 for the candidate and P5 for the study | Untouched, frozen, adequately powered confirmation against unguided Muse |
| P7: delivery engineering | Active | P0 | Current compatible graphs, supported installation/recovery, coverage and hosted quality |
| P8: security/scanners | Held | P0 plus restored owner scope | Reconciled inventories and verified authorized remediation; no suppression |
| P9: publication checkpoint | Active, repeatable | P0 and applicable batch gates | Verified connector publication and every triggered hosted result retained |
| P10: final refactor | Pending | P3, P5, P6, P7, P8 | Coherent final structure, migrations, archived evidence and short end-user README |
| P11: readiness audit | Pending | P3, P6, P7, P8, P9, P10 | Exact-revision requirement audit and candid readiness report; no release |

Print the current prerequisites for the release-readiness audit. The report
validates the work order and shows the release hold and next action. When using
`--plan` to read another work order, use unique JSON field names. The report
rejects duplicate fields before resolving prerequisite state.

```bash
python tools/report_development_plan.py --task P11
```

Add `--blocking` to show one shortest path from the selected task to each
incomplete prerequisite. Start with the prerequisite at the end of a path.
Packages marked `held` still require an owner decision.

A task changes state only when its acceptance evidence exists and is inspected.
A partial success advances the recorded substep, not the whole package. Missing
access, incompatible environments and interrupted commands remain explicit;
never substitute assumptions, a passing rerun or a reduced denominator. Work on
an independent ready package while a genuine external capability is unavailable.
Do not wait on a supposed publisher job without an actual job identity.

### Immediate work sequence

Follow the [implementation sequence](#implementation-sequence-by-expected-impact)
and preserve historical schedules. For each P9 checkpoint verify the
candidate tree with its Git modes, run the affected controls, use an
expected-head update and match terminal hosted results to the published
revision. Keep the hidden grader outside subject access. Consult the
[execution handoff](development-status.md) for missing capabilities.

## P1 — qualify one complete model-execution route

First qualify a single transparent request and offline score. Require
additional controls for each new capability, especially execution and editing.

1. Verify the approved shared profile, resolved deployment and listener under
   the private operating guide and [recovery rules](benchmark-subject-policy.md#shared-runtime-decisions).
   Use the same configuration for both conditions. Respect the shared
   admission queue and other projects. Isolate attempts from previous
   answers and host skills.
2. Freeze task inventory, budgets, candidate, scorer and order. Independently
   check useful and failing controls. Validate malformed, truncated and missing
   output handling before interpreting any rate.
3. For agent studies, freeze the public tools, exercise an actual command and
   capture its effects. Prove isolation, cancellation, bounded output,
   collection and cleanup using independently specified controls. An echoed
   command cannot demonstrate execution.
4. Save digests and private native observations. Recompute the public summary
   and report disagreements. A single completion cannot qualify a tool-using
   agent. The controller owns its temporary resources only.

## P2 — qualify each study and freeze its experiment

1. **P2.1: preserve the frame.** Retain the original 12 task identities, selection
   receipt, source commits and 36 historical assignments. Preserve earlier
   declarations and failed preflights. Mark the current frame development-only;
   it is not untouched confirmation or a completed preregistration. Never backdate
   registration, substitute easier tasks or drop unsupported members.
2. **P2.2: complete every runtime graph.** Inventory the declared runtime,
   interpreter/compiler, package manager, registry/archive inputs, lockfiles,
   build/test commands, licenses, hardware, network and resource requirements for
   each selected task. Qualify Windows paths and actual native command resolution.
   Finish Node file-module loading, Go, Faiss/CUDA and Nx/pnpm specifically;
   distinguish supported external grading environments from changes to the host OS.
3. **P2.3: preserve original scoring.** Integrate every original build/test stage,
   public scoring formula and aggregation rule. Verify individual pytest cases,
   grouped CTRF outcomes and suite denominators independently; case counts are not
   interchangeable with grouped scores. Keep original time budgets and longer
   project quotas. Do not replace a native evaluator with a convenient local proxy.
4. **P2.4: qualify scorer/collector controls.** Run independently authored known
   success, known task failure, partial result, malformed/missing report,
   contradictory evidence, import failure and interruption controls. Prove the
   expected trigger and stage. Infrastructure failures remain unscored; native
   task failures remain task failures. Keep subject changes away from verifiers.
5. **P2.5: freeze conditions and activation.** B0 is the same agent without
   collection instructions. BC adds the declared candidate package and
   routing. Keep ordinary capabilities,
   environments and budgets equal. Declare trigger selection, manual versus
   automatic activation, installed-tool policy, interventions and order allocation.
   Measure a tool bundle in a separate ablation, not as unexplained instruction gain.
6. **P2.6: register analysis before outcomes.** Specify estimand, native primary
   metrics, task population, pairing/randomized serial order, repetitions,
   feasibility criteria, exclusions, missingness policy, multiplicity, practical
   effect criteria and stopping rules. For the pilot, emphasize feasibility and
   effect uncertainty; twelve tasks do not automatically provide adequate power.
   Timestamp and hash the exact protocol and candidate versions.
7. **P2.7: admit the declared study.** Validate its included task/runtime/scorer
   graphs, isolation, resource limits, cleanup and budget feasibility together.
   Use the same frozen evidence boundaries for each external method. Qualify a
   newly selected independent study in its own versioned declaration. Its
   selection policy must be fixed before candidate outcomes and retain projected
   coverage and excluded capabilities. Report it with that study's denominator.
   The original 12-task pilot's admission and results remain separate.

**Exit evidence:** a frozen population, task/runtime manifests, native positive
and negative scorer results, original aggregation proof, frozen conditions,
prospective analysis and complete admission for that study. The original pilot
requires all twelve task/runtime manifests. A different study's result cannot
close that requirement.

## P3 — research and redesign every skill and maintained tool

### Common per-skill contract

Process bounded batches, normally five to eight entries and fewer for large
resource packages. Batch boundaries control context, never coverage. Keep all
673 IDs and their source signatures in the ledger; retain the held security
population. A changed source invalidates affected conclusions, not unrelated
completed work.

1. **P3.1: inventory the entire package.** Enumerate instructions, scripts,
   references, assets, examples, nested skill boundaries, dependencies, licenses,
   external services and generated files. Record shared physical resources without
   counting them as independent evidence. For apparent zero-resource packages,
   retain an actual source-tree inventory proving that scoped observation.
2. **P3.2: verify upstream and current sources.** Resolve each contributing
   repository's actual current head and stable release policy, compare changed
   files with the lock, inspect primary documentation and qualify compatibility.
   Distinguish Karpathy's statements, community interpretation and this repository's
   adaptation. Record URLs, versions, dates, digests, failures and scope. Do not
   import every latest commit without review or treat search snippets as research.
3. **P3.3: define a general behavior contract first.** Record intended users,
   activation/non-activation cases, inputs, outputs, prerequisites, boundaries,
   failure modes and independent functional checks before designing a candidate.
   Evaluators and expected answers must not derive from the exact skill text.
   Generic software specifications and independent task requirements are inputs;
   benchmark solutions and verifier details are not candidate design material.
4. **P3.4: review every resource.** Check runnable examples, real exit status,
   failure propagation, dependency APIs, data formats, state changes, portability,
   disposal and license attribution. Preserve scoped findings. A prose review
   cannot close an unexecuted program, and one working example cannot close all
   language/platform variants. Keep unsupported or externally unavailable cases
   explicit instead of inventing a pass.
5. **P3.5: write the smallest transferable candidate.** Preserve included/skills/.
   Use maintained or repaired overlays with exact original provenance. Give clear
   triggers, a compact decision procedure, stopping/verification rules, practical
   examples and limitations. Put detailed references and resources behind explicit
   links; avoid blanket verbosity, repository-owner paths and benchmark-ID logic.
6. **P3.6: qualify the real user path.** Test meaningful successes and failures
   through documented entrypoints, including consumer pipelines where applicable.
   Exercise actual installed contents, dependencies and representative inputs.
   Prove declared OS/architecture support and safe missing-dependency setup for
   the operation. Preserve resource/lifecycle observations and negative controls.
7. **P3.7: record a justified disposition.** Accept unchanged source when evidence
   supports it; otherwise retain a maintained candidate, an explicit limitation,
   a failed check or a scope hold. Do not rewrite every skill mechanically.
   Research and functional readiness remain separate from model efficacy.
8. **P3.8: evaluate and revisit.** Freeze candidates before their declared model
   comparison. Use P4/P5 development evidence for general failure mechanisms,
   not answers. Changed candidates receive new identities; invalidate only affected
   claims. Close evaluation only for the tested task/model/agent scope.

### Complete category work queue

At [the measured revision](https://github.com/strmt7/ai_skills_collection_benchmarked/tree/e7612c907df90d162468bdb1b3bd6b1e909afbb7),
the ledger check applied 174 individual review records over the base
ledger. This table joins the effective ledger to the maintained
manifest by catalog ID. Portable counts exclude checkout-only repairs.
The actions column counts portable packages with a verified procedure
declaration. Research and revision count completed work. Evaluation
counts work **in progress**. None was complete. A maintained candidate
can exist before a review closes. Columns overlap.

| Category | Skills | Research | Revision | Maintained | Portable | Actions declared | Evaluation started |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Agent infrastructure & skill creation | 8 | 6 | 1 | 5 | 5 | 0 | 1 |
| Cloud, Azure & Microsoft SDKs | 178 | 18 | 11 | 19 | 19 | 4 | 0 |
| Coding, refactoring & repository automation | 30 | 11 | 8 | 14 | 12 | 5 | 3 |
| Communication, productivity & support | 59 | 40 | 36 | 40 | 40 | 0 | 0 |
| Creative, media & design | 30 | 4 | 0 | 4 | 4 | 0 | 0 |
| DevOps, cloud & operations | 40 | 9 | 1 | 10 | 10 | 1 | 1 |
| Documents, spreadsheets & presentations | 12 | 2 | 0 | 1 | 1 | 0 | 0 |
| Finance, commerce & forecasting | 2 | 1 | 0 | 1 | 1 | 0 | 0 |
| Frontend, UI & browser automation | 3 | 2 | 0 | 2 | 2 | 2 | 0 |
| Game, mobile & visual QA | 25 | 0 | 0 | 1 | 1 | 0 | 0 |
| OMERO, Django, Docker & lab infrastructure | 46 | 16 | 7 | 7 | 7 | 6 | 1 |
| Science, research & data analysis | 148 | 9 | 0 | 0 | 0 | 0 | 0 |
| Search, retrieval & web automation | 16 | 3 | 0 | 3 | 3 | 1 | 0 |
| Security, compliance & risk | 57 | 9 | 2 | 9 | 9 | 2 | 0 |
| Testing, QA & benchmarking | 19 | 10 | 8 | 16 | 16 | 4 | 3 |
| **Total** | 673 | 140 | 74 | 132 | 130 | 25 | 9 |

There are 664 pending evaluations, 507 pending revisions and nine
revisions marked inapplicable. All 132 maintained candidates still
carry the unbenchmarked label. Preserve those distinctions when
planning work. Category labels follow the catalog. For example, a
reusable source search procedure can reside in a project-specific
category. Route by the task and supported actions.

The current category counts are workload denominators, not effectiveness claims.
Security-affecting work in the 57-entry security category remains held; other
held material encountered in mixed packages also receives an explicit deferral.
Never omit held entries to make overall progress look complete.

### Category-specific research and independent checks

| Category family | Research and redesign focus | Independent functional evidence before model claims |
| --- | --- | --- |
| Agent infrastructure and skill creation | Activation precision, progressive disclosure, capability requirements, context budgets and artifact contracts | Relevant/irrelevant activation controls; actual generated package loads; tool and file outcomes rather than self-reported compliance |
| Coding, refactoring and repository automation | Preserve program semantics, build rules, error propagation, dependency APIs and maintainable changes | Real compiler/test failures propagate; unchanged behavior and public interfaces survive; representative supported language cases execute |
| Testing, QA and benchmarking | Test oracle independence, discriminating assertions, subprocess status and metric semantics | Seeded defects fail at the intended assertion; clean controls pass; missing reports, empty suites and contradictory results cannot pass |
| Retrieval and web automation | Current-root indexing, source freshness, relevant retrieval, actual page scope and explicit external failures | Stale/wrong-root inputs reject; returned spans match live source; native crawls retain substantive content and honest failures |
| Frontend and browser automation | Readiness, race conditions, accessibility, browser lifecycle and user-visible outcomes | Real browser positive/negative readiness cases, trace/screenshot validity, console checks and cleanup; no sleep-only success criteria |
| Cloud, Azure and Microsoft SDKs | Stable API contracts, pagination, cancellation, required configuration and credential-free qualification | SDK compilation/type checking plus owned local protocol/service controls; qualify live-service behavior only when actually exercised |
| DevOps, cloud and operations | Declarative config, idempotence, failure handling, recovery and bounded side effects | Disposable environment apply/reapply/recovery controls; validate workflow caller inputs and real failure exits |
| OMERO, Django, Docker and laboratory infrastructure | Supported runtime/API contracts, application lifecycle, data integrity and service dependencies | Owned disposable service/data fixtures, migration/restart/readback tests and actual supported environment receipts |
| Science, research and data analysis | Numerical assumptions, units, input schema, missingness, data provenance and method validity | Independent mathematical/reference controls, boundary datasets, exact output checks or justified tolerances; distinguish API readiness from scientific validity |
| Documents, spreadsheets and presentations | File validity, formulas/layout, interoperability and usable output | Open/render/round-trip representative artifacts; verify values and visual requirements independently; never use file existence alone |
| Creative, media and design | Intent preservation, asset rights, deterministic transformations where applicable and reviewable output | Format/decoding controls, before/after checks and independent visual or human rubric where an objective oracle is unavailable |
| Game, mobile and visual QA | State progression, input/layout behavior, platform compatibility and measured resource use | Real supported runtime/device controls, failure reproduction, frame/input checks and justified performance measurements |
| Communication, productivity and support | Correct context, audience, verifiable facts, action boundaries and concise usable output | Independent task rubrics, wrong-context/irrelevant-trigger controls and factual/action verification; do not substitute length for quality |
| Finance, commerce and forecasting | Data/time provenance, units, costs, leakage and uncertainty | Independent calculations and temporal validation; no profitability or decision-quality claim from a functional example |
| Security, compliance and risk | Preserve accounting and existing findings while scope is held | No redesign/scanner remediation under the hold; define authorized verification only after scope restoration |

### Interoperability and tool redesign

Apply the [Agent Skills specification](https://agentskills.io/specification)
against each maintained package's intended interface. Its metadata and
progressive-disclosure conventions are useful interoperability requirements;
conformance does not demonstrate effectiveness. Keep descriptions specific and
resources optional until needed. Do not inject this repository's development
holds or publication rules into unrelated downstream projects.

Inventory every maintained tool by public entrypoint, consumer, dependency graph,
state/resources and required evidence. Repair concrete failures before broad
refactoring. Test actual shell/object-stream consumers, not only visible output;
exercise native wire consumers rather than relying on generated type schemas.
Apply the same general-purpose and independence rules to tools and instructions.
No candidate may contain a benchmark answer, reference patch, benchmark-ID branch
or verifier-specific exception.

**Exit evidence:** every catalog/resource disposition is accounted for, all
adopted changes have provenance and appropriate functional checks, upstream and
manual claims are resolved or explicitly held, and efficacy states remain tied
to actual admitted model evidence. A valid unchanged disposition is allowed;
an unexplained pending entry is not release-ready.

## P4 — execute a discriminating development pilot

The [November 17 packaging comparison](../artifacts/research/2026-11-17/packaging-development/observations.json)
completed three preregistered Codex CLI attempts with Qwen3 8B at high effort
against one public SWE-Skills-Bench task. The original grader awarded 0/11 in
each arm. The collection arm completed 11 commands with exit code zero and
added a virtual environment. The Karpathy and default arms completed four and
one such commands, respectively. All arms left the original task files
unchanged. The comparison establishes a functioning matched execution and
scoring route for this model and task. Quality improvement remains unproven.
The [November 24 replication](../artifacts/research/2026-11-24/packaging-development-replication/observations.json)
reversed the condition order and used the newly qualified Ollama 0.40.18
runtime. The default and collection conditions each scored 0/11. The
Karpathy condition reached its 600-second limit before grading, so its score
is unavailable. Both runs exercise the same single independent task.

Preserve both floor observations and qualify a different, prospectively chosen
development task before estimating transfer. Historical runs are closed to new attempts.

1. Freeze the admitted P1/P2 implementation, candidate artifacts and native
   scorer identities. Verify actual source bytes immediately before each attempt.
2. Execute the declared serial order in fresh isolated contexts. Do not share
   previous attempts, developer memory, tool traces or private grader material.
   Keep ordinary agent tools and budgets matched across B0 and BC.
3. Retain every planned attempt's event stream, usage, submission, environment,
   elapsed time, resource observations, exit/cancellation and collection result.
   Grade through the original independent scorer. Do not convert harness errors
   into model failures or silent exclusions; report both native-score and
   experiment-completion denominators.
4. Validate artifact integrity, actual condition activation and grouped scoring
   independently. Check missing outcomes, contamination and protocol deviations
   before estimating an effect. Preserve failed pairs and replacement rules.
5. Report the paired quality difference against B0, task-level
   uncertainty, cost/latency observations, regressions and task heterogeneity.
   Repetitions on the same task are not new independent tasks. Missing provider
   usage is unknown, not zero tokens or zero cost.
6. Diagnose ceiling, floor, low power or transport failure honestly. Keep the
   original frame intact and its result visible. A new development frame may be
   declared prospectively for a justified general coverage gap; it must not
   erase unfavorable outcomes or masquerade as untouched confirmation.

**Exit evidence:** complete attempt accounting and validated original scores,
scientific feasibility/effect report and documented general failure mechanisms.
A null or ceiling result can complete the pilot; it cannot establish superiority.

## P5 — iterate from general failures and test transfer

The [intact-file follow-up](testgeneval.md) ran all 32 submissions from both TestGenEval comparisons. Ten failed during collection and 22 had failing test calls. The 30 passing rebuilt suites contained selected fragments. Verify the separate whole-file results with `python tools/validate_intact_test_runs.py --check`.

A [matched revision study](../artifacts/research/2026-12-15/testgeneval-revision-feedback/REPRODUCE.md)
found no complete passes across 20 revisions. With identical diagnostics,
the repair prompt and ordinary prompt produced byte-identical files on
all four tasks. Keep the revision experimental.

The [focused repair comparison](../artifacts/research/2026-12-15/testgeneval-focused-repair/REPRODUCE.md)
crossed single replacements and whole files with three instruction sets.
None of 24 attempts recovered the target. Eleven failed the format contract.
Four lost a previous pass. All four fault witnesses worked, and only the
pvlib submissions demonstrated sensitivity to their injected fault.

In a post-run review, none of ten applicable revisions to runnable files
edited the function containing the first reported failure. This does not
identify a cause. The [focused diagnostic command](testgeneval.md#verify-the-evidence)
now extracts a bounded excerpt from a verified submission.

The [diagnostic comparison](../artifacts/research/2026-12-15/testgeneval-diagnostic-comparison/REPRODUCE.md)
held the edit format fixed. Adding an excerpt produced nine applicable
edits versus seven with line numbers alone. Both conditions had zero
recoveries in twelve attempts. Stop iterating on this four-project sample.
Use the [offline replay](../artifacts/research/2026-12-15/testgeneval-diagnostic-comparison/REPRODUCE.md#verify-the-evidence)
for this study and `python tools/validate_testgeneval_guidance.py --check --json`
for the two earlier generation studies.

### Next test of the revised property-testing skill

1. Select a different public development family with executable reference
   behavior. Separate mistaken test expectations from genuine implementation
   errors. Include valid tests that should stay unchanged. Document exposure
   and freeze task identities before evaluating the instructions.
2. Qualify collection, isolation and per-test observations. Require known
   good and bad controls, including a passing edit that weakens an assertion.
   Check the [fault comparison](testgeneval.md#did-the-revision-preserve-defect-detection)
   separately. Reject a measurement if the controls cannot distinguish them.
3. Freeze the delivered skill package, model, tools, budget and paired
   assignment. Compare against unguided Muse.
   Keep the examples, grading code and expected changes out of the prompts.
4. Report complete repairs, harmful changes to correct tests, lost detections,
   exclusions, missing runs and cost. If the references are all at the floor
   or ceiling, revisit task selection before drawing conclusions. Require
   independent confirmation on reserved tasks before recommending adoption.

### External transfer candidates

The [PBT-Bench analyzer](pbtbench.md) verifies the canonical metadata for
100 problems, 40 libraries and 365 numbered fault patches. The separate
96-problem sensitivity analysis excludes Marshmallow due to earlier use.
There are no measured agent runs in this comparison. The upstream Codex
launcher uses OpenRouter. Only a separately qualified Muse route is in scope. The
[publisher protocol](https://github.com/ElliotXinqiWang/PBTbench/blob/30f586d991d87421ea761b04debb2d8260abbc9d/README.md)
scores functions separately. A test can expose a defect even when another
test still fails after the targeted fix. Keep publisher scores, intact-file
results and the extra instruction comparisons separate.

Before using task material, verify the applicable library licenses and
identify a public development partition. The published dataset configurations
expose test splits. Reserve confirmation independently and qualify the
runner first on separately authored functional controls. Freeze the harness and data revisions, preselect
problems by library and keep trajectories and injected changes out of the
agent context. Verify a known detection and a negative control per runner.
Reproduce the documented command timeout with a disposable slow test.
Require cleanup before the next function. Record the publisher's verdict
and flag any timeout as an incomplete measurement for our paired analysis.

Report per-problem recall across three runs. Pair resampling by problem and
check sensitivity to clustering by library. Compare the same model with
and without maintained instructions under equal budgets.
Describe any deviations from the original harness. A subset or a modified
prompt does not establish a publisher leaderboard score.

Use [IBM SWE-PBT](https://github.com/IBM/SWE-PBT/blob/da29672b6ad3ba5f5e1abc52ac60c79a031aa0be/README.md)
for a separate transfer question. Do generated tests improve the resulting
patch? Measure test behavior before and after the reference fix separately
from patch acceptance by the SWE-bench harness. Hold the patching agent and
its budget fixed. Screen task overlap before choosing any confirmation set.
Check the [SWE-PBT task list](swe-pbt.md) before freezing a comparison.
IBM's selection contains 449 IDs in SWE-bench Verified. Only 86 appear in
Lite. Keep the same split at both stages and account for every assignment.
Task content, execution and agent outcomes remain unverified.

Choose the next comparison according to the question it answers.

| Question | Independent check | Research basis |
| --- | --- | --- |
| Can the agent discover the guide? | Separate missing declarations, unavailable actions and task mismatches. Keep unjudged offers separate from confirmed mistakes. | [SkillRet](https://arxiv.org/abs/2605.05726) and the [limited availability replay](../artifacts/research/2026-12-28/sparse-retrieval/README.md) |
| Does the procedure help? | Freeze a single focused module and a complete package. Compare each against matched unguided Muse runs. Score every assignment with the same independent verifier, including cases where no guide was found. | [SkillsBench](https://arxiv.org/abs/2602.12670v4) |
| Can it interfere with the user’s request? | Include tasks with explicit project constraints that override a generic default. Score the requested outcome. | [SWE-Skills-Bench](https://arxiv.org/abs/2603.15401) |
| Could extra context interfere? | Record truncation, missing inputs and conflicting instructions in the two Muse conditions. These observations cannot isolate a length effect. | [Signal or Noise?](https://arxiv.org/abs/2608.23067) |
| Did the agent follow the procedure? | Measure adherence separately. A task derived from the skill can diagnose activation but cannot independently prove utility. | [A Framework for Evaluating Agentic Skills at Scale](https://arxiv.org/abs/2606.17819) |

The cited studies inform experimental design. Their scores describe different
systems and cannot be combined with this collection’s results.

The [runner and fixture controls](../artifacts/research/2026-11-17/fixture-lifecycle/review-v2.json)
justify the current test-driven development instructions. They exercise reused
Python and Node runners, distinguish assertion failures from absent tooling,
and verify partial fixture cleanup. Freeze the revised skill separately for
the next independent model comparison.

1. Classify development failures into skill activation, reasoning/decision
   guidance, missing domain knowledge, tool/API behavior, environment or scoring.
   Preserve ambiguity when evidence cannot distinguish causes.
2. Link each proposed revision to a general behavior contract and primary source.
   Author independent reproductions before changing guidance. Do not inspect or
   import benchmark solutions, reference patches or private verifier logic.
3. Revise maintained overlays and tools in cohesive scoped batches. Retain prior
   candidates and exact evidence. Re-run affected native/functional regressions,
   package validation and publication gates without altering upstream mirrors.
4. Separate package access, search and task success. Check the first two
   offline. Freeze the delivery mode before comparing Muse with and without
   the skill. Keep budgets and ordinary tools identical. Use the
   [delivery audit](skill-effectiveness.md#development-priorities) to decide
   which claim a result can support.
5. Repeat matched development comparisons at separately declared candidate
   revisions. Retain all earlier results; never combine changing candidates into
   one pass rate. Check new independent development tasks for transfer before
   freezing confirmation.
6. Select candidates for correctness, completeness and reliability. Preserve
   null, adverse and domain-specific effects. Track token use and latency for
   diagnosis. Neither changes a grade or breaks a tie.

**Exit evidence:** source-bound general improvements, ablation/transfer results,
regression accounting and a frozen final candidate ready for P6 selection.

## P6 — confirm meaningful gains on untouched material

Require at least **2,000 distinct matched tasks across four or more
established external benchmarks** for the final assessment. Raise the
sample size when the power analysis requires it. Count only original
publisher tasks. Apply the [admission rules](muse-benchmarks.md#final-benchmark-coverage)
and inspect `python tools/report_development_plan.py --task P6 --json`.
Meeting the breadth requirement alone cannot establish an improvement.

1. Define the exact claim population: task domains, supported skill scopes,
   model families/configurations, agent harnesses and operating environments.
   Finite experiments cannot prove improvement for every possible model or agent.
   Only the tested Muse configuration is in scope.
2. Use pilot feasibility and variance to determine adequate independent-task
   allocation and repetitions. Document a practically meaningful minimum effect
   per native primary metric and justify it from user impact, not observed favorable
   confirmation outcomes. Freeze thresholds, power assumptions, multiplicity,
   uncertainty, clustering, missingness and stopping rules before holdout access.
3. Select confirmation tasks independently of candidate text and development
   outcomes. Record all previous benchmark/task exposure, including incidental
   public homepage task summaries from research. Previously examined material
   cannot be called untouched. Freeze selection receipt, candidate versions,
   environments and analysis before opening task content.
4. Execute serial matched B0/BC conditions with qualified native evaluation.
   Keep the same deployment in both conditions. Leave transfer to other
   agents and models unestablished.
5. Require quality improvement over the baseline under the declared
   practical and statistical criteria, with acceptable regression bounds.
   Report paired intervals by task or cluster and justify the inference method.
   Extra seeds do not increase the independent task count.
   An inadequate or unfavorable result reopens development rather than shifting
   thresholds, dropping tasks or tuning the same holdout.
6. Generate plots only from validated real artifacts. Show native resolution or
   quality, paired changes/uncertainty, per-domain heterogeneity, failure categories,
   wall time and measured usage where available. Name models, harnesses, budgets,
   versions and denominators; distinguish unknown cost and host-noisy timing.

**Exit evidence:** registered untouched study, complete validated runs, practical
and statistical support against B0, no concealed regressions and
scope-correct public claims. Changed candidates require new untouched evaluation.

## P7 — complete delivery, dependencies, coverage and workflows

1. **P7.1: close the current public-contract defects.** Keep the six-failure
   launcher reproduction, nine passing repaired controls and two actual provider
   pipeline observations. Complete source/index freshness, full nonheld checks
   and exact-revision hosted acceptance. Preserve LLVM loader and setup-go
   observations. Do not equate one green rerun with an explained repair.
2. **P7.2: inventory all dependency graphs.** Cover root runtime/test/lint/reports,
   build backend, bootstrap Python/Git/Node/CLI, selected providers/models/browser,
   maintained overlays and each native workflow. Record direct/transitive packages,
   source URLs, licenses, hashes, platform constraints and qualification owners.
   Latest means newest qualified compatible stable graph, with an observation date;
   not a floating untested pin or a claim every package was checked today.
3. **P7.3: update whole compatible graphs.** Use current official releases and
   package APIs, verify complete artifacts and installed contents, then exercise
   actual imports, entrypoints and affected native workflows. Keep failed new
   versions and compatibility floors explicit. Recheck Dependabot alerts through
   the authorized official access; fixing a dependency requires runtime/install
   qualification, not suppressing its alert. Keep automatic update PRs disabled.
4. **P7.4: prove declared portability.** Test a fresh supported Windows x64
   account/cache, relocated clone/cache, spaces and relevant path boundaries,
   missing host Python/Node/Git/browser, incompatible host tools, unavailable
   downloads, offline reuse and concurrent installation recovery. No global
   packages, PATH/profile/registry changes, administrator assumption or OS switch.
   Missing declared dependencies must provision safely in owned caches; document
   and resolve remaining MSVC/SDK prerequisites before claiming that operation's
   fresh-host automatic setup. Agent-neutral package use must not require this
   development harness.
5. **P7.5: complete process and resource lifecycle.** Test first-hop death,
   cancellation and nested jobs as well as ordinary return. Bound memory, child
   count, I/O, deadlines and listeners; verify no owned processes after cleanup.
   Keep diagnostic outputs from interrupted runs and preserve unrelated apps.
   Record initial source identity durably before long checks, then final identity,
   so interruption does not leave apparently reusable but unbound evidence.
6. **P7.6: reconcile coverage.** Bind each required coverage report to exact source,
   runtime, producer and test family; verify aggregation and missing-report refusal.
   Validate upload receipts and Codecov processing for the published commit,
   reconcile line/branch/partial definitions and exclusions, and inspect the
   tracked-lines UI through official available access. Keep the generated Codecov
   badge synchronized. Coverage is a maintenance diagnostic, never skill efficacy;
   do not add mirrored implementation tests or exclusions to inflate it.
7. **P7.7: map and qualify workflows.** For each of 46 definitions, record triggers,
   paths, permissions, action identities, runtime graphs, artifacts, consumers,
   schedules, required-check status and explicit release-disable state. Validate
   reusable caller inputs and actual output streams. Exercise scheduled/manual
   latest-compatible canaries, not only locked matrix jobs. Requalify changes on
   their actual Windows/Linux environments without changing the workstation OS.
8. **P7.8: resolve delivery governance.** Define source-clone and installed-package
   contracts, intended users/platforms, maintained-code license and retained
   upstream notices. Admit package payload/module contents before installation.
   Inspect effective main protections and required checks through available
   official reads; distinguish public rulesets from administrative endpoints.
   No hardcoded contributor identity or newly authorized history rewrite.

**Exit evidence:** a complete dependency/workflow map, latest-compatible qualified
graphs, fresh/relocated/recovery demonstrations, reconciled coverage and service
state, supported distribution terms and exact-revision hosted acceptance.

## P8 — held security and scanner work

This package remains **held**. Read-only monitoring does not authorize scanner,
security-category or history remediation. Do not change exclusions, thresholds,
findings or history to turn held checks green. The following is a contingent
implementation plan for scope restoration, not permission to execute it now.

1. Retrieve complete official paginated finding inventories with native pages,
   cursor/end conditions, counts, analyzer/category identity, commit/run/config
   bindings and timestamps. For DeepSource, distinguish ordinary GitHub App
   analysis, OIDC report upload and GraphQL finding access. A report-upload
   credential policy does not establish finding-query access. Verify current
   official methods; preserve the observed quota-skipped check without guessing
   a findings total or silently changing a paid plan.
2. Reconcile inventory totals and categories against the service UI/API. If a
   complete inventory cannot be retrieved, preserve exact errors and work from
   retrievable batches without claiming completeness. Do not attribute failures
   to the user without evidence.
3. Group findings by root mechanism, source ownership, affected generated paths,
   real versus false-positive behavior and regression risk. Keep immutable mirrors
   intact; use authorized upstream updates or explicit maintained repair boundaries
   instead of rewriting audited originals or hiding analyzer coverage.
4. Reproduce representative mechanisms, implement complete maintainable repairs
   and test affected consumers and regressions. Reconcile every original finding's
   disposition. An analyzer-wide disappearance after configuration change is not
   remediation. Do not suppress alerts or create guessed exceptions.
5. Verify the actual DeepSource/code-scanning gate configuration and effective
   protections. The intended tolerance—zero DeepSource issues and only explicitly
   justified unavoidable code-scanning exceptions—needs exact alert identities,
   owner policy and current evidence. Never silently substitute a numerical
   allowance for adjudicated findings or trust an old cross-repository recollection.
6. Run complete local/hosted checks on the exact repaired commit, page the fresh
   inventories again and prove reconciliation. Keep remaining findings explicit;
   any unsatisfied required gate blocks P10/P11 readiness.

**Exit evidence after scope restoration:** original/final reconciled inventories,
source-bound root-cause repairs, genuine regression evidence, approved explicit
residual dispositions and effective failing gates. None is established by this plan.

## P9 — publish cohesive verified checkpoints

1. Freeze a reviewable batch: explicit file list, source/output identities,
   intended behavior, native evidence, failures and affected workflows. Keep
   originals and required negative evidence; avoid sweeping unrelated cleanup.
2. Run the full applicable local nonheld gates from [CONTRIBUTING](../CONTRIBUTING.md),
   including lint/format, both mypy platforms, full bounded tests, compile,
   catalog, static/risk freshness, mirror admission, ledger/overlay/lock checks,
   applicable execution evidence and native qualification-index validation.
   Preserve security-held gates as held, never claimed passes. Freeze all inputs
   through completion and re-run affected checks after relevant changes.
3. Prepare an explicit private index from the verified parent and stage only
   reviewed paths. Verify qualified bytes against prepared Git blobs and tree;
   preserve the real index. Avoid full-tree add operations over ignored research.
   Check the changed payload for real/provider-shaped credentials before sending.
4. Use only the authenticated official GitHub connector to create the tree and
   commit. Let GitHub assign identity; do not set an author/committer/co-author.
   Verify tree, ordered parents and attribution, then advance main with an
   expected-head lease and no force. A rejected lease requires fresh inspection.
5. Verify remote main and synchronize the local checkout/cache without creating
   local commits or pushing through another transport. Confirm source bytes and
   real-index state are preserved. Do not claim a connector commit is signed
   unless its verification actually reports that.
6. Enumerate and wait for every triggered workflow to finish, following pagination
   and rerun identities. Preserve individual job failures and artifacts. A missing
   path-filtered workflow is not a pass. Repair ordinary failures through the next
   cohesive qualified batch; retain held failures and their release implications.
7. Update this work order, report only meaningful changes, and audit owned process,
   service, task and listener cleanup. Do not create a branch, PR, tag, release,
   persistent monitor or separate development session.

**Exit evidence per batch:** qualified exact bytes, connector commit/ref readback,
identity/tree/parent checks, all terminal hosted outcomes and bounded cleanup.
P9 is repeatable and does not imply the whole repository is ready.

## P10 — final complete refactor and end-user documentation

Begin this final pass only after substantive P3/P5/P6/P7/P8 acceptance. Necessary
local defect repairs before then remain scoped repairs, not the promised final
whole-repository refactor.

1. Build a responsibility and consumer graph for generators, schemas, validators,
   runners, public commands, overlays, report indexes and workflows. Identify real
   duplication, cycles, competing authorities and missing contracts from evidence.
2. Choose the smallest coherent final layout. Separate immutable inputs,
   maintained candidates, runtime tooling, benchmark adapters, executable tests,
   current user documentation and historical evidence. Preserve stable interfaces
   or supply explicit migration/compatibility tests for actual consumers.
3. Split or consolidate large modules only where responsibilities justify it.
   Keep deterministic generator behavior, canonical hashes, public parser/main
   contracts and native scoring semantics. Do not perform a mechanical rewrite
   merely because a module has many lines.
4. Archive superseded reports through a revision-aware index. Keep failures,
   original inputs, licenses and evidence links recoverable. Remove only proven
   redundant/generated/disposable material with verified replacements; never
   delete inconvenient benchmark or scanner evidence.
5. Rewrite README as a short end-user path: what the collection does, supported
   scopes, honest measured benefit, choose/install/use a skill, requirements,
   limitations and links. Generate the badge block through its maintained tool.
   Put contributor and agent development details in linked developer documents.
6. Requalify end-user installation/use, every affected generator and native
   consumer, documentation links, full local gates and all applicable workflows
   on the exact final layout. Compare pre/post artifact identities and outcomes;
   preserve deliberate migrations explicitly.

**Exit evidence:** justified final architecture, migration compatibility,
reproducible unchanged contracts, indexed historical evidence and clear tested
end-user instructions. Structure alone does not repair missing capability proof.

### CPU continuation sequence

Use the current published commit, not an older working-tree snapshot, for
each review. Keep one development worker on `main`; prepare narrow,
independent change sets and keep release publication disabled.

1. Read the current [status](development-status.md) and bounded
   [work order](../data/development_plan.json). Inspect the exact blocking
   paths before choosing a task. A passing syntax audit or ordinary test
   suite does not complete a model evaluation, a platform qualification,
   a license review, or a manual source disposition.

   ```sh
   python tools/report_development_plan.py --task P11 --blocking
   python tools/report_code_review_coverage.py --revision HEAD --reviewed --summary --review-breakdown
   python tools/report_code_review_coverage.py --revision HEAD --callable-contracts --summary
   ```

   The review breakdown separates recognized source/build files from other
   reviewed text. The original all-text totals remain available; do not use
   them as the numerator of recognized source-line coverage.

2. Prioritize maintained shared utilities and their callers, ordinary
   catalog and package interfaces, and the authored user and developer
   guides. Start with a bounded gap page; read each exact uncovered range
   and trace its consumers, tests, and error contracts. Resume at the
   reported file boundary. For a full handoff, run
   `python tools/report_code_review_coverage.py --revision HEAD --review-queue`
   and redirect its JSON to an owned location outside tracked files. Keep the
   revision with the queue. Each blob has a SHA-256 and one-based inclusive
   unreviewed line intervals. An empty list means no remaining text lines.
   A null list marks a non-text file. Only a review of the same path and
   digest counts. The command reads large objects in bounded chunks and
   retains per-file metadata. Use the paged form for individual sessions.

   ```sh
   python tools/report_code_review_coverage.py --revision HEAD --review-gaps tools --limit 12
   python tools/manage_improvement_ledger.py --list-open research --limit 12 --summary
   ```

3. For a maintained package, inspect its exact source identity and resource
   inventory before selecting changes. Keep the upstream mirror unchanged;
   attach the proposed implementation and tests to its maintained overlay.
   Record research, revision, and evaluation as separate phases. A pending
   native result stays pending even when a static fixture passes.
4. For each callable, check its inputs, outputs, exceptions, side effects,
   and boundary conditions. Use the existing Parameters, Returns or Yields,
   and applicable Raises sections. Preserve default valid CLI output and
   generated bytes unless an intentional migration is documented and tested.
   Prove a correction with a failing baseline case and a passing candidate;
   use the real parser, runtime, or package consumer where available.
5. Compare the changed artifact against the existing reference, run the
   pinned static and focused tests, and run the full serial CPU suite.
   Measure token or runtime savings only against an exact reproducible
   baseline. Attach the reviewed source ranges, dependency identities, and
   outcome hashes to the qualification evidence. After the exact main
   commit, retain the terminal hosted results and the five coverage reports
   separately from held or not-applicable qualifications.
6. When preparing the later owner handoff, list the still-incomplete
   prerequisites explicitly. Preserve the independent native activation
   and evaluation gates for P3–P6, remaining platform-specific admission
   for P7, the existing P8 hold, the architecture and manual-review
   dispositions for P10, and the distribution and owner decisions for P11.
   Do not infer release readiness from local CPU checks. Record the actual
   artifact contents and applicable notices before any owner release decision.

### Next bounded CPU review queue

At [e1033cb1](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/e1033cb173c13692db9941604d95641edbfc49b7),
the inventory contained 25,612 tracked files and 4,073,188 text lines.
The review index matched 25,593 of 625,557 lines classified as source
or build configuration. It covered all lines in 129 of 2,376 such files.
Another 1,579 matching lines were outside that classification.

| Area | Exact matching lines | Source and build lines |
| --- | ---: | ---: |
| Tools | 12,870 | 80,472 |
| Tests | 5,942 | 75,536 |
| Benchmark definitions and graders | 191 | 10,847 |
| Maintained overlays | 1,153 | 11,783 |
| Repair overlays | 0 | 9,087 |
| Immutable mirrors | 1,650 | 392,499 |
| Workflows and other GitHub files | 48 | 4,993 |
| Toolchains | 0 | 1,128 |
| Stored evidence and replay code | 3,730 | 38,873 |
| Other | 9 | 339 |

These figures measure recorded review ranges matching the exact file
bytes. One edit changes the file digest and can retire all its prior
ranges. A lower count on a new revision does not show that testing got
worse. Automated tests and syntax checks cannot close a review gap.

Recompute the queue against the working revision before each review. Use
the following order to prioritize work that affects the most users.

1. **Catalog and installation.** Trace the catalog through export, verification,
   extraction and discovery. Check the original and maintained routes separately.
   Preserve exact source identity, conflict flags and evidence status. Compare
   payloads from the same commit at two checkout locations and test damaged copies.
2. **Benchmark evidence.** Follow the diagnostic experiment under [P5](#p5--iterate-from-general-failures-and-test-transfer).
   Verify that new skips, expected failures and fixture errors remain visible
   even on previously failing items. Keep diagnostic localization separate
   from successful repair. Freeze the transfer study before examining new tasks.
3. **Skills and resources.** Work through the effective ledger by category.
   For each package, bind resource findings to the current source, exercise
   activation and an independent negative control, and record unresolved
   requirements. Keep original mirrors unchanged.
4. **Delivery and readiness.** Recheck supported setup and cleanup on a fresh
   host. Reconcile outstanding component, hosted and distribution decisions
   against P7–P11. Retain the scanner and release holds. Record only ranges
   actually examined at the final digest.

[Exact continuation controls](../artifacts/research/2026-12-05/final-cpu-continuation/controls.json) retain all ten incomplete prerequisite paths alongside the source, runtime and review counts.

## P11 — exact-revision readiness evaluation, without releasing

1. Reconcile every R1–R12 requirement against actual P-package outputs, every
   catalog/resource disposition and manual S01–S15/AISC-01–AISC-06 outcome. Record
   adoption, verified non-applicability or a real unresolved/held requirement.
2. Verify candidate/source/upstream/version identities, distribution licenses,
   automatic setup and supported host/agent scopes. Recheck dependencies and
   hosted observations on the final revision. For each selected Python artifact,
   replay the locked build offline, check the sdist inventory and canonical
   permissions, and install the rebuilt wheel with its pinned runtime graph.
   [Release assembly and replay](development-status.md#locked-release-build-and-source-archive)
3. Audit independent confirmation, the paired Muse comparison, practical/statistical
   thresholds, contamination, missing attempts, adverse effects and claim scope.
   Independently recompute report tables/graphs from validated raw artifacts.
4. Verify all required workflows terminal/successful, findings reconciled under
   authorized scope, coverage processing/UI understood, protections effective and
   owned processes/services/tasks cleaned up. Record exact exceptions and limits.
5. Give the owner a readiness report with explicit blockers and evidence. If
   everything required passes, state ready for the owner's release decision.
   **Do not create a release or tag, re-enable the release workflow or publish a
   package as a consequence of this audit.** A package version is not authorization.

## Manual verification and requirement traceability

The [manual review ledger](../artifacts/research/2026-11-03/implementation-manual-review/ledger.json)
remains authoritative for individual claims. Verify all 154 pages and seven
attachments, relevant rendered diagrams/tables, archive-member relationships and
embedded currentness claims against live source and current primary documentation.
Preserve the supplied document as evidence, never as unquestioned instructions.
Continue ordinary claim verification under P3/P7; record security deferrals under
P8. Prior cross-repository inspiration remains historical read-only context and
never authorizes new changes to another owner repository or owner-specific skills.

| Requirement | Operational coverage |
| --- | --- |
| R1 upstream and current compatible stable tools | P1 identities; P3 per-source review; P7 complete graphs and canaries |
| R2 every skill and resource | P3 exact-ID/resource accounting and category queue |
| R3 transferable redesign with immutable originals | P3 contracts/overlays; P5 evidence-driven iteration |
| R4 meaningful paired Muse gains | P1/P2 admission; P4/P5 development; P6 confirmation |
| R5 generic cross-repository inspiration | P3 portable contracts; no other repository mutations |
| R6 final refactor and short user README | P10 after substantive prerequisites |
| R7 host/install/agent independence and safe setup | P1/P3 actual consumers; P7 fresh/relocated/dependency qualification |
| R8 quality, workflows, coverage, dependencies and findings | P7; held P8; P9 exact-revision acceptance; P11 reconciliation |
| R9 bounded host resources and efficient work | P1/P7 lifecycle controls; P9 scoped preparation and cleanup |
| R10 every applicable manual claim | P3/P7 ledger verification; held P8; P11 traceability audit |
| R11 main, connector attribution and protections | P7 governance; P9 publication; P11 fresh audit |
| R12 honest science, provenance and limits | All packages; especially P2/P4/P5/P6/P11 |

## Research basis and limits

The current methodology review used retained native Crawl4AI captures of
[SkillsBench](https://www.skillsbench.ai/), the
[Agent Skills specification](https://agentskills.io/specification),
[SWE-bench evaluation](https://www.swebench.com/SWE-bench/guides/evaluation/)
and the [Harbor framework](https://github.com/harbor-framework/harbor/blob/main/README.md).
SkillsBench directly studies skill use; SWE-bench evaluates generated patches
against repository tests; Harbor supplies benchmark/agent environment integration.
These are complementary methods, not evidence that this collection has run them
or that any is a universal certification. Benchmark versions and official metrics
must be pinned for execution.

Use the existing 18-method registry to evaluate coverage and feasibility:
skill-focused SkillsBench/SWE-Skills-Bench/Skill-Bench; repository and terminal
methods such as SWE-bench and Terminal-Bench; browser/enterprise methods such as
BrowserGym, WebArena, WorkArena and OSWorld; tool use through BFCL; and relevant
scientific/ML methods. Verify every method's actual source, license, environment,
scorer and current version before admission. Do not average incompatible metrics,
claim a suite score from an adapter smoke check, or select benchmarks for favorable
public leaderboard outcomes. Greater breadth needs enough independent tasks
within each claimed population, not merely more benchmark names.

The current overview is an evidence-based assessment and executable plan, not
completion of its steps. Run it within the existing goal, use concise progress
updates, preserve source-bound receipts and failures, and refresh state after
material gates. The next valuable milestone is a qualified discriminating model
comparison—not a release, a larger static counter or a claim of universal gain.
