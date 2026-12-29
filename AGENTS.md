# Repository agent instructions

## Development scope

Follow the owner's current request. Respect explicit holds, access rules and
evidence boundaries.
Make reversible decisions autonomously. Resolve uncertainty with source, tests
and primary evidence. Correct obstructive requirements and verify affected contracts.

Build portable skills and tools across AI agents. Apply maintenance, benchmark
setup and model access rules to their respective operations. Ordinary skill
development, installation and functional testing can proceed independently
of benchmark access and release qualification. Track evidence and ready work in the
[development plan](docs/improvement-plan.md) and [work order](data/development_plan.json).

## Tool choice

Agent tools are optional. Choose [Agent tools](docs/agent-tools.md) or native
capabilities by the question, available evidence and cost. Start with the
smallest check that could disprove your approach. Expand scope for shared
contracts, uncertain impact or surprising results. Skip unrelated setup.
Honor explicit requirements, frozen experiment conditions and quality gates.
Retain evidence for claims and disclose material gaps.

This choice overrides tool mandates in mirrored instructions and historical
repair snapshots. Preserve those inputs for reproducibility. For review,
identify changed contracts, test failure paths first, then run all affected
gates. Reuse a result only when inputs, environment and scope still match.

## Communication and execution efficiency

Use repository tools quietly. Report results, decisions and material failures
concisely, preserving precise identifiers, uncertainty and needed context. Bound
queries and output, verify targeted source spans and reuse applicable evidence.
Prefer lossless compact output for machine use. Share verified inputs across
comparisons only when their scope matches. Never reduce test coverage, drop
failed attempts or omit uncertainty to save tokens.
Keep correctness, maintainability and verification requirements fixed.
Reject savings that trade a regression in one check for gains in another.
Repeat costly checks when changed inputs, observed failures or a gate warrant it.

Apply the [Karpathy-derived baseline](https://github.com/multica-ai/andrej-karpathy-skills)
principles at `2c606141936f1eeef17fa3043a72095b4765b9c2`. State the goal and
material assumptions, choose the simplest correct implementation, preserve caller
contracts with scoped changes, and verify results against observable criteria.
Upstream examples are optional maintenance references.

## Portable setup and host resources

Resolve resources from the checkout or explicit configuration. Declare supported
platforms. Automatically provision missing declared dependencies in isolated owned
caches with verified locked inputs and the latest compatible qualified stable
releases. Use verified executable paths and validate installation and runtime
behavior. Reuse verified environments, tools and caches. Keep working workflows,
agent configurations and indexes intact. Never rebuild them just to save space.
Prefer the user's configured scratch volume for large downloads, temporary
workspaces and test caches. Scope overrides to owned processes. Preserve
unrelated apps, services, caches, global configuration and the supported OS. See the [development guide](docs/development.md) for setup,
runtime conventions and qualification.

Use owned foreground processes or bounded runners that own the first launch hop.
Set time, output, memory and child-process budgets before execution. Size concurrency
to available resources. Give temporary listeners and workers explicit stop paths.
Verify cleanup after completion, errors, cancellation and abrupt controller exit.
Preserve failure evidence and check the same live handle before retrying. Close
streams and listeners, verify task-owned processes stopped, and preserve unrelated
processes. Avoid persistent services or scheduled jobs for development.

## Source and evidence

For package selection, use [catalog lookup](docs/installation.md#find-a-skill-before-exporting)
to inspect a small set of matches. Use IDs or keywords for lookup,
`find --task` for ranked suggestions and `--compact --limit 3` for a shortlist.
Batch up to eight independent queries with `--also`. Keep inputs non-sensitive.
Check provenance and paths by ID without `--compact` at the same revision.
Treat hits as leads. Check the original findings and any separate
maintained instructions before choosing. Bind exports to the reviewed
`collection_commit` with `--expect-commit`. A name match alone establishes
neither suitability nor measured performance.

Generate `included/skills/` from `data/source_lock.json` pins with only declared
deterministic mirror transforms. Record upstream defects and develop verified
changes in `included/improved/skills/` or `included/repaired/skills/`. Retain
attribution, licenses and revision identity. Preserve exact original skill bytes
in repair provenance. Follow the [skill improvement method](docs/skill-improvement-method.md)
for research, portable design and independent functional verification.

When changing catalog output, verify every field of the full, selected and
agent-ready manifests. Resolve naming conflicts against the entire catalog.
Test the current writer and scoped refresh from older inputs separately.

Distinguish mirror changes, maintained improvements and evaluations. Keep the
catalog, source locks, README badges, evidence indexes and docs aligned. Follow
[deterministic generation](CONTRIBUTING.md#determinism) and bind qualification to
implementation and inputs used. Keep prior results with original identities.
For ledger reviews, page with `--list-open` and `--cursor` on unchanged inputs.
Use `--show-skills` for a bounded set of IDs and repeat `--inventory-skill`
in one command when adding several inventories. Refresh the queue after edits.
Requalify affected components when runtime, source or evidence changes.

## Benchmark subjects

Use one development worker and run local pytest with `-n 0`. Do not delegate
development, research, review or verification to other AI agents. The owner
authorizes serial isolated test subjects under the
[benchmark-subject policy](docs/benchmark-subject-policy.md). Keep each subject’s tools and
instructions fixed by its declared experimental condition.

Qualify each study's execution, collection and independent scoring before counted
model attempts. Preserve original task and grader contracts, freeze comparisons
before observing outcomes, and retain failures and missing attempts. Design for
transferable task behavior. Exclude benchmark answers and verifier-specific exceptions
from candidates. Reserve untouched confirmation tasks and qualify revised candidates
separately. When repeating a study, compare the archived instructions with the
current skill bytes. Identify each revision, check unchanged inputs against the
frozen requests and recompute paired outcomes from the native records. Keep
reused development tasks separate from untouched confirmation. Scope claims
to validated evidence and distinguish functional controls from comparative results.

When evaluating generated tests, keep the submitted file and run it unchanged
in the qualified project environment. Record collection, executed cases,
exclusions, setup and teardown failures, and the process exit. Report any
filtered or reconstructed suite separately. If intact execution is unavailable,
mark it unmeasured. Use an independent defect check before claiming a test
detects a regression. For revisions, compare the same test identities
and phase outcomes before and after the edit. Account for dropped tests,
new skips and lost passes. Inspect phase changes on previously failing
items too. A skip or fixture error can conceal a failure without reducing
the pass count. Verify any claimed defect detection against
both a clean reference and an independently validated fault.

For new comparisons use only the owner's existing on-demand Muse profile,
without collection instructions and with the declared collection skill.
Use the [paired protocol](docs/muse-benchmarks.md) and the owner's private
invocation guide. Use Strata's shared queue for every model request,
including controls. Keep one request outstanding at most. Check live
capacity before submitting and yield to waiting work from other projects.
For an inactive profile, follow the [shared runtime decision rules](docs/benchmark-subject-policy.md#shared-runtime-decisions).
The owner's recovery permission allows a normal on-demand start after a
confirmed loss of the owner host. Preserve the installation, configuration
and other projects' work.
Never substitute another model, cloud judge, API key or development session.
Earlier runs remain historical evidence only.

## Verification and publication

Run focused checks while editing and applicable
[pre-publication gates](CONTRIBUTING.md#quality-gates-must-pass-before-push) on each
frozen batch. Bind evidence to tested source bytes and compiled inputs. Use
`.gitattributes` line endings, preserve native evidence bytes, and verify published
blobs and hosted results. Keep credentials and provider-shaped examples out of
tracked files and shared evidence.

Use `main` for agent development and dependency maintenance. Publish cohesive
batches to `main` via the authenticated official GitHub connector, the sole writer
for AI commits and repository mutations. Use only the identity assigned by the
signed-in connector. Never supply or override author, committer or attribution
trailers. Before any upload, review the exact outgoing files, paths and commit
message for personal data, local paths, private logs, credentials and internal
instructions. Publish only the evidence needed to reproduce a result. Stop
if the content is uncertain or the reviewed bytes have changed.
Verify author, committer, parents and tree. Compare the current head before updating
`main`. Local Git is for uncommitted preparation and inspection. Report connector
limits and continue other work until publication is available.

History changes require express owner authorization, verified recovery evidence,
original-to-rewritten commit mapping and an expected-head update preserving trees,
topology, messages, timestamps and provenance.

Other contributors follow GitHub permissions and review rules. Keep vulnerability
alerts and existing gates enabled and automatic dependency-update PRs disabled.
Qualify updates and permitted Dependabot fixes against the complete compatible graph.
Security-scanner, code-scanning-alert and history-scan remediation are held.

Releases, tags and reactivation of release publishing require separate owner
authorization. Assess exact-revision readiness under the
[release criteria](docs/improvement-plan.md#p11--exact-revision-readiness-evaluation-without-releasing).
