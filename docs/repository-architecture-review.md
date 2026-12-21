# Repository architecture and release work

Use the development status and work order for the current review, validation,
package and release evidence. The initial architecture inventory at `c5266460`
recorded 23,186 tracked files, 181 Python tool modules, 46 workflow definitions
and 117 Python entry modules. The static import edges identify callers affected
by changes. [Development status](development-status.md) · [Initial source inventory](../artifacts/research/2026-12-01/repository-architecture-review/repository-structure.json)

## The product boundary

Use a source checkout or a detached ZIP for selected locked skills. Both ZIP
variants carry discovery entrypoints, original sources, and notices. The
maintained variant also carries qualified overlay instructions and provenance.
The December 3 native control verified and relocated 29 maintained packages
and 268 payload files. Two native repairs in that inventory used checkout context.
[Installation](installation.md) · [Portable package controls](../artifacts/research/2026-12-03/portable-package-verification/controls.json)

The sampled wheel contained four distribution metadata entries. The sampled
source distribution omitted the catalog and operational tools. Choose the
intended distribution contents and confirm which source and notice obligations
apply before selecting release attachments.
[Project metadata](../pyproject.toml) · [Delivery controls](../artifacts/research/2026-12-01/repository-architecture-review/delivery-controls.json)

## Trace the exact revision

Start with the readiness task and the committed source review. Use the same
revision for a focused file or directory query and its next page.

```sh
revision=$(git rev-parse HEAD)
python tools/report_development_plan.py --task P11
python tools/validate_native_qualification_index.py --check
python tools/report_code_review_coverage.py --revision "$revision" --reviewed --summary
python tools/report_code_review_coverage.py --revision "$revision" --review-gaps tools --limit 3
```

The work order reports readiness prerequisites. The qualification index binds
review records to source digests and keeps superseded records accessible.
The range report finds lines without matching review evidence and carries
the exact blob ID and digest for each file. Hosted test coverage records the
paths executed by a specific test run. Keep both receipts with the revision.
[Review ranges](documentation-guide.md#find-unreviewed-source-ranges) · [Hosted coverage verification](coverage.md) · [Readiness criteria](improvement-plan.md#p11--exact-revision-readiness-evaluation-without-releasing)

## Contracts to carry forward

| Surface | Current owners and consumers | Design direction |
| --- | --- | --- |
| Original source and discovery | The source lock drives catalog generation and mirror admission. The catalog drives skill discovery and detached export. | Keep one locked source identity. Bind exports to complete admitted file inventories and retain the existing baseline ZIP contract. |
| Maintained overlays | The overlay manifest binds entries to their provenance and normalized package digests. The ledger records research, revisions and evaluations independently. | Use the committed raw bytes and Git modes in maintained ZIPs. Preserve normalized v1 digests and historical source references. |
| Native tools and dependency graphs | The development lock serves the test matrix. The audit, report and bootstrap graphs serve their own consumers. Hosted installers and the developer lock verifier share the uv version file. | Check shared active pins and bind each verification to the project and lock it resolved. Record actual canary versions, revisions, and results. |
| Benchmark execution | The frozen selection binds task identity. Transfer, native execution and independent scoring bind subsequent results. | Admit each task against its filesystem capabilities and ordered publisher evaluators. Keep all scheduled slots visible. A complete publisher score requires every declared stage. |
| Hosted evidence and release | Workflow declarations define triggers and job contracts. Hosted jobs and artifact digests supply the observations used by the work order. | Bind every promoted result to its run attempt, exact head and retained artifact. Keep a live release authorization distinct from source-only preparation. |

The December 1 overlay inventory found 20 differences between raw and normalized
digests across 170 declared files. Both identities matter when an exporter, an installed
client and a reviewer need to agree on the payload. Ownership belongs at the
package boundary, where membership, license, provenance revision and raw bytes
are checked together. The existing normalized hashes keep their v1 meaning.
[Overlay method](skill-improvement-method.md) · [Delivery controls](../artifacts/research/2026-12-01/repository-architecture-review/delivery-controls.json)

## Catalog identity and recovery

The source lock owns the source revision and expected portable hashes. The
catalog supplies the unique mirror route for each locked skill. Git verifies
that a staged source directory is the worktree root before the generator or
validator uses the commit and tree identities. These checks cover separate
entry points with the same checkout-root rule.
[Source identity controls](../artifacts/research/2026-12-02/catalog-source-identity/controls.json) · [Git worktree root](https://github.com/git/git/blob/2fc11e33820f1032ad6f253f386717746a8dce97/Documentation/git-rev-parse.adoc#L284)

Catalog publication moves each output under an exclusive writer guard. The
journal stores the intent before the corresponding rename and records the
published state before it clears the pointer. Recovery uses the observed file
versions to restore the previous outputs or verify the committed outputs. The
Linux control exercised all 20 process-exit boundaries in the fixture.
[Process-exit reproduction](../artifacts/research/2026-12-02/catalog-source-identity/reproduce.py) · [SQLite commit phases](https://github.com/sqlite/sqlite/blob/f282fbf5e80cb7242f8f6f2cf3b44072a3eed230/src/pager.c#L6777)

## Detached package resource and citation boundaries

The baseline ZIP reads committed Git blobs and verifies each file's mode and
identity before publishing the archive. Grouping Git reads bounds the
combined payload held in memory while preserving the original per-file checks,
archive order, and historical bytes. The local 64 MiB control recorded about
128 MiB of peak Python allocations before the change and about 17 MiB after.
[Archive and allocation controls](../artifacts/research/2026-12-02/detached-package-boundaries/controls.json)

The archive carries the files needed for operation and discovery. Release
workflows and historical reviews remain in the collection. Managed guides now
link those citations to commit-pinned files, so they resolve after the package
moves to another directory or machine. Keep each guide's operational links
within the archive. [Route check](../artifacts/research/2026-12-02/detached-package-boundaries/reproduce.py) · [Permanent file links](https://github.com/github/docs/blob/2bbf57a64839909eac94b7c759e27576b81dd1f3/content/repositories/working-with-files/using-files/getting-permanent-links-to-files.md#L32)

PyPA specifies separate project license metadata and distributed notice files.
Wheel installers verify the RECORD inventory during extraction. Keep the ZIP
manifest as its own format and use the Python distribution requirements only
if the owner selects a wheel or source distribution for the release.
[PyPA wheel format](https://github.com/python/packaging.python.org/blob/5a968d27591a17eee361fcdab707d6532ee69276/source/specifications/binary-distribution-format.rst#L234) · [PyPA project metadata](https://github.com/python/packaging.python.org/blob/01ea1c45a17c1f2edd9ced0f04e14dab677f4cfb/source/guides/writing-pyproject-toml.rst#L332)

## Maintained overlay admission

Commit-based inventory reads the same bytes and Git modes that an export
would use. It verifies the recorded normalized digests with the same
normalizer as checkout validation. The raw hashes bind the archive payload.
The normalized hashes bind the package to its maintenance record even where
checkout line endings or whitespace change the raw digest.
[Overlay admission controls](../artifacts/research/2026-12-02/committed-overlay-admission/controls.json) · [Git attributes](https://github.com/git/git/blob/2fc11e33820f1032ad6f253f386717746a8dce97/Documentation/gitattributes.adoc#L135)

Maintained exports keep the package at its committed path and add a compact
discovery entrypoint. The schema 2 manifest binds the collection and source
revisions, discovery and maintained instructions, original provenance, notice,
and file modes and digests. Source history supplies the exact older source
version where an overlay predates the current catalog pin. Schema 1 archives
retain their original layout and reproduce byte for byte.
[Delivery manifest and controls](../artifacts/research/2026-12-02/maintained-package-delivery/controls.json) · [Git tree records](https://github.com/git/git/blob/2fc11e33820f1032ad6f253f386717746a8dce97/Documentation/git-ls-tree.adoc#L118) · [Python ZIP writer](https://github.com/python/cpython/blob/bd3be61c4a12058d7b4f8ac89804d4558ff68ea8/Doc/library/zipfile.rst#L179)

The native three-skill control exercised both the package contract and
relocated helper execution. Supported-client activation and independent
model evaluation retain their own evidence. The archive's collection
revision also identifies checkout-level research citations.
[Installation](installation.md) · [Maintained delivery replay](../artifacts/research/2026-12-02/maintained-package-delivery/reproduce.py)

## The next benchmark boundary

The frozen cohort has 12 tasks and 36 scheduled slots. The retained preflight
records zero common admissions and zero counted attempts. Native handoff
records modes and link targets alongside the committed bytes. The Bats tree
requires 32 executable files and 10 symlinks, and its frozen verifier still
has a positive-control blocker. Prometheus, vector-index tuning and Nx need
both original evaluator stages. Retained build, aggregate, and pytest results
reproduced exactly after the verifier changes. New comparisons still require
native admission evidence for every selected task.
[Publisher cohort](../artifacts/research/2026-11-13/cohort-execution-preflight/matrix.json) · [Native source topology](native-source-topology.md) · [Verifier controls](../artifacts/research/2026-12-04/exact-research-and-evaluator-receipts/verifier-controls.json)

Use the frozen selection as the input to an admission view. For each task,
record the runtime, required filesystem capabilities, expected evaluator order
and independent positive and negative controls. Record blocked and missing
slots explicitly. Use the verified original stage order and preserve the score inputs and
receipts. Extend the transfer and grading schemas after a CPU control preserves
filesystem topology or reproduces the ordered score. Historical readers need
compatible inputs.
[Native controller](native-benchmark-controller.md) · [Execution plan](benchmark-execution-plan.md)

## Context loaded by agents

The installation guide keeps the steps and linked anchors in the first read.
Detailed compatibility guidance is available from the same anchor. The full
installation guide read fell from 6,523 to 1,621 tokens under the pinned
WordPiece tokenizer. The detailed reference retains the moved text and links.
[Installation](installation.md) · [Skill compatibility reference](skill-limitations.md)

Use bounded search output to select source lines. The full verification receipt
remains available at the native path. Start a research queue with three rows
and page when the task needs broader coverage.
[Linux search](../toolchains/cocoindex-code/linux.md) · [Skill improvement method](skill-improvement-method.md)

All 673 generated checkout wrappers use one renderer. An in-memory reduction
preserved their frontmatter, links and verification blocks and saved 62,403
WordPiece tokens when reading the whole wrapper set. Detached exports now reuse
the wrapper text committed with the selected source revision and adapt its links
to the ZIP layout. A retained historical ZIP reproduced byte for byte.
[Detached package implementation](../tools/package_skills.py)

The category pages provide discovery metadata, observed contents and direct
links to the guide, entrypoint and pinned source. Keep workflow steps,
verification and scenario assignments in the detailed guide. The corpus read
fell from 498,321 to 251,842 WordPiece tokens across 15 pages. The replay matched
every guide byte for byte and verified the original heading and destination
for each of the 673 skills.
[Category measurements](../artifacts/research/2026-12-02/compact-category-discovery/controls.json) · [Agent Skills progressive disclosure](https://github.com/agentskills/agentskills/blob/83021e2be457a9b6679148719c1f6074f0ad975e/docs/specification.mdx#L204)

The December 4 handoff comparison measured 25,455 WordPiece tokens before
navigation changes and 7,839 after them. The component guide retains the
procedures. The qualification index links its retained history by SHA-256.
Read the maintained compaction entry before loading its live-job and token
references.
[Handoff measurement](../artifacts/research/2026-12-04/coverage-and-package-read-contracts/handoff-navigation-controls.json) · [Component procedures](development-implementation-guide.md) · [Qualification history](../data/native_qualification_history.json) · [Maintained compaction guide](../included/improved/skills/strategic-compact-resume/SKILL.md)

## Implementation order

Run `python tools/report_development_plan.py --task P11 --blocking` to see
which prerequisites have no remaining dependencies. This view follows the
work order. It cannot grant permissions or verify a result. A task marked
active may still depend on another task. The JSON fields
`available_prerequisites` and `held_prerequisites` distinguish work that
can proceed under the graph from explicit holds. Both exclude the selected
task itself.

### Critical path for the model comparison

| Stage | Implementation boundary | Evidence required to advance |
| --- | --- | --- |
| P1 and P2 | Keep environment discovery in the runner. Freeze task selection and analysis separately from package development. | Replay a clean start for each condition. Record visible instructions, tools, skill inventory, model, budgets and artifact transfer. Reject unexpected skills, missing files and graders that accept a missing deliverable. |
| P4 and P5 | Run the three conditions serially on development tasks. Keep publisher grading outside the agent workspace. | Retain matched outputs, failures, native scores and cost per task. Reproduce the failure mechanism on an independent example before changing a maintained package. Repeat the matched comparison after the change. |
| P3 and P6 | Track research, revision and evaluation separately per source revision. Freeze the final treatment and untouched evaluation set before confirmation. | Confirm eligible packages independently. Account for every catalog entry by P11. Report paired effects against each control, uncertainty, exclusions and costs under the frozen rule. A changed treatment needs fresh confirmation data. |
| P7 through P11 | Build and test the proposed distribution independently of the research checkout. Keep hosted results bound to the published revision. | Verify payload, notices, installation and removal on a clean host. Recheck affected behavior after structural changes. Require every open prerequisite and explicit hold to be resolved before recommending release. |

Keep the evidence types separate. A package smoke test can show that a
local example runs. A grader control can show that a missing deliverable
changes the score. Only a matched model study can estimate the effect of
giving an agent the package.

### Delivery and integration work

1. Use the qualified checkout and portable package scopes to resolve the
   remaining distribution obligations and supported-client checks. Record the
   source revision, notices, and package manifest for each proposed payload.
2. Make task admission explicit before expanding native execution. Reuse the
   independent build and pytest replayers and require the complete publisher
   stage receipts for each score.
3. Keep regular push validation and floating dependency canaries independent.
   Retain the exact dependency graph and coverage artifacts with the revision
   evaluated by each job.
4. Review the next exact source ranges and walk the affected callers. Bind the
   resulting test and review evidence to the current source, and rerun checks
   whose inputs changed. Consolidate where a shared contract and compatible
   callers justify it.
5. Reconcile delivery, research, benchmark and hosted evidence against the
   release criteria. Record the owner's outstanding payload and license decisions
   in the readiness report.

The [development plan](improvement-plan.md#p10--final-complete-refactor-and-end-user-documentation)
and [work order](../data/development_plan.json) retain the acceptance gates,
scope holds and owner release decision. This review records the CPU work that
can advance those gates.
