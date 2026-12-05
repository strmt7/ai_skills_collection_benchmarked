# Development status and implementation handoff

This handoff uses `56b9de0ab3a7350aa26573b655f3d16fef1530a2` as its published code baseline. The current update documents native attempt diagnostics and TestEval verification. Use one development worker on `main`. [Published baseline](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/56b9de0ab3a7350aa26573b655f3d16fef1530a2) · [Work order](../data/development_plan.json) · [Implementation plan](improvement-plan.md)

## Current position

- The catalog contains 673 skills across 15 categories. The maintained manifest covers 35 overlays and 230 files. The effective ledger records 36 completed, 279 active, and 358 pending research reviews. Revision has 10 completed, 57 active, 599 pending, and 7 inapplicable entries. Evaluation has 6 active and 667 pending entries. [Skill ledger](../data/improvement_ledger.json) · [Maintained manifest](../data/improved_skills_manifest.json)
- The frozen publisher development cohort contains 12 tasks and 36 scheduled slots. The retained preflight records zero common admissions and zero counted attempts. Three tasks declare both the original build and unit-test stages. [Frozen selection](../benchmarks/agent-effectiveness/development/swe-skills-pilot-v1/selection.json) · [Publisher preflight](../artifacts/research/2026-11-13/cohort-execution-preflight/matrix.json)
- Native CPU controls exported, verified, and extracted all 29 portable maintained packages together in a 268-file ZIP payload. The archive preserves original instructions, notices, and raw Git identities. Aggregate distribution licensing and Python distribution contents still need an owner decision. [Architecture review](repository-architecture-review.md) · [Maintained delivery evidence](../artifacts/research/2026-12-03/portable-package-verification/controls.json)
- Codex 0.174.0 discovered all six expected entries in each of two isolated installations. The empty control returned zero package entries. The Linux crawler admission verified 97 installed distributions, 87 provider source files, and 289 browser files. Six official public pages have native, scope-reviewed captures. [Offline client controls](../artifacts/research/2026-12-04/evidence-index-and-link-report/controls.json) · [Linux crawler controls](../artifacts/research/2026-12-02/linux-crawler-admission/controls.json)
- The Linux crawler installer passed cold setup with networking disabled, reuse, and relocation with a space and a non-ASCII character in the path. Fresh browser download and a public page capture passed separately. Two independent offline source builds reproduced the exact wheel used by that installer. [Linux setup controls](../artifacts/research/2026-12-02/linux-crawler-setup/controls.json) · [Linux build controls](../artifacts/research/2026-12-02/linux-wheel-builder/controls.json)
- The distribution inventory checked 29 of 31 pinned upstream trees. The retained Git mirror reconstructed the video skill's exact original root tree and MIT notice. The music scope retains its recorded package notice and still lacks an exact upstream root tree. Both source-lock notices match the original Git blobs and cover 27 catalog entries. Another 32 mirrored skill packages include conventional notice text files. All 30 maintained overlay notices match their recorded normalized digests. Two of those notices have distinct raw Git digests. [Distribution inventory](../artifacts/research/2026-12-01/release-distribution-scope/distribution-inventory.json) · [Source notice recovery](../artifacts/research/2026-12-04/exact-research-and-evaluator-receipts/source-notice-controls.json)
- Release publishing is manually disabled. The owner separately authorizes any release, tag, or reactivation. P8 retains the scanner, alert, and history hold. [Release workflow](../.github/workflows/release.yml) · [Release criteria](improvement-plan.md#p11--exact-revision-readiness-evaluation-without-releasing)

## Published development checkpoints

The checkpoint record lists each commit and its verification results. [Development checkpoints](development-history.md#published-development-checkpoints)

## Integration evidence

Two evidence-reporting tools now document 14 callable contracts. Thirteen CLI outcomes matched byte for byte, and two archived TestEval calibrations verified all 18 cases. [Evaluator reporting controls](../artifacts/research/2026-12-05/native-evidence-reporting-contracts/controls.json)

A graph registration changed or removed during staging now aborts preparation. Two native fixture controls preserved the catalog, mirror, and edited registry, then published a valid retry at the same receipt path. Seven callables document their contracts, and three existing CLI outcomes matched byte for byte. [Graph refresh controls](../artifacts/research/2026-12-05/dependency-graph-registration-recheck/controls.json) · [Refresh guide](dependency-graph-updates.md)

The workflow inventory can emit one validated workflow in its existing JSON schema. The Offline Validation example uses 7,482 of the full inventory's 60,070 pinned WordPiece tokens. Default output matched byte for byte. [Workflow inventory](workflow-contracts.md) · [Native projection controls](../artifacts/research/2026-12-05/workflow-inventory-projection/controls.json)

Fifteen CocoIndex runtime callable contracts now describe their inputs and results. Eleven CLI outcomes matched, and the shared model checker verified all eleven pinned model files offline. [Runtime contract controls](../artifacts/research/2026-12-05/cocoindex-runtime-contracts/controls.json)

The source-verifying search adapter reuses file bytes within each response. The 12-hit native replay read seven files and retained identical verification results. [Search verification controls](../artifacts/research/2026-12-04/semantic-hit-source-reuse/controls.json)

The SWE-Skills-Bench pytest verifier normalizes captured paths once per report. The 25-case native control made 180 path normalizations, down from 4,320, and retained the exact result bytes and two rejections. Thirteen CLI outcomes matched. [Verifier controls](../artifacts/research/2026-12-04/swe-skills-verifier-contracts/controls.json)

The source-review commands reuse one Git process to read the committed qualification records. Nine CLI outcomes matched byte for byte on two Git versions. The current review commands launched four Git processes, down from 210 in the matching controls. [Review evidence controls](../artifacts/research/2026-12-04/review-evidence-batch/controls.json)

The artifact writer keeps an existing POSIX file’s permissions throughout staging and replacement. A short staged write now leaves the previous artifact in place. The native modes covered both JSON and text. [Artifact write controls](../artifacts/research/2026-12-04/atomic-artifact-file-contracts/controls.json)

Five provider tools document 29 callable contracts while preserving their executable syntax. Fifteen CLI outcomes matched byte for byte, and CocoIndex verified 126 installed source files offline. [Provider CLI controls](../artifacts/research/2026-12-04/provider-validation-callable-contracts/controls.json) · [Provider reference](agent-tool-reference.md#source-bound-execution)

The release audit reached 10 incomplete prerequisites in the published work order. The work-order report retains one shortest route per prerequisite and preserves the six existing command outcomes. [Work-order controls](../artifacts/research/2026-12-04/development-work-order-paths/controls.json) · [Release audit](improvement-plan.md#p11--exact-revision-readiness-evaluation-without-releasing)

The maintained changelog entrypoint uses 251 pinned WordPiece tokens compared with 474 for the vendor entrypoint. Its portable collector reproduced four exact commits and retained immutable links. The native fixture also checked the requested range, an empty range, shallow history and bounded output. [Collector controls](../artifacts/research/2026-12-04/wiki-changelog-evidence/controls.json) · [Portable skill](../included/improved/skills/wiki-changelog-evidence/SKILL.md)

The readiness summary used 84 pinned WordPiece tokens compared with 3,852 for the full console record in the scripted eligible case. All three statuses retained their exit codes and tests verified the full evidence files. [Readiness controls](../artifacts/research/2026-12-04/native-readiness-summary/controls.json) · [Metadata guide](native-benchmark-controller.md#account-quota-and-model-metadata)

The handoff keeps the active review and delivery routes. The history preserves the prior measurements and their links. [Compaction controls](../artifacts/research/2026-12-04/active-status-and-review-history/controls.json) · [Earlier review and delivery controls](development-history.md#earlier-review-and-delivery-controls)

The provider phase runner adds the interpreter bytecode flag before command text or script paths. Native child Python kept a literal `-B` argument in both modes and still reported bytecode writing disabled. [Interpreter controls](../artifacts/research/2026-12-04/provider-interpreter-arguments/controls.json) · [Provider reference](agent-tool-reference.md#source-bound-execution)

The developer lock verifier reproduced the complete pinned graph from a primed uv cache with networking disabled. Two caches that could install locked packages lacked universal resolver metadata and reported the missing inputs. [Offline resolver controls](../artifacts/research/2026-12-04/offline-developer-lock-verification/controls.json) · [Setup guide](development.md#locked-python-setup)

A source change during corpus preparation leaves the destination available for a retry. The native control reused the same destination and preserved the original manifest and source bytes for a stable input. Package extraction and corpus preparation share the same directory installation step. [Corpus controls](../artifacts/research/2026-12-04/semantic-corpus-staging/controls.json) · [Linux index guide](../toolchains/cocoindex-code/linux.md#index-and-search)

The catalog writer now validates the stored prepared journal before creating the recovery marker. Five invalid cases retained the old outputs and their staged files. An unchanged transaction kept its normal journal and backups. [Catalog journal controls](../artifacts/research/2026-12-04/catalog-prepared-journal-check/controls.json) · [Recovery guide](development.md#catalog-rebuild-requires-upstream-checkouts)

A short Linux provider log write now aborts the phase and waits for its worker to exit. Normal exit status and log bytes matched the native control. Both managed tools rebuilt offline and the browser launched. [Linux log controls](../artifacts/research/2026-12-04/linux-provider-log-contracts/controls.json) · [Managed tool guide](agent-tools.md#source-bound-execution)

The bootstrap probe now requires the package directory created by setup and restores the import path after each check. The native 29-distribution graph produced the original JSON bytes, and the launcher matched the native namespace, annotation and indentation behavior on Python 3.12, 3.13 and 3.14. [Probe controls](../artifacts/research/2026-12-04/bootstrap-readiness-contracts/controls.json) · [Setup guide](development.md#windows-x64-managed-setup)

The maintained documentation index entrypoint uses 265 pinned WordPiece tokens, down from 1,537 in the pinned vendor entrypoint. The optional schema guide adds 372 tokens. A local Markdown parser verified both link destinations, and the repository route fixture verified three real documents. [Formatter controls](../artifacts/research/2026-12-04/llms-txt-documentation-index/controls.json) · [Portable skill](../included/improved/skills/wiki-llms-index/SKILL.md)

The archived coverage command reproduced the four available Linux reports against 189 source files. It rejected a five-report request and left the checkout on `main`. The same command verified historical source in test repositories using both Git object formats. Two offline builds of the published baseline matched byte for byte. The rebuilt wheel matched and installed with its locked runtime graphs on Python 3.11 and 3.14. [Archive and build controls](../artifacts/research/2026-12-04/archived-coverage-replay/controls.json) · [Coverage guide](coverage.md#run-tests-with-coverage)

The packaging suite created the baseline Git fixture once compared with 40 times before the change. The serial Linux suite made 493 Git calls compared with 725 and passed the isolated copy regression. The work-order report rejects duplicate JSON fields and retains six existing command behaviors. [Validation controls](../artifacts/research/2026-12-04/release-validation-inputs/controls.json) · [Coverage guide](coverage.md#run-tests-with-coverage) · [Work order](improvement-plan.md)

The detailed component controls are available alongside the published checkpoints. The work order below describes the current prerequisites and open implementation steps. [Component qualification evidence](development-history.md#component-qualification-evidence)

## Work-order status

| Package | Status | Next acceptance evidence |
| --- | --- | --- |
| P0 Baseline and scope | Complete | Retain the original assessment and update exact-revision observations alongside new checkpoints. |
| P1 Representative execution | Active | An instruction-clean, officially signed-in harness with a retained native calibration and recorded resource and usage policy. |
| P2 Publisher task admission | Active | Complete source-tree restoration, publisher image and dependency identity, every original evaluator stage, and common admission for all retained task conditions. |
| P3 Whole-skill improvement | Active | Source-bound resource dispositions, portable supported changes, exact client activation, and independent evidence per maintained candidate. |
| P4 Native comparison tooling | Active | A separate public task and its independent scorer through the actual native boundaries, with every setup and execution outcome retained. |
| P5 Development comparison | Active | A separately frozen candidate, prospective paired blocks, two baselines, and independent scores that account for failures and missing attempts. |
| P6 Untouched confirmation | Pending | Frozen independent confirmation once its candidate's P3 and P5 gates are met. |
| P7 Dependency and integration work | Active | An exact platform graph and native compatibility evidence per changed dependency, with continuing true latest-compatible results. |
| P8 Scanner and history work | Held | Explicit owner scope restoration, then exact official inventories and verified remediation within the granted scope. |
| P9 Development publication | Active | Exact prepared tree, connector identity and expected-head update, plus terminal job and artifact evidence. |
| P10 Final architecture pass | Pending | Closure of the plan's prerequisites, observed consumer edges, and verified compatibility migrations. |
| P11 Release-readiness audit | Pending | Exact final evidence across requirements, native confirmation, distribution, protections, held gates, and owner decision. |

The effective ledger and the work order distinguish research, implementation, and model evaluation. Each review remains bound to its source signature. Use the executable queue when adding evidence or selecting the next reviewed package. [Skill improvement method](skill-improvement-method.md) · [Work order](../data/development_plan.json)

## Callable and documentation review

At `572409c0`, 631 of 1,220 public Python callables had docstrings and 121 command entry points were missing an applicable section. The source review matched 17,155 of 549,651 tracked source lines across 138 files, with 87 files fully covered. Page through exact uncovered source and review authored guides against their entry points. [Review commands](development-implementation-guide.md#whole-repository-code-and-architecture-review) · [Documentation guide](documentation-guide.md) [Earlier controls](development-history.md#callable-and-documentation-review)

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
2. The POSIX projection binds Git executable bits and verbatim link targets to the existing v1 byte capture. Nine complete pinned trees have passed Linux handoff controls. The five smaller recent controls used empty baselines to transfer 1,606 blobs, including 17 executables and two symlinks. Verify the topology receipt in the native controller before invoking a task. [Transfer guide](native-source-topology.md) · [Five complete handoffs](../artifacts/research/2026-12-02/pinned-cpu-source-roundtrips/roundtrips.json)
3. Use a prospectively qualified large-file projection for tasks that need it. The complete pinned TanStack tree passed a 2,351-part handoff and restored 2,349 Git blobs. Scoped tests also restored the 10,003,571-byte Prometheus fixture and the 22,288,212-byte Nx asset. The full Prometheus tree includes a root `AGENTS.md` prohibited by the current workspace context policy, and the full Nx tree needs additional disk space for the transfer copies. [Large-file evidence](../artifacts/research/2026-12-02/native-large-files/review.json)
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
| Nx workspace patterns | Build and unit test | Resolve the original Node image, preserve pnpm 10.28.2 and the complete workspace, and qualify both evaluator stages. |
| Go monads | Unit test | Restore the exact publisher Go archive, run the original locked setup, and verify its native package graph and score. |
| Bats shell testing | Unit test | Carry the qualified Linux source snapshot through the native handoff. Qualify any future corrected publisher protocol separately. |
| TanStack Query patterns | Unit test | Resolve the exact Node image, preserve links and workspace identity, and qualify the full original test graph. |
| GraphQL schema design | Unit test | Use the verified Apollo source handoff. Reconcile the original publisher runtime with the retained dependency and compile controls, then replay the original score. |
| GitLab CI patterns | Unit test | Carry forward the full-tree handoff and recovered Ruby control. Use the verified Bundler 2.7.1 lock analysis. Qualify the missing exact gems and run the original evaluator. |
| Mypy type checking | Unit test | Reuse the verified interpreter and Pytest controls. Freeze the selected Mypy graph and complete execution admission before counted attempts. |

The source mode inventory describes the files at each pinned project tree. A mode count is an input to native qualification. Required execution semantics depend on the task's actual commands. [Mode inventory](../artifacts/research/2026-12-01/publisher-cohort-status/source-topology.json) · [Recorded cohort](../artifacts/research/2026-11-13/cohort-execution-preflight/matrix.json)

## Other implementation work in order

### P1, P4, P5, and P6

1. Verify the official signed-in environment and resource policy using the documented instruction-clean profile. Keep personal files, credentials, and development history outside that profile. Retain isolated cleanup and teardown evidence. [Benchmark subject policy](benchmark-subject-policy.md)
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

Use exact official artifacts and run the compatibility controls for each
affected platform before changing dependency pins. For the shared uv update,
check the regular bootstrap, provider, and coverage runs at the published
revision. The pre-adoption Windows and Linux controls are linked above.
The LLVM 23.1.7 Windows AMD64 archive passed inspection on Linux. The
Windows native-fuzzing qualification follows the held cybersecurity scope.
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
```

After each change, confirm the exact expected Git state, source signatures, and owned-process cleanup. Use compact search results to select the source locations, then retain the complete verified receipt. [Linux search and receipts](../toolchains/cocoindex-code/linux.md)
