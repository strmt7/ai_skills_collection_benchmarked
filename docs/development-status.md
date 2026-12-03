# Development status and implementation handoff

This handoff uses `eaea06624452a7384761a9c9b46d806dcbc38bf6` as its published code baseline. The current update bounds qualification file reads and verifies the exact bytes used to parse each review. Use one development worker on `main`. The work order remains the authority for package status, dependencies, and owner holds. [Published baseline](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/eaea06624452a7384761a9c9b46d806dcbc38bf6) · [Work order](../data/development_plan.json) · [Implementation plan](improvement-plan.md)

## Current position

- The catalog contains 673 skills across 15 categories. The maintained manifest covers 31 overlays and 182 files. The effective ledger records 31 completed, 282 active, and 360 pending research reviews. Revision has 10 completed, 52 active, 604 pending, and seven inapplicable entries. Evaluation has six active and 667 pending entries. [Skill ledger](../data/improvement_ledger.json) · [Maintained manifest](../data/improved_skills_manifest.json)
- The frozen publisher development cohort contains 12 tasks and 36 scheduled slots. The retained preflight records zero common admissions and zero counted attempts. Three tasks declare both the original build and unit-test stages. [Frozen selection](../benchmarks/agent-effectiveness/development/swe-skills-pilot-v1/selection.json) · [Publisher preflight](../artifacts/research/2026-11-13/cohort-execution-preflight/matrix.json)
- Baseline and opt-in maintained ZIP export, verification, and relocation paths have native CPU evidence. The 98-file maintained control carried 24 committed package files across three skills. Export shares the committed inventory's normalized digest checks and records raw Git identities and modes. Aggregate distribution licensing and the intended Python distribution contents remain release decisions. [Architecture review](repository-architecture-review.md) · [Maintained delivery evidence](../artifacts/research/2026-12-02/maintained-package-delivery/controls.json)
- Codex 0.173.0 discovered all six expected entries in each of two relocated installations. The empty control returned zero package entries. The Linux crawler admission verified 97 installed distributions, 87 provider source files, and 289 browser files. Six official public pages have native, scope-reviewed captures. [Offline client controls](../artifacts/research/2026-12-02/stable-client-discovery/controls.json) · [Linux crawler controls](../artifacts/research/2026-12-02/linux-crawler-admission/controls.json)
- The Linux crawler installer passed cold setup with networking disabled, reuse, and relocation with a space and a non-ASCII character in the path. Fresh browser download and a public page capture passed separately. Two independent offline source builds reproduced the exact wheel used by that installer. [Linux setup controls](../artifacts/research/2026-12-02/linux-crawler-setup/controls.json) · [Linux build controls](../artifacts/research/2026-12-02/linux-wheel-builder/controls.json)
- The distribution inventory checked 29 of 31 pinned upstream trees. Two requests returned HTTP 404. Both source-lock notices match the original Git blobs and cover 27 catalog entries. Another 32 mirrored skill packages include conventional notice text files. All 30 maintained overlay notices match their recorded normalized digests. Two of those notices have distinct raw Git digests. [Distribution inventory](../artifacts/research/2026-12-01/release-distribution-scope/distribution-inventory.json)
- Release publishing is manually disabled. The owner separately authorizes any release, tag, or reactivation. P8 retains the scanner, alert, and history hold. [Release workflow](../.github/workflows/release.yml) · [Release criteria](improvement-plan.md#p11--exact-revision-readiness-evaluation-without-releasing)

## Published development checkpoints

| Commit | Completed work | Verification or result |
| --- | --- | --- |
| `e40c2cd8` | Reap Linux provider worker groups before reporting command status. | Native exit and timeout controls verified normal command status, scoped cleanup, and retrieval. |
| `2fb565f8` | Add portable versioned-documentation guidance and complete three source reviews. | Real CPython 3.12 and 3.13 path behavior and a detached package were checked. |
| `061036fd` | Refresh the action pin in the disabled release workflow. | Local action controls used a private HTTP fixture. The workflow retained its manual owner-controlled path. |
| `4a1e6774` | Map workflow declarations, runtime setup, artifact transfers, and hosted settings. | The inventory covered 46 checked-in workflows, 64 jobs, and 417 steps on that revision. |
| `41a14ee3` | Add a source-bound queue for unfinished research, revision, and evaluation. | The queue matched independent counts and preserved the ledger and review inputs. |
| `1b206df6` | Review four ECC frontend packages and repair detached guide links. | Native Node, Next.js, and Chromium controls covered the documented sample behavior. |
| `1a444601` | Refresh the setup-uv pin at 31 uses across 27 workflows. | Twenty-nine of 32 exact workflows passed. All five offline lanes, coverage, and both CocoIndex jobs passed. |
| `c5266460` | Accept qualifying Docker OCI saves and bind both archive verifiers into grader and trial evidence. | The retained Go archive matched all 14 layer identities. Two small OCI fixtures loaded and cleaned up on the local engine. |
| `715cb35f` | Add an atomic selected-overlay hash refresh and record Explain This PR and Makefile research. | The refresh reproduced the historical three-overlay manifest exactly. Native C controls verified include paths and header-triggered rebuilds. |
| `4c38b3d8` | Align coverage and Hypothesis pins and isolate Offline cancellation groups by event. | The full locked Linux suite and the Windows seeded audit passed. Windows Offline caught the audit lock checkout-byte difference. |
| `79aabdac` | Preserve checkout bytes and historical ZIPs, expose committed overlay inventories, shorten installation and search context, and fix disabled-workflow changelog selection. | All five hosted validation lanes and coverage passed. The Windows Java retry succeeded after its first download returned HTTP 500. |
| `cadedb7f` | Shorten all 673 generated agent-ready entrypoints. | The full local suite passed with 3,577 tests and 202 skips. Real package export and extraction used the exact commit. |
| `c32d459b` | Bind 12 source trees and 36 frozen slots to the recorded preflight and publish the implementation handoff. | The full serial suite passed with 3,585 tests and 202 skips. Metabase and GitLab exceeded the raw tracked-file ceiling comparison. |
| `fdc191a9` | Verify ordered publisher aggregates and restore the exact pinned Bats source on Linux. | Four native scoring controls matched the original aggregate. The full serial suite passed with 3,597 tests and 202 skips. |
| `92bd411f` | Audit source notice coverage and standardize serial development. | A relocated three-skill ZIP preserved all three selected notice files. All five hosted validation lanes and coverage passed. |
| `ca6807ee` | Preserve native source topology across v1 byte handoffs. | The pinned Bats tree retained all 376 Git blobs, and a native smoke test passed. The full serial suite passed with 3,607 tests and 202 skips. |
| `0ec3f7e3` | Refresh 13 setup-node pins across nine workflows. | All 33 hosted setup-node steps succeeded. All five Offline lanes and coverage passed. |
| `9b7d085c` | Transfer pinned native files above the v1 part limit through an opt-in POSIX topology sidecar. | Full TanStack source restored all 2,349 Git blobs. The serial suite passed 3,617 tests with 202 skips. |
| `9928c6a2` | Review four Event Hubs TypeScript resources and shorten maintained checkpoint guidance. | Seven SDK controls passed locally on Node 24 and 26 and on hosted Linux and Windows. The serial suite passed 3,617 tests with 202 skips. |
| `16015bc6` | Verify five complete pinned Linux source handoffs and build pydicom from its restored tree. | All 1,606 blobs matched. A second pydicom run reproduced the wheel and sample digests. The serial suite passed 3,617 tests with 202 skips. |
| `2c26cc06` | Repair the reporting lock for older supported Python versions and project its markers for seeded verification. | Linux Python 3.11 and 3.12 passed native smoke tests. Hosted seeded verification passed. The serial suite passed 3,622 tests with 202 skips. |
| `d7f5ad8d` | Validate publisher report inputs, fix the lock test's line-ending assumption, and add an exact code census. | The default report reproduced the frozen JSON. The full serial suite passed 3,627 tests with 202 skips. |
| `e96edcc7` | Separate catalog staging from source input roots and bound new installation names. | Native source fixtures passed replay, all 673 locked routes matched, and the detached ZIP reproduced byte for byte. The full serial suite passed 3,629 tests with 202 skips. |
| `8b482a96` | Preserve both native attempt errors when grading and cleanup fail. | The fixture retained matching attempt and result records with the collection digest. The full serial suite passed 3,630 tests with 202 skips. |
| `5b04aa5c` | Recover failed native receipt writes and protect input paths during admission. | Failure controls kept prior receipt bytes and protected paths. The full serial suite passed 3,639 tests with 202 skips. |
| `66c4eca4` | Bound native packet allocation and keep grading output clear of captured source trees. | An accepted packet reproduced byte for byte. The full serial suite passed 3,643 tests with 202 skips. |
| `8b7d93a6` | Fix metadata delimiters and expose scoped recovery through the catalog CLI. | All 673 parses matched. The interrupted transaction restored both original files. The full serial suite passed 3,647 tests with 202 skips. |
| `f14b7f2c` | Compact the 15 category discovery pages and verify every skill guide route. | The pinned tokenizer measured 246,479 fewer tokens and all 673 detailed guides matched byte for byte. The full serial suite passed 3,648 tests with 202 skips. |
| `e4244c70` | Bind catalog locks to unique mirror identities and exact Git worktree roots. | A real linked worktree passed. The recovery control exercised all 20 process-exit cuts. The full serial suite passed 3,654 tests with 202 skips. |
| `d33a5488` | Bound detached package Git reads, preserve both installation errors, and repair managed citations. | The full serial suite passed 3,656 tests with 202 skips. Both published-source archives verified the 10 citations and installed after relocation. |
| `2b2a4a10` | Verify each committed overlay digest and classify the syntax inventory. | The full serial suite passed 3,657 tests with 202 skips. The published inventory reproduced all 30 package reports and 170 file records. |
| `b3d3f9d1` | Repair the Cosmos container helper and preserve Microsoft's original instructions, helper, and MIT license. | The published helper reproduced eight controls with the released SDK and an in-memory transport. All 31 inventories matched across 178 files. The full serial suite passed 3,662 tests with 202 skips. |
| `c30d7732` | Export maintained packages with deterministic discovery and provenance. Stabilize the Cosmos mirror's Windows checkout bytes. | The serial suite passed 3,667 tests with 202 skips. The relocated three-skill archive passed 14 controls. The targeted hosted Windows retry and collector passed, and all five raw coverage reports matched 183 source files. |
| `d4169e3c` | Admit the Linux crawler profile and qualify offline skill discovery in Codex 0.173.0. | The serial suite passed 3,669 tests with 202 skips. Both skill archive formats discovered the same six routes. All five hosted Offline lanes and the collector passed, and the raw coverage reports matched 183 source files. |
| `8d7e20bd` | Add managed Linux crawler setup and recovery. | The serial suite passed 3,674 tests with 202 skips. All five hosted Offline lanes and the collector passed, and the raw coverage reports matched 184 source files. |
| `e4bdfeaa` | Reproduce the pinned Linux crawler wheel in a new local build stage. | The serial suite passed 3,675 tests with 202 skips. Five hosted coverage reports matched 185 source files. Two offline builds reproduced the wheel. |
| `9198c38f` | Lock release build inputs and normalize the source archive. | The serial suite passed 3,678 tests with 202 skips. Two offline builds reproduced both archives. Five hosted coverage reports matched 186 source files. |
| `134c3985` | Preserve native CocoIndex startup errors and verify uv 0.13.12 on Linux. | The serial suite passed 3,679 tests with 202 skips. A fresh offline profile matched all 74 distributions, and a forced startup exit preserved both errors. All five hosted coverage reports matched 186 source files. |
| `12dd8c2a` | Audit maintained examples and defer imports in the wheel builder CLI. | The serial suite passed 3,679 tests with 202 skips. The audit reproduced all counts and diagnostics, and the wheel rebuilt offline. All five hosted coverage reports matched 186 source files. |
| `fe117754` | Verify pinned mirror identity before inventorying research resources. | The serial suite passed 3,682 tests with 202 skips. All 673 catalog identities matched. Seven stale-source writes were rejected, and five hosted coverage reports matched 186 files. |
| `636fa36c` | Preserve shared project instructions in the Claude Code guide. | The serial suite passed 3,682 tests with 202 skips. All five source resources were reviewed, the guide uses 466 pinned WordPiece tokens, and five hosted coverage reports matched 186 files. |
| `88169398` | Shorten the mandatory-tool policy and retain the complete execution reference. | The serial suite passed 3,682 tests with 202 skips. The routine read uses 1,093 pinned WordPiece tokens, and five hosted coverage reports matched 186 files. |
| `04a9dfa9` | Speed catalog verification and preserve coverage receipts. | The serial suite passed 3,686 tests with 202 skips. All 673 mirror checks matched. The collector retained its prior receipt under a native write limit. |
| `caae7352` | Canonicalize retained PAX fields in source archives. | The serial suite passed 3,686 tests with 202 skips. Reversing retained PAX field order produced identical archive bytes. |
| `eaea0662` | Qualify both MCP SDKs from the maintained package. | The serial suite passed 3,686 tests with 202 skips. Two ZIP exports matched byte for byte, and both SDKs passed both protocol modes after extraction. |

The latest wrapper rollout saved 62,403 tokens across the set under the pinned WordPiece tokenizer, with the median falling from 680 to 588. The shorter installation guide fell from 6,523 to 1,621 tokens and keeps the original heading anchors. An actual five-hit Linux search used an 855-byte summary and retained its 7,028-byte complete report. The detailed compatibility reference retains the original advice. [Wrapper measurements](../artifacts/research/2026-12-01/compact-agent-ready-entrypoints/measurements.json) · [Context measurements](../artifacts/research/2026-12-01/repository-architecture-review/context-measurements.json) · [Compatibility reference](skill-limitations.md)

## Integration evidence

- The `caae7352` push completed 10 workflows and 57 jobs. All five Offline lanes and the coverage collector passed. The downloaded reports matched 186 exact source files. Seven workflows passed, and the three held gates retained their outcomes. [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/47070720862) · [Coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/47070720862/job/144144032101)

- The `b3d3f9d1` Windows Offline lane stopped at native source qualification. The Git checkout replay reproduced the hash mismatch by converting 334 lines in the normalized Cosmos mirror to CRLF. A scoped LF attribute preserved the exact existing blob under all three Git line-ending settings in the replay. The Windows hosted lane remains the platform confirmation. [Windows failure](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46898967878/job/143522966708) · [Checkout control](../artifacts/research/2026-12-02/maintained-package-delivery/controls.json)

- All four Linux Offline lanes passed on `b3d3f9d1`. The downloaded coverage shards matched 182 committed Python sources. The aggregator skipped after the Windows qualification failure. [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46898967878)

- The `2b2a4a10` push completed 10 workflows and 57 jobs. Seven workflows passed, including all five Offline lanes and the coverage collector. The five downloaded shards matched 182 committed Python sources. The three held gates retained their outcomes. [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46894281429) · [Coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46894281429/job/143514050223)

- The `d33a5488` push completed 14 workflows and 62 jobs. Ten workflows passed overall. All five Offline lanes and the coverage collector succeeded, and the five shards matched 182 committed Python sources. The three previous held gates retained their outcomes. The separately triggered native fuzzing workflow stopped at its latest-stable LLVM version check. [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46890046920) · [Coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46890046920/job/143503319019) · [LLVM version check](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46890046427/job/143491364814)

- The `e4244c70` push completed 10 workflows and 57 jobs. All five Offline lanes and the coverage collector succeeded. Five downloaded shards matched 182 committed Python sources. Seven workflows succeeded and the three held gates retained their outcomes. [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46886148928) · [Coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46886148928/job/143490143281)

- The `f14b7f2c` push completed 10 workflows and 57 jobs. All five Offline lanes and the coverage collector succeeded. Five downloaded shards matched 182 committed Python sources. Seven workflows succeeded and the three held gates retained their outcomes. [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46882671211) · [Coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46882671211/job/143475218630)

- The `8b7d93a6` push completed 10 workflows and 57 jobs. All five Offline lanes and the coverage collector succeeded. Five downloaded shards matched 182 committed Python sources. Seven workflows succeeded and the three held gates retained their outcomes. [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46878257645) · [Coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46878257645/job/143463652955)

- The `66c4eca4` push completed 10 workflows and 57 jobs. All five Offline lanes and the coverage collector succeeded. Five downloaded shards matched 182 committed Python sources. Seven workflows succeeded and the three held gates retained their outcomes. [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46875238152) · [Coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46875238152/job/143449214088)

- The `5b04aa5c` push completed 10 workflows and 57 jobs. All five Offline lanes and the coverage collector succeeded. The downloaded coverage bundle matched 182 committed Python sources. Seven workflows succeeded and the three held gates retained their failures. [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46871848004) · [Coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46871848004/job/143436837451)
- The `8b482a96` push completed 10 workflows and 57 jobs. All five Offline lanes and the coverage collector succeeded. The downloaded coverage bundle matched 182 committed Python sources. Seven workflows succeeded and the three held gates retained their failures. [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46868534294) · [Coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46868534294/job/143426675481)
- The `e96edcc7` push completed 10 workflows and 57 jobs. All five Offline lanes and the coverage collector succeeded. The downloaded coverage bundle matched 182 committed Python sources. Seven workflows succeeded and the three held gates retained their failures. [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46865629253) · [Coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46865629253/job/143414256780)
- The `d7f5ad8d` push completed 10 workflows and 57 jobs. The corrected Windows lane passed. All five Offline lanes and the coverage collector succeeded and the downloaded coverage bundle matched 182 committed Python sources. Seven workflows succeeded and the three held gates retained their failures. [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46862483305) · [Windows validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46862483305/job/143395107847) · [Coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46862483305/job/143403001224)
- The `2c26cc06` hosted `lock-consistency` job passed its seeded report-lock verification against the report requirements. [Dependency verification job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46857049301/job/143376196819)
- All eight report compatibility jobs passed at `2c26cc06`, covering Python 3.11 through 3.14 on Linux and Windows. [Offline report matrix](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46857049481)
- The first `2c26cc06` Windows Offline lane failed in the new report-lock test. The test now explicitly supplies a CRLF source and checks that the verifier writes an LF seed and preserves the source bytes. [Windows failure](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46857049481/job/143376197723) · [Cohort and lock controls](../artifacts/research/2026-12-02/publisher-report-review/controls.json)
- The `79aabdac` push completed 32 workflows with 29 successful workflows. All five Offline lanes and the coverage collector passed. The Windows lane accepted the audit lock's qualified bytes. The Java Windows retry used the same pinned JDK and completed successfully. [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46748601105) · [Coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46748601105/job/143016447658) · [Java run](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46748601195)
- The exact `cadedb7f` wrapper rollout completed 10 hosted workflows and 57 jobs. Seven workflows succeeded. All five Offline lanes and coverage passed, with six digest-identified coverage artifacts. The three held gates retained their failures. A real MCP Builder archive from that commit verified all 82 manifested files and extracted into a path with spaces and Unicode. The older three-skill ZIP also reproduced byte for byte after the renderer change. [Hosted run and artifact inventory](../artifacts/research/2026-12-01/publisher-cohort-status/hosted-wrappers.json) · [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46752301518) · [Coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46752301518/job/143028079454) · [Archived delivery controls](../artifacts/research/2026-12-01/repository-architecture-review/delivery-controls.json)
- The `c32d459b` cohort checkpoint completed 10 workflows and 57 jobs. Seven workflows, all five Offline lanes, and coverage passed. The downloaded coverage receipt and its five reports matched 180 exact committed source files. [Hosted cohort evidence](../artifacts/research/2026-12-01/release-distribution-scope/hosted-cohort.json) · [Coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46758299108/job/143049207211)
- Development now pins coverage 7.18.0 and Hypothesis 6.170.27 in both shared graphs. A fresh Linux environment installed all 29 active development packages using verified hashes. A Windows-target resolver checked the combined 67-package audit, report, and coverage-parser graph. The Windows runner separately passed both seeded lock checks. [Dependency evidence](../artifacts/research/2026-12-01/dependency-lock-alignment/review.json)
- The established held failures cover the two CodeQL action pin discrepancies, the CodeQL open-alert budget, and Gitleaks patch-history findings. Preserve the exact outcomes and their source revisions in later acceptance reports. [Held work](improvement-plan.md#p8--held-security-and-scanner-work) · [Hosted checks](https://github.com/strmt7/ai_skills_collection_benchmarked/actions)
- All five hosted lanes and coverage passed for `ca6807ee`. Its stable-action audit identified the new setup-node release at 13 pins across nine workflows. The verified v7.2.0 bundle selected the configured Node 26.13.1 on a local cache hit. The updated pins retain the existing workflow inputs. [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46828046771) · [Setup-node release evidence](../artifacts/research/2026-12-02/setup-node-action/review.json)
- The `9b7d085c` push completed 10 workflows and 57 jobs. Seven workflows succeeded, and the three held gates retained their outcomes. All five Offline lanes and the coverage collector passed. The downloaded reports matched 182 exact committed Python sources. [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46838372741) · [Coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46838372741/job/143319145851)
- The Event Hubs workflow passed on Linux and Windows at `9928c6a2`. Both downloaded artifacts matched their published hashes and the exact committed inputs. Each runner passed the five existing callback cases and seven new reference cases. [Event Hubs workflow](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46845279233)
- The `16015bc6` push completed 10 workflows and 57 jobs. Seven workflows succeeded, and the three held gates retained their outcomes. All five Offline lanes and coverage passed. The downloaded reports matched 182 exact committed Python sources. [Offline validation](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46849391371) · [Coverage job](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/46849391371/job/143358069805)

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

## Publisher cohort follow-through

Run the CPU-only cohort report to inspect exact task identities, original evaluator order, and scheduled conditions. The JSON can support a per-task checklist without reopening the large preflight matrix. [Cohort command](../tools/report_publisher_cohort.py) · [Recorded report](../artifacts/research/2026-12-01/publisher-cohort-status/cohort-report.json) · [Pinned source-tree inspection](../artifacts/research/2026-12-01/publisher-cohort-status/source-topology.json)

```sh
python tools/report_publisher_cohort.py
python tools/report_publisher_cohort.py --json > .venv/publisher-cohort.json
```

### Restore the original filesystem contract

1. Bind each admitted source snapshot to the original repository, commit, tree, paths, and mode inventory. The full pinned trees contain executables in 11 projects and symlinks in five, with zero Git submodule entries. Metabase has 17,897 tracked leaves and GitLab has 65,786. Both exceed the current 16,384-file capture ceiling before declared exclusions. Check the complete effective capture and qualify a revised bounded contract where a required source scope exceeds it.
2. The POSIX projection binds Git executable bits and verbatim link targets to the existing v1 byte capture. Seven complete pinned trees have passed Linux handoff controls. The five latest controls used empty baselines to transfer 1,606 blobs, including 17 executables and two symlinks. Verify the topology receipt in the native controller before invoking a task. [Transfer guide](native-source-topology.md) · [Five complete handoffs](../artifacts/research/2026-12-02/pinned-cpu-source-roundtrips/roundtrips.json)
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

1. Use the exact cached publisher Python image for eligible CPU work. Check native tool and dependency identities under the original setup commands. The retained Go OCI archive has 1,734,397,952 bytes of expanded layer tar data. Restore it on an isolated engine with additional importer working space, then verify the expected image ID and ordered layer identities before building.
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
| Clojure write | Unit test | Qualify the publisher Java and Clojure graph against the full pinned Metabase source and exact verifier. |
| pydicom DICOM parsing | Unit test | Use the verified source handoff and wheel control. The v5 scripted diagnostic uses the original 300-second timeout. Retain the original environment and independent execution evidence for admission. |
| Nx workspace patterns | Build and unit test | Resolve the original Node image, preserve pnpm 10.28.2 and the complete workspace, and qualify both evaluator stages. |
| Go monads | Unit test | Restore the exact publisher Go archive, run the original locked setup, and verify its native package graph and score. |
| Bats shell testing | Unit test | Carry the qualified Linux source snapshot through the native handoff. Qualify any future corrected publisher protocol separately. |
| TanStack Query patterns | Unit test | Resolve the exact Node image, preserve links and workspace identity, and qualify the full original test graph. |
| GraphQL schema design | Unit test | Use the verified Apollo source handoff. Reconcile the original publisher runtime with the retained dependency and compile controls, then replay the original score. |
| GitLab CI patterns | Unit test | Preserve the entire pinned source tree and qualify the publisher Ruby and task dependency graph. |
| Mypy type checking | Unit test | Use the verified Black source handoff. Qualify the exact Python publisher dependencies and original native verifier. |

The source mode inventory describes the files at each pinned project tree. A mode count is an input to native qualification. Required execution semantics depend on the task's actual commands. [Mode inventory](../artifacts/research/2026-12-01/publisher-cohort-status/source-topology.json) · [Recorded cohort](../artifacts/research/2026-11-13/cohort-execution-preflight/matrix.json)

## Other implementation work in order

### P1, P4, P5, and P6

1. Verify the official signed-in environment and resource policy using the documented instruction-clean profile. Keep personal files, credentials, and development history outside that profile. Retain isolated cleanup and teardown evidence. [Benchmark subject policy](benchmark-subject-policy.md)
2. Finish one representative native calibration from setup through independent scoring. Retain original command outcomes even when the subject fails or a dependency blocks execution. [Native benchmark controller](native-benchmark-controller.md)
3. Select an independent public development task that exercises the general skill behavior. Qualify its original task and scorer, then freeze matched comparison conditions and exposure rules prospectively. Run the conditions serially and retain the complete planned table. [Benchmark execution plan](benchmark-execution-plan.md)
4. Once the candidate passes its scoped development criteria, run confirmation on untouched tasks with the same independent score rules. Recompute comparisons and retained plots from source-bound native outcomes. [Improvement plan](improvement-plan.md)

### P3 and delivery

1. Start from the bounded queue. Use the exact source signature for the next review and inspect every declared file, required resource, provider dependency, and license. Link the evidence to the current Git revision. [Review method](skill-improvement-method.md)
2. Keep provenance and notices beside each maintained change. Refresh the selected package hashes for entries in the maintained manifest. Update the package's repair record for a separately qualified repair. Use the committed inventory report when a transfer or detached client needs raw bytes and Git modes. [Overlay CLI](../tools/validate_improved_skills.py)
3. Run a real native client or CLI against the isolated package and a deliberate relocation case. Verify discovery, complete resources, and expected errors. Bind any score or comparative outcome separately through the existing evaluation protocol. [Installation](installation.md)
4. For a maintained ZIP variant, begin with one explicitly selected owned package. Bind its raw tree, recorded normalized hashes, provenance, notice, and one discovery route to the archive manifest. Exercise export, verification, extraction, and activation. Keep the baseline v1 archive reader and historical replay fixtures available. Aggregate licensing and the intended Python distribution remain explicit owner decisions. [Architecture review](repository-architecture-review.md)
5. Use the distribution inventory to resolve applicability per repository, pinned revision, skill, and nested resource. A three-skill ZIP control carried both declared source notices and the MCP Builder package-local notice through extraction. Determine which obligations apply to the wider release payload. Record how each export carries the required files and links. The current Python metadata declares empty package and module lists and has no project license fields. [Distribution inventory and ZIP control](../artifacts/research/2026-12-01/release-distribution-scope/distribution-inventory.json)

```sh
python tools/manage_improvement_ledger.py --list-open research --limit 3
python tools/validate_improved_skills.py --package-inventory anthropics-skills-skills-mcp-builder-skill-md --json
```

#### Replay the maintained MCP Builder package

The TypeScript SDK 2.4.0 selected `2025-11-25` by default. A client pinned to
`2026-07-28` failed with `ERA_NEGOTIATION_FAILED` when the server connected a
plain `StdioServerTransport`, including when the server listed both versions.
The official `serveStdio` factory passed both eras. The Python 2.3.0 fixture
passed 13 checks per era. The entrypoint fell from 1,329 to 1,252 tokens under
the pinned WordPiece tokenizer. [SDK controls](../artifacts/research/2026-12-03/mcp-stdio-sdk-contracts/controls.json) · [TypeScript fixture](../included/improved/skills/mcp-builder-current/references/typescript-contracts.md) · [Python fixture](../included/improved/skills/mcp-builder-current/references/python-contracts.md)

1. Verify the committed ten-file package inventory, export it with
   `--maintained`, and extract to a fresh path. Compare the raw Git digests,
   normalized manifest digests, original instructions, and package notice.
   [Maintained delivery](installation.md)
2. From the relocated package, use the integrity-locked npm graph and a
   hash-locked Python SDK environment. Run strict TypeScript compilation and
   both stdio protocol modes per SDK. Retain the selected versions, structured
   results, and error receipts. The relocated checkout copy passed this step.
   [Native controls](../artifacts/research/2026-12-03/mcp-stdio-sdk-contracts/controls.json)
3. Before using the mirrored sample as evaluation input, freeze precise task
   wording and independently verify every answer. The projectile question's
   expected `87.25` m matches displacement. The trajectory length is `87.73` m.
   Track the remaining upstream resource review and the independent efficacy
   work separately. [Scoped review](../artifacts/research/2026-12-03/mcp-stdio-sdk-contracts/review.json) · [Evaluation method](skill-improvement-method.md)

#### Bind research inventories to the catalog source

The inventory command writes the normalized resource hashes that make up the
catalog tree digest. It compares both the tree and `SKILL.md` digests before
updating the ledger and checks the declared Git modes where the catalog has them.
The native fixture reproduced seven stale-source writes on the prior CLI. The
current CLI rejected all seven and accepted both valid controls, including
normalized CRLF. All 673 mirror identities matched. An in-memory inventory run
covered 472 eligible skills and 16,189 files. [Ledger controls](../artifacts/research/2026-12-02/ledger-inventory-source/controls.json) · [Git file-mode behavior](https://git-scm.com/docs/git-config.html#Documentation/git-config.txt-corefileMode)

1. Run the ledger's bounded research queue and choose an exact skill ID. Review
   the catalog entry and confirm its upstream commit and package hashes. Use
   `--inventory-skill` to save a pending inventory for that source. [Review method](skill-improvement-method.md)
2. Resolve a source mismatch by restoring the pinned mirror or synchronizing
   an intentional catalog update. Rerun the same inventory and then use
   `--check` to verify its normalized records and evidence. [Catalog rebuild instructions](development.md#catalog-rebuild-requires-upstream-checkouts)
3. Use a fresh scratch directory to replay checks for edited resources, extra or
   missing files, inconsistent guide hashes, and executable-mode drift. Keep
   exact source and mirror identities with any review written to the ledger.
   [CLI reproducer](../artifacts/research/2026-12-02/ledger-inventory-source/reproduce.py)

#### Shared project instructions in Claude Code

The OpenDirectory instruction-generator review now covers all five pinned
resources. The maintained guide accounts for Claude Code's default `AGENTS.md`
fallback in supported versions and preserves the shared instructions when an
authorized `CLAUDE.md` is added. Its pinned WordPiece count fell from 507 to 466.
The offline fixture resolved three documented file layouts, ran the exact Node
test declared by the project, and caught an incorrect relative import.
[Earlier source review](research-claude-md-generator.md) · [Exact controls](../artifacts/research/2026-12-02/claude-md-shared-instructions/controls.json)

1. Check the installed Claude Code version, effective Project instructions
   setting, and applicable files in the requested directory and its ancestors.
   Reuse applicable shared rules and verify import paths from the file that
   declares them. [Claude Code memory](https://code.claude.com/docs/en/memory#agents-md)
2. Verify commands against the target repository's manifests. Replay the
   path fixture from a fresh directory, then qualify actual instruction
   loading and independently evaluated edits in an approved client session.
   [Offline reproducer](../artifacts/research/2026-12-02/claude-md-shared-instructions/reproduce.py)

#### Event Hubs TypeScript follow-through

The four pinned source resources and their current publisher counterparts have recorded dispositions. Two original callbacks stored a checkpoint beyond an earlier failed event. A third stored one partition's offset under another partition on an empty callback. The maintained callback left progress unchanged on failure and saved it after a complete retry. Seven local controls passed with the locked SDK on Linux Node 24 and 26. The compact maintained entrypoint now uses 397 pinned-tokenizer tokens, down from 509. [Source review](../artifacts/research/2026-12-02/azure-eventhubs-references/review.json) · [Native results](../artifacts/research/2026-12-02/azure-eventhubs-references/linux-result.json)

1. Reproduce the seven cases with the bundled npm CLI and the frozen package lock. The runner compiles the original reference bodies against the SDK, exercises its in-memory checkpoint store, and records the logs and exact inputs in a new output directory.
2. Qualify deployment recovery separately with the deployed checkpoint store. Exercise an early failure, an empty callback on a second partition, ownership transfer, and a restart from the committed offset. Verify that a later checkpoint follows durable handling of the failed event.
3. Use a separate producer control for rollover and oversized events. Cover the false return from `tryAdd` before sending so successful sends account for every accepted event.

```sh
python artifacts/research/2026-12-02/azure-eventhubs-references/reproduce.py \
  --node /path/to/node --npm-cli /path/to/npm-cli.js --output /new/output-directory
```

#### Cosmos DB Python helper

The pinned upstream helper stopped at a syntax error. A syntax-only correction still dropped the requested TTL from the released SDK's container request and wrote progress text into JSON stdout. The maintained CLI uses `default_ttl`, reads the SDK's returned settings, and reports mismatched partition paths and TTL. Its separate inspection path reads the container and emits the same JSON format. [Native controls](../artifacts/research/2026-12-02/azure-cosmos-container-review/controls.json) · [SDK create-if-missing contract](https://github.com/Azure/azure-sdk-for-python/blob/3e96bca6d065ea66e222114078d57a62b129e83b/sdk/cosmos/azure-cosmos/azure/cosmos/database.py#L613)

Eight controls used `azure-cosmos` 4.17.1 and `azure-core` 1.41.0 with a local transport. They checked serialized TTL, partition keys, throughput and indexing, existing-container reads, early validation, and response errors. The portable package retains Microsoft's original instruction and helper bytes and MIT notice. The focused container instructions use 438 pinned WordPiece tokens. The full 2,074-token upstream guide provides broader SDK context in provenance. [Maintained instructions](../included/improved/skills/azure-cosmos-container/SKILL.md) · [Source notice](../included/improved/skills/azure-cosmos-container/NOTICE.md)

1. Run the SDK control with both listed wheels and an isolated Python environment containing `requests` and `typing-extensions`. Compare the request payloads and exact JSON response. The control checks the wheel digests and closes its fixture transport. [Control runner](../artifacts/research/2026-12-02/azure-cosmos-container-review/reproduce.py)
2. Verify normal install and discovery for the maintained package and its references. For authorized service qualification, use an existing test account and verify observed database and container settings, resource ownership, retry behavior, and cleanup. [Skill improvement method](skill-improvement-method.md) · [SDK release](https://github.com/Azure/azure-sdk-for-python/releases/tag/azure-cosmos_4.17.1)
3. Keep the local component evidence separate from client activation and paired effectiveness results. Record the publisher source revision and confirm that the candidate works on a task independent of this fixture. [Trial protocol](agent-trial-protocol.md)

```bash
python3 artifacts/research/2026-12-02/azure-cosmos-container-review/reproduce.py \
  --cosmos-wheel /path/to/azure_cosmos-4.17.1-py3-none-any.whl \
  --core-wheel /path/to/azure_core-1.41.0-py3-none-any.whl
```

### P7 dependency and workflow maintenance

1. Resolve the exact official release, platform artifacts, and verify all expected hashes. Preserve unrelated pins. Run the shared-pin test in a locked environment, then verify the audit, reporting, runtime, and bootstrap graph in the platform where each applies. [Dependency procedure](development.md)
2. Retain exact installed versions and source identities in any future canary artifact. The scheduled floating graph and the locked push matrix have distinct evidence. The prior full floating matrix observed Hypothesis 6.170.26. The currently installed pinned graph uses 6.170.27. [Dependency alignment](../artifacts/research/2026-12-01/dependency-lock-alignment/review.json)
3. Use the uv 0.13.12 release evidence for the next platform controls. The verified Linux binary installed the development, runtime, and report graphs on CPython 3.12. Complete native Windows and CocoIndex profile verification before changing the shared 0.13.9 pin. [Bootstrap manifest](../toolchains/bootstrap/manifest.json) · [Provider setup](../toolchains/cocoindex-code/README.md) · [Report and uv evidence](../artifacts/research/2026-12-02/portable-report-lock/review.json)
4. Keep the existing runtime setup and archive controls bound to their exact scripts and task inputs. Use the static workflow map to trace a job's triggers, artifacts, and cross-workflow contracts when the implementation changes. [Workflow map](../tools/report_workflow_contracts.py)
5. Seed the reporting lock at Python 3.11.18 to retain compatible NumPy and contourpy versions and the conditional `typing-extensions` dependency. The repaired graph passed `uv pip check`, JSON Schema validation, and an identical PNG control on Python 3.11.18 and 3.12.14. The Windows 3.14.10 resolver selected the same 67 combined packages as the previous lock. [Lock commands](development.md) · [Native controls](../artifacts/research/2026-12-02/portable-report-lock/report-controls.json)

### Whole-repository code and architecture review

The `04a9dfa9` inventory found 23,344 tracked blobs and 3,756,485 text lines. It found 1,982 recognized source and build files with 532,888 lines. Each review record identifies the exact file revision and ranges read, including runnable examples in Markdown. [Census baseline](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/04a9dfa975b05756c1b292ea3a7422a1db5fd16f)

The reporting review covers the lock verifier, the publisher cohort reporter, and their tests. The cohort CLI now rejects a negative attempt count and a malformed configuration digest. Its valid default JSON reproduces the recorded cohort report byte for byte. The complete file census was reproduced with an independent implementation. [Lock review](../artifacts/research/2026-12-02/portable-report-lock/review.json) · [Cohort review](../artifacts/research/2026-12-02/publisher-report-review/review.json)

At `04a9dfa9`, indexed review ranges matched 84 files and 17,085 lines, including 81 complete files. Add exact ranges as each file is read and verified. [Review range method](../artifacts/research/2026-12-02/catalog-review-boundaries/controls.json)

Use `--reviewed` to count the union of the recorded ranges whose file hashes match the selected commit. The count verifies the indexed review records against their exact artifact hashes. [Coverage controls](../artifacts/research/2026-12-02/catalog-review-boundaries/controls.json)

```bash
python artifacts/research/2026-12-02/publisher-report-review/census.py \
  --revision 04a9dfa975b05756c1b292ea3a7422a1db5fd16f --reviewed
```

```bash
python artifacts/research/2026-12-02/publisher-report-review/census.py \
  --revision 04a9dfa975b05756c1b292ea3a7422a1db5fd16f --files > source-census.json
```

1. Trace the catalog generator through its command, manifest readers, output writer, detached ZIP consumer, and regeneration tests. Check a fresh generated catalog against the committed bytes. Document which consumers depend on fields, ordering, and normalized file hashes before moving code. [Architecture inventory](repository-architecture-review.md)
2. Read the installer, package verifier, native capture, and evaluator by execution path. Exercise a qualified package from outside the checkout, a relocated install path, and one failure at each handoff. Bind the input, output, and producer revision in the review records. [Detached package controls](../artifacts/research/2026-12-01/repository-architecture-review/delivery-controls.json) · [Transfer guide](native-source-topology.md)
3. Use the census and each file's source digest and reviewed line ranges to track coverage. Review runnable Markdown examples and bundled resources through the existing skill ledger. Attach fixes to maintained overlays with their provenance. [Skill review method](skill-improvement-method.md)
4. Use recent primary documentation to test architecture choices. Agent Skills documents progressive loading and paired evaluation with token costs. SWE-bench documents separate build and evaluation logs and a result cache keyed by run and instance. Use these references to check this repository's actual consumer and result identities before changing its interfaces. [Agent Skills specification](https://github.com/agentskills/agentskills/blob/83021e2be457a9b6679148719c1f6074f0ad975e/docs/specification.mdx) · [Agent Skills evaluation guide](https://github.com/agentskills/agentskills/blob/83021e2be457a9b6679148719c1f6074f0ad975e/docs/skill-creation/evaluating-skills.mdx) · [SWE-bench harness](https://github.com/SWE-bench/SWE-bench/blob/02e7a74ffd0b707aab73d203fe87bdc7c76afc8e/README.md)
5. Use the managed Linux crawler for public-page research. Build the pinned wheel from source for a new installation, verify the live isolated browser, and record each document's native digest and relevant scope before citing it. [Linux build evidence](../artifacts/research/2026-12-02/linux-wheel-builder/controls.json) · [Crawl4AI setup](../toolchains/crawl4ai/README.md)
6. Verify each refactor with the normal entry points and representative failure cases. Measure context, runtime, or artifact size where the change makes an efficiency claim. Retain independent task and scoring evidence for model performance claims. [Benchmark protocol](agent-trial-protocol.md)

### Maintained Markdown examples and tool startup

The scoped example audit read 72 Markdown files from 19 maintained packages
and recorded 287 code blocks. Thirty-five recognized maintained snippets parsed
as standalone code. One TypeScript fragment passed when wrapped in the async
caller its guide specifies. The native fixture preserved the returned value,
original error and cancellation reason. The retained provenance diagnostics
need their documented compiler or surrounding example context.
[Example controls](../artifacts/research/2026-12-02/maintained-example-audit/controls.json) · [Pandoc source positions](https://pandoc.org/MANUAL.html#extension-sourcepos) · [Node TypeScript parser](https://nodejs.org/download/release/v26.13.1/docs/api/module.html#modulestriptypescripttypescode-options)

The direct import inventory parsed 45,990 lines across 188 Python tools at
`9198c38f` and found zero eager cycles. The wheel builder now loads provider
dependencies after argument parsing. Nine samples per variant measured median
`--help` startup moving from 101.26 ms to 35.88 ms, median peak resident memory
from 24,436 KiB to 16,192 KiB, and import events from 194 to 103. Help and missing
argument output matched byte for byte. The offline build reproduced the admitted
wheel and all 87 runtime files. [Startup and wheel controls](../artifacts/research/2026-12-02/provider-import-architecture/controls.json)

```bash
python3.14 artifacts/research/2026-12-02/maintained-example-audit/reproduce.py \
  --revision 9198c38f07be94d8845392c0cb4ee995e07b0174 --node /path/to/node
python3 artifacts/research/2026-12-02/provider-import-architecture/inventory.py \
  --revision 9198c38f07be94d8845392c0cb4ee995e07b0174
```

For subsequent reviews, use the code block's source line and its surrounding
instructions before changing the maintained example. Pair a native runtime
control with each proposed behavior fix. For import changes, compare CLI output,
startup samples and the actual operation with the pinned dependencies.
[Skill review method](skill-improvement-method.md) · [Startup sampler](../artifacts/research/2026-12-02/provider-import-architecture/measure_startup.py)

### Mandatory-tool context

The primary policy read fell from 2,447 to 1,093 pinned WordPiece tokens.
It carries the required tool triggers and completion checks. The companion
retains the complete execution, setup, receipt and attribution details. The
reproducer reconstructs the original 10,862 bytes, preserves all 17 prior link
occurrences and verifies both section anchors. The existing policy validator
accepts all 673 catalog entrypoints. [Mandatory tool policy](agent-tools.md) · [Execution reference](agent-tool-reference.md) · [Exact controls](../artifacts/research/2026-12-02/mandatory-tool-context/controls.json)

Start with the primary policy and open the detailed instructions for the tools
the task requires. Reproduce the links and byte-exact transfer with Pandoc,
then run the existing routing and task-receipt checks. [Markdown reproducer](../artifacts/research/2026-12-02/mandatory-tool-context/reproduce.py) · [Agent Skills progressive disclosure](https://agentskills.io/specification#progressive-disclosure)

### Canonical normalization and coverage receipt publication

Direct string operations preserve the catalog's ASCII whitespace contract.
The two implementations matched 335,923 exhaustive strings, five extended
fixtures, and the offline report for all 673 mirrors. In nine alternating
samples per implementation, median bounded ledger lookup time fell from
2.265 to 2.024 seconds with byte-identical output. [Normalization controls](../artifacts/research/2026-12-02/canonical-text-normalization/controls.json)

The coverage collector stages its verified receipt beside the output before
replacing it. A native file-size limit reproduced truncation in the previous
collector. The corrected collector retained the earlier receipt and emitted
identical bytes on a successful write. A relocated linked worktree passed the
producer and collector on Python 3.12 and 3.14 and kept two same-basename
source files distinct. [Coverage controls](../artifacts/research/2026-12-02/coverage-receipt-replacement/controls.json) · [Coverage guide](coverage.md)

1. Compare an exact baseline and candidate normalizer using the exhaustive
   fixture. Run the normal offline source-lock validator and compare the
   complete report before accepting a canonicalization change. [Equivalence replay](../artifacts/research/2026-12-02/canonical-text-normalization/compare-normalization.py)
2. Run the coverage regression through the collector entrypoint. Verify the
   prior receipt and upload-file output after a failed replacement, then
   reproduce the successful receipt from the original reports. [Collector tests](../tests/test_coverage_bundle.py)

### Catalog generation and detached delivery

Two native Git fixtures identified failures at the catalog's generation boundary. Equal 63-character skill names with long source qualifiers created 102-character installation names. The next `--check` rejected its own locks. New names now use a deterministic bounded slug and the existing hashed alias format. The same fixture produced distinct 80-character names and passed replay. The 673 currently locked rows replayed with identical routes. [Catalog controls](../artifacts/research/2026-12-02/catalog-generation-boundaries/controls.json) · [Agent Skills name specification](https://github.com/agentskills/agentskills/blob/83021e2be457a9b6679148719c1f6074f0ad975e/docs/specification.mdx#name-field)

The second fixture failed when the writer switched the collection root to a staging directory. The generator now reads the registered graph from the collection and sends generated files to an explicit output root. Both qualified files matched the registered hashes and the generated catalog passed its next freshness check. [Generator review](../artifacts/research/2026-12-02/catalog-generation-boundaries/review.json)

1. Reproduce the changed paths with the catalog publication, mirror, dependency graph, and package tests. Compare source-lock names, layout, and output signatures between generation and `--check`. Keep recovery controls for a failed replacement, changed target, and missing staged output in the validation set. [Catalog tests](../tests/test_catalog_publication.py) · [Development commands](development.md)
2. Verify detached delivery using a committed catalog revision and an actual skill whose install name exceeds the discovery name limit. The current control reproduced the ZIP byte for byte with the updated code. Its 64-character alias resolved the source entrypoint after extraction into a path with spaces and Unicode. All 68 manifested file digests matched. Exercise the normal verification and extraction commands on each supported platform before qualifying a changed package contract. [Detached controls](../artifacts/research/2026-12-02/catalog-generation-boundaries/controls.json) · [Install guide](installation.md)
3. Use the existing transaction journal to verify the distinction between an interrupted writer and a complete catalog publication. Trace staging, signature checks, replacement, and rollback as one operation before changing recovery behavior. [Publication implementation](../tools/_catalog_publication.py) · [CPython file replacement contract](https://github.com/python/cpython/blob/612dcabd3a85fde09c9887a91b7001681c2fd889/Doc/library/os.rst#L2827)
4. Continue by tracing the native controller's task and source identities through attempt collection, scoring, and report reuse. Keep the prospectively frozen cohort and the independent scoring controls available. Compare the next skill discovery changes against paired prompts and held-out examples. [Trial protocol](agent-trial-protocol.md) · [Agent Skills description evaluation](https://github.com/agentskills/agentskills/blob/83021e2be457a9b6679148719c1f6074f0ad975e/docs/skill-creation/optimizing-descriptions.mdx)

The frontmatter reader now closes on a complete delimiter line. A literal `---` inside a YAML field retains its content and the full Markdown body. The replay matched the existing parse for all 673 committed skill mirrors. [Frontmatter controls](../artifacts/research/2026-12-02/catalog-review-boundaries/controls.json) · [Agent Skills file format](https://github.com/agentskills/agentskills/blob/83021e2be457a9b6679148719c1f6074f0ad975e/docs/specification.mdx)

A scoped publication can now be recovered through the normal CLI by passing the pending journal's exact output paths in order. A native interruption control stopped after the first replacement and recovered both original files. Keep the retained transaction directory for reviewing the operation. [Recovery commands](development.md) · [Recovery controls](../artifacts/research/2026-12-02/catalog-review-boundaries/review.json)

The four measured Crawl4AI Linux dependency wheels require at least 124,792,613 download bytes. Qualifying the full runtime needs storage for the installed graph, the temporary build and capture files, and browser process diagnostics. [Wheel metadata receipts](../artifacts/research/2026-12-02/catalog-generation-boundaries/controls.json)

### Catalog identity and publication recovery

Offline validation now requires one catalog entry for each locked skill whenever the catalog is available. The old validator reported success for an unknown ID with zero mirror checks. The unchanged valid default reproduced its prior JSON and verified 673 mirrors. Strict live validation previously accepted a plain directory that inherited its Git identity from a parent checkout. Collection, lock generation, and live validation now compare the exact staged directory with Git's reported root. A linked Git worktree passed both collection and live validation. [Identity controls](../artifacts/research/2026-12-02/catalog-source-identity/controls.json) · [Git worktree root](https://github.com/git/git/blob/2fc11e33820f1032ad6f253f386717746a8dce97/Documentation/git-rev-parse.adoc#L284)

1. Run the offline source-lock validator from the collection checkout and compare the reported mirror count with the selected lock. Run strict live validation with clean checkouts at the declared roots. Use one linked worktree as the portability control. [Catalog rebuild instructions](development.md#catalog-rebuild-requires-upstream-checkouts)
2. Exercise publication recovery after every durable journal write and output move in the fixture. The 20 Linux process-exit cuts restored the exact original outputs in 18 cases and retained the committed outputs in two. All cases preserved the unrelated file and accepted a second recovery call. Repeat on native Windows before making corresponding platform claims. [Reproducer](../artifacts/research/2026-12-02/catalog-source-identity/reproduce.py) · [SQLite commit phases](https://github.com/sqlite/sqlite/blob/f282fbf5e80cb7242f8f6f2cf3b44072a3eed230/src/pager.c#L6777)
3. Keep the validation layers distinct as delivery code changes. Check unique catalog identities, compare the pinned Git object and normalized mirror digests, and validate the relocated package inventory before enabling a new output mode. [Architecture view](repository-architecture-review.md) · [Detached installation](installation.md)

```bash
python3 artifacts/research/2026-12-02/catalog-source-identity/reproduce.py --output /existing/scratch/catalog-recovery.json
```

### Category discovery and token use

The 15 category pages now contain 251,842 tokens under the pinned WordPiece tokenizer, down from 498,321. A CommonMark parse verified all 673 headings and 673 links for each of the guide, agent-ready instruction, source mirror, and pinned source routes. Across 696 generated Markdown files, the other 681 matched byte for byte. The 673 detailed guides retain 2,192 improvement notes and 2,692 scenario assignments. [Measurement and replay controls](../artifacts/research/2026-12-02/compact-category-discovery/controls.json) · [Agent Skills progressive disclosure](https://github.com/agentskills/agentskills/blob/83021e2be457a9b6679148719c1f6074f0ad975e/docs/specification.mdx#L204)

1. Reproduce the category comparison from the published baseline and the candidate commit. Use the qualified CocoIndex runtime and its `tokenizer.json`. The command verifies the exact tokenizer bytes and compares category headings and guide destinations before it counts tokens. [Linux provider setup](../toolchains/cocoindex-code/linux.md) · [Reproducer](../artifacts/research/2026-12-02/compact-category-discovery/reproduce.py)
2. Review one complete discovery-to-install path before further compression. Read the selected category entry, click through the detailed guide and the agent-ready entrypoint, and verify the source and resources in the detached package. Confirm that the Markdown link report accounts for every generated local route. [Install guide](installation.md) · [Link report](local-markdown-link-failures.md)
3. Evaluate descriptions separately using prospective prompts and held-out examples. Record activated skill identity, objective task outcomes, and measured model token use for each tested client. The corpus measurement above uses a fixed WordPiece tokenizer. [Description evaluation](https://github.com/agentskills/agentskills/blob/83021e2be457a9b6679148719c1f6074f0ad975e/docs/skill-creation/optimizing-descriptions.mdx) · [Evaluation protocol](agent-trial-protocol.md)

```bash
/path/to/qualified/python artifacts/research/2026-12-02/compact-category-discovery/reproduce.py \
  --before 8b7d93a655ed0616c244defb29dd2abecf08a03d --after HEAD --tokenizer /path/to/tokenizer.json
```

### Detached package export and installation

The exporter now groups Git blob reads with an 8 MiB payload limit per group and one 60-second Git time budget for a snapshot. A large individual file can occupy a group on its own. On a native 64 MiB fixture, peak traced Python allocations fell from about 128 MiB to 17 MiB. All 64 file bytes, modes, object IDs, and stream order matched. A retained 68-file ZIP and its 73-file Linux CPU variant reproduced byte for byte and verified after relocation to paths with spaces and Unicode. [Allocation and archive controls](../artifacts/research/2026-12-02/detached-package-boundaries/controls.json) · [Git batch read contract](https://github.com/git/git/blob/2fc11e33820f1032ad6f253f386717746a8dce97/Documentation/git-cat-file.adoc#L109)

When a POSIX installation rename fails and the reserved directory contains a newly written file, the CLI reports the rename failure and the cleanup error. The fixture preserved the newly written file and removed the separate staging directory. [Installation diagnostics](../artifacts/research/2026-12-02/detached-package-boundaries/controls.json) · [CPython exception notes](https://github.com/python/cpython/blob/8aa5d657e4d3f1a4cca5ff6c976e2e868e0a9056/Objects/exceptions.c#L290)

Three managed guides now link to the exact collection revision for citations outside the package. The detached control parsed 11 managed Markdown files in each variant. Both prototypes resolved every local link and verified all ten citation targets. [Managed route controls](../artifacts/research/2026-12-02/detached-package-boundaries/controls.json) · [Permanent file links](https://github.com/github/docs/blob/2bbf57a64839909eac94b7c759e27576b81dd1f3/content/repositories/working-with-files/using-files/getting-permanent-links-to-files.md#L32)

1. Run the native snapshot measurement with Python 3.11 or later and Git. The probe creates a small Git object store and verifies a single stream digest across the 64 logical files. Keep the two allocation observations and their exact baseline. [Reproducer](../artifacts/research/2026-12-02/detached-package-boundaries/reproduce.py)
2. Export a selected locked skill, verify the ZIP, and extract to a fresh directory. Repeat with `--linux-cocoindex`. Use Pandoc to parse the archive's managed Markdown and verify exact pinned file targets against a checkout with the cited commit available. [Install guide](installation.md) · [Route checker](../artifacts/research/2026-12-02/detached-package-boundaries/reproduce.py)
3. For maintained delivery, compare the committed package inventory and normalized hashes before admitting a package to a detached export. Bind discovery, original source, notice, and helper resources in the same manifest, then exercise the installed package in a supported client. [Overlay inventory CLI](../tools/validate_improved_skills.py) · [Distribution evidence](../artifacts/research/2026-12-01/release-distribution-scope/distribution-inventory.json)
4. If the owner selects a Python distribution, define its importable modules and notices, inspect the wheel and source distribution, and verify a local install against the declared entry points and RECORD. The current build configuration matches the one from the metadata-only wheel control. [PyPA wheel specification](https://github.com/python/packaging.python.org/blob/5a968d27591a17eee361fcdab707d6532ee69276/source/specifications/binary-distribution-format.rst#L234) · [PyPA license metadata](https://github.com/python/packaging.python.org/blob/01ea1c45a17c1f2edd9ced0f04e14dab677f4cfb/source/guides/writing-pyproject-toml.rst#L332)

```bash
python3 artifacts/research/2026-12-02/detached-package-boundaries/reproduce.py memory \
  --baseline e4244c704a1a7869b90b62bbc78bd9d32dbf4fff --scratch /existing/scratch
python3 artifacts/research/2026-12-02/detached-package-boundaries/reproduce.py links /path/to/skills.zip
```

### Locked release build and source archive

The manual Release workflow provisions the validated development lock with
CPython 3.14.10 and the repository's pinned uv. Artifact assembly uses that
environment offline. Setuptools determines the package contents. The normalizer
uses the commit timestamp for the source archive and preserves member paths,
contents and modes. The native controls reproduced both artifacts twice and
rebuilt an identical wheel from the normalized source archive.
[Native release build controls](../artifacts/research/2026-12-02/locked-release-build/controls.json) · [PyPA source distribution format](https://packaging.python.org/en/latest/specifications/source-distribution-format/) · [uv build contract](https://docs.astral.sh/uv/concepts/projects/build/)

The normalizer sorts retained POSIX PAX metadata fields before serialization.
The native control used opposite field orders and a long UTF-8 path. Both
inputs now produce the same archive, and a second normalization preserves
its bytes. Two network-disabled builds at `04a9dfa9` reproduced both artifacts
and rebuilt an identical wheel from the sdist. The candidate kept that
standard sdist byte-identical. The sdist carried 227 regular files and the
wheel contained four metadata members. [PAX and build controls](../artifacts/research/2026-12-03/release-archive-pax-order/controls.json) · [Reproducer](../artifacts/research/2026-12-03/release-archive-pax-order/reproduce.py) · [Python PAX format](https://docs.python.org/3.14/library/tarfile.html#supported-tar-formats)

1. Prepare the locked validation environment from a fresh checkout. Use the
   selected commit timestamp and a new output directory when assembling the
   artifacts. Record the lock digest, source archive digest and wheel digest.
   [Locked build commands](../.github/workflows/release.yml) · [Normalizer](../tools/normalize_release_sdist.py)
2. Verify each wheel RECORD member, compare source archive member paths and
   modes, and reconstruct and install the wheel from the source distribution.
   The packaged wheel currently contains project metadata, and the source
   archive omits the operational catalog, skills and tools.
   [Native replay results](../artifacts/research/2026-12-02/locked-release-build/controls.json) · [Setuptools file selection](https://setuptools.pypa.io/en/latest/userguide/miscellaneous.html)
3. Decide the role and contents of each release artifact. For a distribution
   that includes maintained code or upstream skill files, record the applicable
   terms and notices for that exact payload and verify their presence after
   installation. [Distribution inventory](../artifacts/research/2026-12-01/release-distribution-scope/distribution-inventory.json) · [PEP 639](https://peps.python.org/pep-0639/)

### Qualification evidence reads

The qualification validator checks a document's size on the open file before
reading it. It hashes and parses the same review bytes. Artifact and source
checks stream file chunks. Across Python 3.11, 3.12 and 3.14, the 64 MiB retained
artifact checked with under 266 KiB of peak Python allocations. All three
runtimes rejected an oversized document before reading the contents. [Native controls](../artifacts/research/2026-12-03/bounded-qualification-reader/controls.json) · [Reproducer](../artifacts/research/2026-12-03/bounded-qualification-reader/reproduce.py) · [Python binary I/O](https://docs.python.org/3.14/library/io.html#io.BufferedIOBase.read)

Run `python tools/validate_native_qualification_index.py --check --json` from the
checkout to verify current source bindings and retained evidence. For an
allocation comparison, run the reproducer with `PYTHONPATH=tools`, the specific
validator implementation, and an existing scratch directory. Keep historical
reviews at their recorded bytes when refreshing current source bindings.
[Qualification index](../data/native_qualification_index.json)

### Committed overlay admission and code inventory

The committed inventory now verifies the normalized digest of every declared file before reporting its raw hash and Git identity. A native fixture changed one tracked overlay file while retaining its previous manifest and reproduced the earlier silent acceptance. The corrected path rejected the changed file. Inventories for the 30 valid overlays and 170 files matched their previous reports, including 20 files with distinct raw and normalized digests. The same normalizer reproduced the 673-mirror source-lock report byte for byte. [Overlay admission controls](../artifacts/research/2026-12-02/committed-overlay-admission/controls.json) · [Git line-ending behavior](https://github.com/git/git/blob/2fc11e33820f1032ad6f253f386717746a8dce97/Documentation/gitattributes.adoc#L135)

A private Makefile overlay archive carried all ten maintained package files, the Apache-2.0 notice, and the original source. Its discovery entry resolved to the preserved package layout. At a path with spaces and Unicode, GNU Make 4.4.1 and GCC C++ 14.2.0 passed all six controls, including incremental header rebuilds and a linker failure. A second archive matched byte for byte. [Native package control](../artifacts/research/2026-12-02/committed-overlay-admission/controls.json)

Four syntax parsers read 3,843 committed files at `d33a5488`. All collection files and retained provenance in the eligible set parsed. Review of the 18 upstream diagnostics identified 15 render templates, an Alloy example labeled YAML, an intentionally invalid validation fixture, and an unparseable Cosmos DB helper. The five Ansible templates parsed after their named placeholder substitutions. This inventory measures syntax across those file types. Exact line-range counts track the source reviewed in detail. [Classified syntax inventory](../artifacts/research/2026-12-02/committed-overlay-admission/syntax.json)

1. Run the committed inventory for the selected skill. Compare its collection commit, Git modes, normalized digests and raw hashes with the proposed archive. Preserve the path of the original source and the applicable notice. [Overlay inventory CLI](../tools/validate_improved_skills.py) · [Delivery architecture](repository-architecture-review.md)
2. Export maintained skills with `--maintained` and preserve both historical baseline archive controls. Use the ZIP manifest to verify the source revision, original instructions, notice, discovery route, and Git payload. Run supported-client discovery and activation after the native relocation checks. Retain independent evaluation for model outcomes. [Installation](installation.md) · [Maintained delivery evidence](../artifacts/research/2026-12-02/maintained-package-delivery/controls.json) · [Trial protocol](agent-trial-protocol.md)
3. Reproduce the syntax inventory from Git objects and record reviewed template boundaries separately. Use the supported renderer or compiler on the materialized input where available. The maintained Cosmos helper records machine-readable output and the actual container requests for the local SDK control. Real service and authentication behavior require separate qualification. [Syntax inventory script](../artifacts/research/2026-12-02/committed-overlay-admission/syntax_inventory.py) · [Cosmos component review](../artifacts/research/2026-12-02/azure-cosmos-container-review/review.json)

```bash
python3 artifacts/research/2026-12-02/committed-overlay-admission/syntax_inventory.py --revision d33a5488369b65095f607c44e45a1d86e2075e42 > syntax-inventory.json
```

### Maintained ZIP and client qualification

The three-skill archive passed the public export, verify, and extract commands.
The installed Makefile package passed six native GCC and GNU Make controls.
The installed Cosmos helper passed eight local SDK controls and matched all
17 recorded requests. All 15 maintained and discovery links in the sample
resolved after relocation. Reversing the selection order reproduced the
same ZIP. Coding Standards retained its earlier recorded source revision
and license notice. [Native delivery replay](../artifacts/research/2026-12-02/maintained-package-delivery/reproduce.py) · [Exact results](../artifacts/research/2026-12-02/maintained-package-delivery/controls.json)

1. Reproduce both schema 1 archives and the schema 2 sample at an exact collection commit. Compare each archive digest, original source, notice, and raw file inventory. Run the extracted Makefile and Cosmos controls with the recorded tool versions and wheels. [Native delivery replay](../artifacts/research/2026-12-02/maintained-package-delivery/reproduce.py)
2. Verify that a supported client's discovery lists each intended maintained skill once and opens the declared entrypoint. Confirm that package-relative resources and the mandatory agent policy open from a fresh installation. Save the client version, archive digest, selected IDs, and activation result. Checkout research citations use the collection commit recorded in the manifest. [Installation](installation.md)
3. Exercise the same source and license binding on Windows and fresh Linux installations. Record package contract failures per skill and rerun the serial repository checks after repairs. Keep broader license decisions and model comparisons in their respective work orders. [Development plan](../data/development_plan.json) · [Qualification index](../data/native_qualification_index.json)

The published schema 1 and schema 2 archives each exposed three selected skills
and three required tools to Codex 0.173.0. The stable binary ran with a private
profile and disabled network access. The three baseline discovery files
measured 1,545 WordPieces. The maintained discovery files measured 505 with
the same pinned tokenizer, and link to 1,995 WordPieces of maintained
instructions for use on demand. These counts describe the files delivered
to the client. [Native discovery and context evidence](../artifacts/research/2026-12-02/stable-client-discovery/controls.json)

To replay discovery on Linux x86_64, supply the recorded official release
archive to the reproduction command. Bubblewrap provides the private,
network-disabled client. Compare the selected entries, paths, and archive
digests with the evidence for the collection commit being tested. The
supported-client inventory and subsequent model comparisons use separate
receipts. [Reproduction command](../artifacts/research/2026-12-02/stable-client-discovery/reproduce.py) · [Codex app-server protocol](https://learn.chatgpt.com/docs/app-server)

### Linux Crawl4AI component qualification

The shared lock installed the same 96 runtime packages on Linux and added
its existing pip pin. The Linux admission binds the prepared wheel, the
derived lock, the Playwright registry, and all 289 headless Chromium and
FFmpeg files. Streamed verification reproduced every file digest and reduced
peak Python allocation in the inventory from 216,269,582 bytes to 360,223.
The verifier keeps browser inventory separate from the shared source preparer
and reuses the already qualified CocoIndex setup identity.
The installed profile passed six native result serialization controls and a
public documentation replay. [Component results](../artifacts/research/2026-12-02/linux-crawler-admission/controls.json) · [Linux profile](../toolchains/crawl4ai/linux.json)

The public sources cover Agent Skills discovery and progressive disclosure,
Git snapshot records, Python archive semantics, wheel installation, and the
local Codex protocol. The offline client exercised the release's generated
schema with its actual local server. The wheel format and Python zipapp have
separate installation and execution contracts from the skill archives.
[Research receipts](../artifacts/research/2026-12-02/linux-crawler-admission/controls.json) · [Agent Skills specification](https://agentskills.io/specification) · [Wheel format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/) · [Python zipapp](https://docs.python.org/3/library/zipapp.html)

1. Use the same hash-pinned upstream source, build dependencies, and
   public runtime lock for the Linux installer. Admit the Linux wheel with the
   platform pin and verify the assembled interpreter in isolated mode.
   [Wheel admission](../tools/verify_crawl4ai_wheel.py) · [Linux verification replay](../artifacts/research/2026-12-02/linux-crawler-admission/reproduce.py)
2. Verify each installed browser file, driver registry, and executable mode.
   Use a new private profile for public capture and preserve the failed and
   successful receipts. Review the returned document and its native result
   before adding the capture to release evidence. [Profile verifier](../tools/crawl4ai_runtime.py) · [Capture command](../tools/crawl4ai_capture.py)
3. Use managed setup with the qualified Linux wheel. The installer serializes
   operations, validates the installed files and live browser, and replaces
   the active pointer after the setup inputs still match. When relocation
   invalidates a virtual environment, a new generation replaces the active
   profile once it passes those checks. Failed retries preserve the previous
   pointer and its diagnostics. [Managed installer](../tools/setup_crawl4ai_linux.py) · [Native setup replay](../artifacts/research/2026-12-02/linux-crawler-setup/reproduce.py)
4. Reproduce the Linux wheel from the pinned source in two separate stages.
   Provision the complete build environment from the hashed lock and use the
   recorded source timestamp. Compare both wheel digests and the installed
   profile's admitted wheel. On a fresh supported Linux machine, repeat setup
   and confirm the native launch and capture with the documented browser
   prerequisites. [Wheel builder](../tools/build_crawl4ai_wheel_linux.py) · [Runtime work order](../data/development_plan.json)

### Linux CocoIndex setup and daemon diagnostics

The official uv 0.13.12 Linux binary built a new CocoIndex profile from the
cached inputs with networking disabled. At a path with spaces and a non-ASCII
character, setup, verification and reuse passed. The two profiles had identical
version inventories for all 74 distributions and the same tokenizer digest.
The new profile indexed three repository files and returned four source matches.
[Native setup controls](../artifacts/research/2026-12-02/uv-01312-cocoindex/controls.json) · [Astral uv release](https://github.com/astral-sh/uv/releases/tag/0.13.12)

A forced daemon exit during startup previously surfaced a cleanup error. The
native receipt now records the original startup failure first and attaches the
cleanup detail. The successful offline search repeated all four source locations.
[Daemon controls](../artifacts/research/2026-12-02/uv-01312-cocoindex/controls.json) · [Exception notes](https://docs.python.org/3.14/builtins/exceptions.html#BaseException.add_note) · [Context manager exception behavior](https://docs.python.org/3/library/contextlib.html#contextlib.contextmanager)

1. Prepare the uv 0.13.12 candidate bootstrap in an isolated Windows x64 copy.
   Match the publisher archive and executable digests, then run `dev.ps1 doctor`,
   `dev.ps1 cocoindex check`, and `dev.ps1 crawl4ai check` through the existing
   fresh setup and reuse controls. [Windows bootstrap](../toolchains/bootstrap/README.md)
2. Compare the resulting tool and provider receipts with the Linux and Windows
   lock evidence. Once native Windows qualification passes, update the shared uv
   manifest and version file together and run the existing validation lanes.
   The current shared pin is uv 0.13.9. [Bootstrap manifest](../toolchains/bootstrap/manifest.json) · [Work order](../data/development_plan.json)

### Native attempt evidence and cleanup

The source review followed native plan admission, collection and grading, and the model-free readiness command. The controller allocates a new attempt directory and hashes the frozen plan and execution sources. The grader rereads the baseline capture and verifies it against the task. Record future retries in new attempt directories so each result retains its exact inputs. [Native controller](native-benchmark-controller.md) · [Controller review](../artifacts/research/2026-12-02/native-attempt-cleanup-review/review.json)

A synthetic grading failure followed by a cleanup `OSError` previously left the controller without a terminal result. The corrected path preserves the grading stage and primary error, records the cleanup error separately, and writes matching `attempt.json` and `result.json` with the collection digest and a null score. Existing controls cover cancellation and cleanup failure after grading completed. [Failure control](../artifacts/research/2026-12-02/native-attempt-cleanup-review/controls.json) · [CPython ExitStack documentation](https://github.com/python/cpython/blob/9e65465260d3e3525d594e4b38096451e1f2c852/Doc/library/contextlib.rst#L514)

1. Re-run the scoped native boundary controls with a plan and receipt bound to the changed controller bytes before scheduling a signed-in attempt. Keep the existing plan and qualification receipts available as historical evidence. [Native evidence requirements](native-benchmark-controller.md) · [Qualification index](../data/native_qualification_index.json)
2. Read the grader and transfer implementation by execution stage. Verify that reconstruction, evaluator invocations, and scoring receipts refer to the same frozen task and sealed submission. Reproduce failure and retry behavior with controlled inputs. [Grader](../tools/grade_swe_skills_submission.py) · [Transfer](../tools/transfer_benchmark_submission.py) · [SWE-bench result reuse](https://github.com/SWE-bench/SWE-bench/blob/02e7a74ffd0b707aab73d203fe87bdc7c76afc8e/swebench/harness/run_evaluation.py#L254)

### Native receipts and isolated output paths

The receipt writer retains the previous bytes when a write or replacement fails. It removes its interrupted staging file, so a later write can retry. An already existing staging file retains its exclusive claim. The grader rejects a destination inside either capture receipt directory or either identified content tree. Admission rejects an attempt destination inside the known baseline capture, source tree, or runtime roots before writing any plan or input files. [Receipt and path controls](../artifacts/research/2026-12-02/native-receipt-write-review/controls.json) · [Native controller instructions](native-benchmark-controller.md)

1. Exercise both entry points with a fresh output directory and keep the output paths separate from their admitted inputs. When the trial fails admission before creating its directory, retain the command JSON. Inspect existing attempt and grading receipts using the exact plan, task and archived implementation digests. [Grader and controller steps](native-benchmark-controller.md)
2. Measure the payload bytes and minimum TAR overhead before building the grader packet. The sender and receiver share the 64 MiB limit, and the sender checks the final archive size after PAX headers and padding. In the over-budget control, peak additional Python allocation fell from 66.9 MiB to 968 bytes. A three-file accepted packet with long and Unicode names reproduced byte for byte. [Packet controls](../artifacts/research/2026-12-02/native-packet-budget-review/controls.json) · [CPython TAR implementation](https://github.com/python/cpython/blob/8aa5d657e4d3f1a4cca5ff6c976e2e868e0a9056/Lib/tarfile.py#L2172)
3. Use a prospective native scope for larger workloads and roundtrip the selected source trees before changing the transfer limit. Verify evaluator contracts and source identity after reconstruction. Maintain explicit file-range coverage as the code review moves from the native controller to the remaining publication and skill-processing paths. [Transfer guide](native-source-topology.md) · [Grader evidence review](../artifacts/research/2026-12-02/native-packet-budget-review/review.json)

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
