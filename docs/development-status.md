# Development status and implementation handoff

This handoff uses `8d9a9fad1a92ecacb45a42bb112d8eba33f01f7e` as its published code baseline. The current update aligns the TestEval collectors on incomplete outcomes and verifies nested capture paths. Use one development worker on `main`. The work order tracks package dependencies and owner holds. [Published baseline](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/8d9a9fad1a92ecacb45a42bb112d8eba33f01f7e) · [Work order](../data/development_plan.json) · [Implementation plan](improvement-plan.md)

## Current position

- The catalog contains 673 skills across 15 categories. The maintained manifest covers 33 overlays and 217 files. The effective ledger records 34 completed, 279 active, and 360 pending research reviews. Revision has 10 completed, 54 active, 602 pending, and 7 inapplicable entries. Evaluation has 6 active and 667 pending entries. [Skill ledger](../data/improvement_ledger.json) · [Maintained manifest](../data/improved_skills_manifest.json)
- The frozen publisher development cohort contains 12 tasks and 36 scheduled slots. The retained preflight records zero common admissions and zero counted attempts. Three tasks declare both the original build and unit-test stages. [Frozen selection](../benchmarks/agent-effectiveness/development/swe-skills-pilot-v1/selection.json) · [Publisher preflight](../artifacts/research/2026-11-13/cohort-execution-preflight/matrix.json)
- Native CPU controls exported, verified, and extracted all 29 portable maintained packages together in a 268-file ZIP payload. The archive preserves original instructions, notices, and raw Git identities. Aggregate distribution licensing and Python distribution contents still need an owner decision. [Architecture review](repository-architecture-review.md) · [Maintained delivery evidence](../artifacts/research/2026-12-03/portable-package-verification/controls.json)
- Codex 0.174.0 discovered all six expected entries in each of two isolated installations. The empty control returned zero package entries. The Linux crawler admission verified 97 installed distributions, 87 provider source files, and 289 browser files. Six official public pages have native, scope-reviewed captures. [Offline client controls](../artifacts/research/2026-12-04/evidence-index-and-link-report/controls.json) · [Linux crawler controls](../artifacts/research/2026-12-02/linux-crawler-admission/controls.json)
- The Linux crawler installer passed cold setup with networking disabled, reuse, and relocation with a space and a non-ASCII character in the path. Fresh browser download and a public page capture passed separately. Two independent offline source builds reproduced the exact wheel used by that installer. [Linux setup controls](../artifacts/research/2026-12-02/linux-crawler-setup/controls.json) · [Linux build controls](../artifacts/research/2026-12-02/linux-wheel-builder/controls.json)
- The distribution inventory checked 29 of 31 pinned upstream trees. The retained Git mirror reconstructed the video skill's exact original root tree and MIT notice. The music scope retains its recorded package notice and still lacks an exact upstream root tree. Both source-lock notices match the original Git blobs and cover 27 catalog entries. Another 32 mirrored skill packages include conventional notice text files. All 30 maintained overlay notices match their recorded normalized digests. Two of those notices have distinct raw Git digests. [Distribution inventory](../artifacts/research/2026-12-01/release-distribution-scope/distribution-inventory.json) · [Source notice recovery](../artifacts/research/2026-12-04/exact-research-and-evaluator-receipts/source-notice-controls.json)
- Release publishing is manually disabled. The owner separately authorizes any release, tag, or reactivation. P8 retains the scanner, alert, and history hold. [Release workflow](../.github/workflows/release.yml) · [Release criteria](improvement-plan.md#p11--exact-revision-readiness-evaluation-without-releasing)

## Published development checkpoints

The checkpoint record lists each commit and its verification results. [Development checkpoints](development-history.md#published-development-checkpoints)

## Integration evidence

The exact source inventory at `7cc59fbe` classified 2,014 source and build files. Review receipts matched 13,852 lines across 109 files, including 79 complete files. The Python census found 143 command entry points with missing applicable documentation sections. The directory report identifies the next committed line ranges to review. [Range report](documentation-guide.md#find-unreviewed-source-ranges) · [Controls](../artifacts/research/2026-12-04/source-review-gap-navigation/controls.json)

Python MCP 2.3.0 established and closed a loopback Streamable HTTP session under the `2025-11-25` handshake. The portable fixture discovered a tool, verified a typed result and preserved the error for invalid arguments. [MCP loopback controls](../artifacts/research/2026-12-04/mcp-streamable-http-loopback/controls.json) · [Python transports](../included/improved/skills/mcp-builder-current/references/python-contracts.md)

Next.js 16.5.0 built the fixture with default Turbopack, explicit Turbopack, disabled build caching and Webpack. The local development requests and bundle analysis passed with networking isolated. The disabled agent options preserved the existing instructions file. The maintained entry uses 366 pinned WordPiece tokens compared with 600. The detailed commands and version rules are available on demand. [Next.js controls](../artifacts/research/2026-12-04/nextjs-turbopack-release-contract/controls.json) · [Fixture replay](../artifacts/research/2026-12-04/nextjs-turbopack-release-contract/README.md) · [Maintained skill](../included/improved/skills/nextjs-turbopack-cache/SKILL.md)

Archive verification reads the ZIP and its digest from one file handle and checks the size and modification time afterward. Both direct verification and extraction rejected a file edited during the digest step in the native regression. [Archive verification controls](../artifacts/research/2026-12-04/portable-package-snapshot-contract/controls.json)

The archive verification checkpoint census covered 192 tracked Python files. Of 1,216 public callables, 543 have docstrings, 230 have a parameter section, and 237 have a return or yield section. 168 entry points are missing a section that applies to their interface. [Callable contract census](../artifacts/research/2026-12-04/portable-package-snapshot-contract/controls.json)

The portable archive uses canonical caseless identities for files and directories. The authored documentation audit resolved 65 section links across 162 guides. The latest Azure ZIP carried 26 maintained files and a local provider index through detached extraction and offline client discovery. [Portability controls](../artifacts/research/2026-12-04/portable-package-name-contract/controls.json)

The Azure references now separate alternative YAML examples, keep template IDs independent of version labels, select artifact tasks by Azure DevOps product, and preserve test reports after failures. The four optional guides use 15,144 pinned WordPiece tokens. The source index is available on demand. [Reference controls](../artifacts/research/2026-12-04/azure-pipelines-reference-contracts/controls.json)

The maintained Azure Pipelines guide selects pull-request behavior by
repository provider and loads references on demand. The basic CI route
uses 1,449 pinned WordPiece tokens compared with 9,374 in the original.
The Go example propagates test failures and keeps JSON and coverage files.
The multi-stage example satisfies the staging prerequisite on `main` and
keeps production gated on successful staging. The original guide,
examples, and Apache license are retained with the package. The detached ZIP
carried all 21 maintained files with exact Git modes and raw bytes.
Codex 0.174.0 found the Azure entry and three bundled tools in a relocated installation.
[Detached package and discovery](../artifacts/research/2026-12-04/maintained-review-census/controls.json)
[Azure Pipelines controls](../artifacts/research/2026-12-04/azure-pipelines-guide/controls.json)

The dependency-lock verifier checks the project and lock again after
resolution. A real offline pip-tools fixture reproduced the original
passing result after a project edit. The revised command returned an error,
and its output for unchanged inputs matched. The developer verifier reads
the same 31-byte uv version file as the workflow installers.
[Resolver controls](../artifacts/research/2026-12-04/dependency-lock-inputs/controls.json)

The work-order report lists the current status of each prerequisite and
checks for incomplete references and cycles. The P11 report used 354
pinned WordPiece tokens compared with 33,097 in the complete work order
at `7b01a77a`.
[Current audit steps](improvement-plan.md#p11--exact-revision-readiness-evaluation-without-releasing) · [Report controls](../artifacts/research/2026-12-04/work-order-report/controls.json)

The publisher report rejects inconsistent task metadata and attempt counts.
The recorded 12-task, 36-slot report reproduced its original bytes.
[Publisher report controls](../artifacts/research/2026-12-04/publisher-cohort-record-contract/controls.json)

Nine workflow helper contracts describe their arguments and returned fields.
The 47-workflow map, action inventory and both command help outputs matched
the published tools during replay.
[Workflow interface controls](../artifacts/research/2026-12-04/workflow-callable-contracts/controls.json)

The Makefile generator stages the scaffold before creating the destination.
A native 16-byte write limit left a partial output with the original generator.
The revised generator left the destination available and passed a normal retry.
Successful scaffold bytes and modes matched.
[Makefile controls](../artifacts/research/2026-12-04/makefile-scaffold-write/controls.json)

The Windows packaging correction passed on the hosted runner. All five
coverage reports matched the same 187 committed Python files.
[Corrected Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/47291685624)

The shared bootstrap uses uv 0.13.12. The hosted Windows candidate verified
the archive and all three executables and completed fresh setup and reuse for
the validation environment, CocoIndex, and Crawl4AI. The Linux replays
installed the three hashed graphs, reproduced the reporting image, and
verified fresh setup and reuse for both providers with networking disabled.
[Native controls](../artifacts/research/2026-12-04/uv-shared-pin/controls.json) · [Windows run](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/47294567797)

The repository-conventions review closes both original resource dispositions.
The baseline package carries the normalized metadata, and the maintained
package carries the original metadata bytes in provenance. The maintained
guide uses 502 pinned WordPiece tokens, down from 3,186 for the original.
[Delivery controls](../artifacts/research/2026-12-04/repository-conventions-delivery/controls.json)

The Cosmos CLI rejects four malformed composite-index inputs before opening a
client. All eight previous SDK fixture cases reproduced the same receipts and
output. The replay used a local transport.
[Cosmos SDK controls](../artifacts/research/2026-12-04/cosmos-composite-index-contract/controls.json)

The Windows packaging tests exposed the path representation in the staging
error. The helper supplies the platform filename string to the original
exception type. Four Linux coverage reports matched the published source.
The failed Windows lane prevented the coverage collector from running.
[Windows job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/47287166115/job/144886528219) · [Path and partial coverage controls](../artifacts/research/2026-12-04/windows-package-diagnostic/controls.json)

The ledger validates shared evidence bytes once per invocation. A replay of
the same ledger reduced evidence reads from 902 to 379 and verified the same
default command output. The three-row research summary used 225 pinned
WordPiece tokens, down from 881 for the full page.
[Ledger navigation controls](../artifacts/research/2026-12-04/ledger-navigation/controls.json)

The original MCP Builder package has a complete 10-file research inventory.
The unchanged connection helper still fails to import with Python MCP 2.3.0
because it imports the earlier Streamable HTTP client name. The maintained SDK
controls cover local stdio. Live remote interoperability and agent efficacy
require separate evidence.
[Source review](../artifacts/research/2026-12-04/mcp-builder-source-review/controls.json)

The revised source normalizer passed two offline builds at the published
checkpoint. The reconstructed wheel matched the release wheel and passed
locked installs on Python 3.11 and 3.14.
[Published build replay](../artifacts/research/2026-12-04/ledger-navigation/published-package-build.json)

The package commands report the requested parent when staging cannot begin.
The source normalizer verifies the complete gzip stream before replacement.
The previous and revised commands produced identical bytes for a 29-skill
maintained ZIP and a retained source archive. At the published baseline,
two separate offline builds reproduced both Python artifacts. Rebuilding
from the sdist reproduced the wheel. The wheel passed locked installations
on CPython 3.11.18 and 3.14.10.
[Packaging and build controls](../artifacts/research/2026-12-04/package-diagnostics-and-build/controls.json)

The current qualification index links its retained history by SHA-256. The
earlier inventory replay checked 1,146 evidence files and reproduced the same
validation result. Reading the current index alone uses fewer context tokens.
The failure report reproduced all 70 retained Markdown targets byte for byte.
Thirteen callable contracts were documented across eight existing commands with
byte-identical help output.
[Evidence controls](../artifacts/research/2026-12-04/evidence-index-and-link-report/controls.json)

The collector reads the committed source snapshot once. Five archived
hosted reports reproduced the exact collector output while source-file
reads fell from 1,124 to 189.
[Collector controls](../artifacts/research/2026-12-04/coverage-and-package-read-contracts/collector-controls.json)

The v10.4.2 action installed the official uv 0.13.9 archive under Node 24
and verified its published SHA-256.
[Fresh action control](../artifacts/research/2026-12-04/coverage-and-package-read-contracts/setup-uv-cold-controls.json)

The coverage producer and collector compare raw Python files to the
committed Git blobs. Two controls caught a checkout where line-ending filters
made different bytes appear clean. The staged CPU report's 187 measured files
matched the exact tree, and the source checks passed in both Git object formats.
[Coverage guide](coverage.md) · [Coverage controls](../artifacts/research/2026-12-03/portable-package-verification/coverage-source-controls.json)

The hosted record links exact workflow runs, job outcomes, and coverage receipts. [Hosted validation evidence](development-history.md#integration-evidence)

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

At `ec8a724b`, 574 of 1,217 public callables had docstrings across 192 tracked Python files. 150 command entry points were missing applicable sections. The current batch documents 17 callables across four reporting tools. All 14 compared CLI outcomes matched at the same inputs. A directory blocking `summary.json` now preserves the previous report, and the archive replay produced identical JSON and Markdown. [Reporting controls](../artifacts/research/2026-12-04/paired-reporting-contracts/controls.json) · [Sampling receipt](../artifacts/research/2026-12-04/paired-reporting-contracts/sampling-result.json) · [Report replay](agent-trial-protocol.md#replay-the-archived-report)

Run the documentation census with `python tools/report_code_review_coverage.py --callable-contracts --summary`. At `cabe8d97`, the summary used 165 pinned WordPiece tokens and the detailed entry point list used 3,126. The command reproduced the earlier inventory and list for that revision. The audit and verification tools now describe 11 more callable contracts. Their command outputs and filtered quality audit matched the previous implementation. [Callable documentation controls](../artifacts/research/2026-12-04/auditable-callable-documentation/controls.json)

The published CLI checkpoint documents 560 of 1,216 public callables across 192 tracked Python files. 160 entry points are missing applicable parameter or output sections. [Earlier callable totals](../artifacts/research/2026-12-04/portable-package-revision-contract/controls.json)

The current review documents 17 callables across the standalone review, README badge, upstream comparison and inventory verification tools. The bundled review script matches its maintained copy. Help and invalid-argument bytes and exit status match the prior versions across all five scripts. New upstream comparisons record the revised implementation checksum. Continue with the remaining public command contracts in the exact-revision inventory. [Offline CLI controls](../artifacts/research/2026-12-04/offline-cli-docstring-contracts/controls.json)

The maintained census reads both qualification layouts. At `7ce1a865`, it found 11,686 source-bound reviewed lines across 77 files, with 76 files fully covered. The summary uses 164 pinned WordPiece tokens, and the detailed report uses 4,358. [Census controls](../artifacts/research/2026-12-04/maintained-review-census/controls.json) · [Commands](development-implementation-guide.md#whole-repository-code-and-architecture-review)

The current plan derives its inventory from the exact published inputs. The
ordered steps prioritize CPU-ready work, hosted acceptance, the native Windows
compiler, and independent study admission. Historical counts remain dated.
[Implementation plan](improvement-plan.md) · [Plan and package controls](../artifacts/research/2026-12-03/portable-package-verification/controls.json)

The code census at `27f18310` counts 1,209 public
functions and methods across 190 maintained tooling
and grader modules. It records 508 docstrings,
200 parameter sections, and
195 return or yield sections. Another
185 entry functions lacked applicable sections
at that revision. Verify command examples and behavior with each contract review.
[Current callable inventory](../artifacts/research/2026-12-04/evidence-index-and-link-report/controls.json) · [Documentation guide](documentation-guide.md)

The documentation inventory contains 157 root guides and 689 generated catalog
pages under `docs/`. Review authored setup, catalog delivery, evaluation and
contributor guides against their current entry points. Update generated pages
through their producers. Keep source mirrors, license notices and historical
benchmark evidence fixed. [Architecture work order](../data/development_plan.json)

## Installation and developer setup review

Direct assembly accepts `HEAD` and abbreviated commit names. It resolves them before reading the ZIP inputs and records the full commit ID. Both forms produced the same bytes and verified report as a regular export. [Package revision controls](../artifacts/research/2026-12-04/portable-package-revision-contract/controls.json)

The ZIP CLI reports unsupported archive versions consistently. The
assembler and verifier count the manifest within the same 512 MiB limit.
Both sample package variants reproduced their original archive bytes.
[Package controls](../artifacts/research/2026-12-04/coverage-and-package-read-contracts/package-controls.json)

A fresh Linux crawler profile installed and launched offline. The same profile
then retrieved the official Python style guide with strict TLS and matching
browser and provider URLs.
[Fresh crawler controls](../artifacts/research/2026-12-04/coverage-and-package-read-contracts/fresh-crawler-controls.json)

Public-document receipts verify the observed browser URL when the metadata
is linked. Direct and redirected official Python documentation captures
preserved their native results and exact URL evidence.
[Research policy](agent-tools.md) · [Native capture controls](../artifacts/research/2026-12-04/exact-research-and-evaluator-receipts/crawl-controls.json)

All 29 portable maintained packages exported, verified, and extracted in one
268-member payload excluding the manifest. The five renamed-source packages
retain the catalog's repository identity and the exact pinned upstream URL.
The other two maintained records are native testing repairs documented for
use from a clone. Both ordinary sample archives stayed byte-identical.
[Installation](installation.md) · [Package controls](../artifacts/research/2026-12-03/portable-package-verification/controls.json)

The rewritten Linux installation commands exported, verified and extracted a
real catalog package. The package refactor produced byte-identical baseline
and maintained ZIPs and preserved installation in a path with spaces and
Unicode. For 31 maintained IDs it inspected 673 rows per catalog and source
lock, down from 20,863, with the same 31 source admission checks. The guide
contains 1,601 pinned WordPiece tokens, down from 1,884.
[Installation](installation.md) · [Package controls](../artifacts/research/2026-12-03/installation-contracts/controls.json)

A fresh Linux Python 3.12.14 environment installed the exact hashed developer
lock and the editable distribution with networking disabled. uv 0.13.9
verified all 30 installed distributions. The contributor guide identifies the
registry-dependent lock re-resolution step and the cached package setup path.
[Development setup](development.md#set-up-validation-from-a-fresh-clone)

## Reporting and command examples

The Markdown link report now checks exact UTF-8 bytes and names the first differing byte. Mixed-case HTTP and mail links stay outside the local target list. The 70-target retained report reproduced byte for byte. [Link report controls](../artifacts/research/2026-12-04/markdown-link-report-freshness/controls.json)

The Flink comparator streams UTF-8 input files into job ID and count records. With 300,000 rows per file on Python 3.12.14, median peak memory fell from 88,444 KiB to 75,284 KiB across three runs per implementation. The commands reported identical stdout, stderr and status on the large fixture and six smaller cases. The TF-IDF loader rejects JSON exponents that overflow a finite float. [Comparison controls](../artifacts/research/2026-12-04/benchmark-comparison-input-contracts/controls.json)

Both chart commands verify the encoded types of recorded counts and fractions.
The historical multi-task report and all nine SVGs reproduced their exact bytes.
The number of non-default pair projections fell from four to two.
Both chart commands preserved existing output after a write reached a Linux file
size limit.
[Chart and report controls](../artifacts/research/2026-12-04/trial-report-chart-contracts/controls.json)

The reporting check replayed nine archived attempts offline. All six fresh
report files matched byte for byte before and after the refactor. The
historical JSON and Markdown also matched exactly. The historical charts
matched as normalized SVG and decoded PNG pixels. The bytecode writer now
checks the reader's 16 MiB limit before publishing an archive.
[Trial replay](agent-trial-protocol.md#replay-the-archived-report) · [Reporting controls](../artifacts/research/2026-12-03/reporting-and-cli-contracts/controls.json)

The coverage guide's producer and collector completed a local run against the
published revision. Five retained hosted reports still match their 186 source
files. The collector now rejects duplicate lane declarations.
[Coverage guide](coverage.md#run-tests-with-coverage)

A static audit checked 85 Python examples across 27 of 157 authored root
guides. Of the 48 entry points, 47 show help in the locked base environment.
The archived SimPO reproducer shows help once its pinned NumPy dependency is
installed. Its original bytes remain bound to the archived evidence. The
comparison reproduced all five synthetic cases with the pinned public input.
[Comparison guide](research-skillsbench-simpo.md#separate-snapshot-comparison-control)

## Catalog recovery and package graphs

The skill audit publishes its JSON and Markdown together through the catalog transaction. Failed writes and installs preserve the previous pair. The file-only snapshot rejects a directory at either output. [Audit publication controls](../artifacts/research/2026-12-04/skill-audit-report-publication/controls.json) · [Recovery commands](development.md)

Catalog recovery now uses the same 1 MiB journal limit when reading a
pending transaction and when discarding a check-only stage. A journal one
byte over the limit preserves its stage for inspection. The normal unscoped
and scoped recovery commands passed, including an idempotent retry after
restoring the original output. The original and revised implementations
produced identical results at all 20 recorded writer interruption points.
[Recovery guide](development.md#catalog-rebuild-requires-upstream-checkouts) · [Catalog controls](../artifacts/research/2026-12-03/catalog-recovery-and-graph-contracts/controls.json)

The file fingerprint still matches the complete committed skills mirror.
Metadata calls through `Path.stat` dropped from 79,030 to 19,757 in that
control, and a dangling symlink is rejected. The registered npm comparison
now parses the already verified manifest bytes. Both implementations returned
the same two exact replacement files and verified the committed mirror pair.
[Graph registry](../data/dependency_graphs.json)

## Source-lock validation

The source-lock validator now reports missing, malformed, invalid UTF-8 and
directory inputs through the same JSON result shape. It verifies portable
skill paths within the declared checkout before hashing. Offline validation
retained identical JSON for all 673 committed mirrors. The strict live
example passed on a linked Git worktree and reported a dirty checkout as
an error. [Source-lock guide](development.md#catalog-rebuild-requires-upstream-checkouts) · [Native controls](../artifacts/research/2026-12-03/source-lock-cli-contracts/controls.json)

A signature check across 19 reviewed Python modules found 83 new
documented argument lists in signature order and no mismatches in those
lists. The documentation guide also calls out archived reproducer hashes
and dependencies needed before command parsing.
[Documentation guide](documentation-guide.md#verify-instructions-before-publication)

Provider admission now binds the shared path guard independently of catalog
journal code. Fourteen path cases kept their previous results. The Linux
provider identities respond to guard changes, and both Windows launchers
declare the guard as an input. Both detached package variants include it and
load from a relocated installation. Historical and current fixture support
imports passed on Linux.
[Mandatory agent tools](agent-tools.md)

The reporting checkpoint also reproduced the Python distribution offline.
[Build and install evidence](#locked-release-build-and-source-archive)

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
