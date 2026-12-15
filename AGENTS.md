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

## Mandatory agent tools

Caveman, CocoIndex Code and Crawl4AI are mandatory for development, including
from generated skills. Read the three local skills in
[Mandatory agent tools](docs/agent-tools.md). Apply Caveman on every task. Use
current-source semantic retrieval with CocoIndex Code before broad navigation
and Crawl4AI for web pages. Retain actual source-bound receipts. Diagnose and
restore failed tools before dependent work while continuing independent work.

Validate the classified receipt before completion with
`python tools/validate_agent_tool_policy.py --execution-receipt <receipt> --json`.
Use `--check` to verify catalog routing for publication and CI.

## Communication and execution efficiency

Use repository tools quietly. Report results, decisions and material failures
concisely, preserving precise identifiers, uncertainty and needed context. Bound
queries and output, verify targeted source spans and reuse applicable evidence.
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
behavior. Preserve unrelated apps, services, caches, global configuration and
the supported OS. See the [development guide](docs/development.md) for setup,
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
to inspect a small set of matches. Use exact lookup for IDs and concise keywords.
Use `find --task` with a short, non-sensitive task description for ranked suggestions.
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
Requalify affected components when runtime, source or evidence changes.

## Benchmark subjects

Use one development worker and run local pytest with `-n 0`. Do not delegate
development, research, review or verification to other AI agents. The owner
authorizes serial isolated test subjects under the
[benchmark-subject policy](docs/benchmark-subject-policy.md). Only declared
experimental conditions may omit collection tools or instructions. The controller
retains mandatory tools.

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

For OpenAI model runs in this goal, use the official signed-in harness or app. Keep
personal profiles, credentials and development history out of test contexts.
OpenAI inference via API keys or direct API calls is prohibited.

## Verification and publication

Run focused checks while editing and applicable
[pre-publication gates](CONTRIBUTING.md#quality-gates-must-pass-before-push) on each
frozen batch. Bind evidence to tested source bytes and compiled inputs. Use
`.gitattributes` line endings, preserve native evidence bytes, and verify published
blobs and hosted results. Keep credentials and provider-shaped examples out of
tracked files and shared evidence.

Use `main` for agent development and dependency maintenance. Publish cohesive
batches to `main` via the authenticated official GitHub connector, the sole writer
for AI commits and repository mutations. Let GitHub assign contributor identities.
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
