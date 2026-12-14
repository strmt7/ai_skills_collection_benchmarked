# Continue development from GitHub

Start with `strmt7/ai_skills_collection_benchmarked` on `main`. Read
[AGENTS.md](../AGENTS.md), [the active work order](../data/development_plan.json),
and [the implementation plan](improvement-plan.md). The work order points to
current tasks, source-bound evidence, and owner holds. All three files are tracked
so a new task can recover the project state from its checkout.

## Start a cloud task

Choose a Codex Cloud environment that includes this repository and select `main`.
Check the checkout's `HEAD` and working-tree status before editing. Use the
[locked development setup](development.md) for a supported Python environment.
Keep builds, caches, and temporary data in the task workspace or an owned cache.
Bookkeeping in `data/` and qualification records in `artifacts/` travel with Git.

In a prepared Python environment, verify that the checkout can read the current
evidence and agent-tool policy before picking an unheld task:

```sh
git status --short --branch
git rev-parse HEAD
python tools/validate_native_qualification_index.py --check --json
python tools/validate_agent_tool_policy.py --check --json
python tools/manage_improvement_ledger.py --check --json
```

On Linux, use the portable Python and documentation checks in the development
guide. The Linux CPU provider has automatic setup, offline checks and profile
recovery. [Linux CocoIndex guide](../toolchains/cocoindex-code/linux.md)

Qualify the Windows x64 bootstrap, bundled Windows providers, and native
Windows benchmark subjects on a Windows executor. Apply the
[mandatory tool policy](agent-tools.md) in every environment. Before broad code
navigation, verify that the reviewed CocoIndex provider binds to the current
checkout. Use the reviewed isolated Crawl4AI provider for page research. Restore
any missing required provider before its dependent work and continue independent
tasks as the repository rules allow.

## Revision review and work order

At [`148e7e91`](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/148e7e91d9773df0771b32d448fdbda325388c7a),
Git contained 23,882 tracked files. Recorded reviews matched 34,584 of
562,817 recognized source and build lines. Refresh the inventory for your
checkout with `python tools/report_code_review_coverage.py --revision HEAD --review-queue`.
Use `--review-gaps tools --limit 12` instead of `--review-queue` for one
page. Record exact ranges only after inspecting the source and its callers.

Continue in this order where work is independent.

1. Qualify a complete publisher task and its scorer before another interactive
   comparison. Preserve setup failures. Freeze the same repository access, test
   feedback, budgets and analysis for all conditions. The official signed-in
   route needs its own qualification.
2. Review exact gaps on user-facing install, discovery and export paths and their
   implementation. Use the same command for operating instructions and skill
   resources. Record the reviewed lines and their source digests.
   [Review commands](documentation-guide.md#find-unreviewed-source-ranges)
3. Reconcile contents and notices for the clone, detached skill archive and
   Python distribution. Verify client use with clean, relocated dependencies.
   Windows x64 is sufficient for Crawl4AI. Validate Linux core and CocoIndex
   capabilities within their respective support contracts.
4. Publish locally verified batches through the official GitHub connector.
   Record hosted results against the commit they ran on. Complete the end-user
   presentation and release-readiness audit after the benchmark, delivery and
   applicable quality gates pass.

## Current checkpoints

- The [qualification index](../data/native_qualification_index.json) binds
  current sources to evidence and records the SHA-256 of the
  [retained review history](../data/native_qualification_history.json).
  The qualification checker verifies both documents and their source scopes.
  Update the digest with the history whenever a source supersession changes,
  then run `python tools/validate_native_qualification_index.py --check --json`.
- [Portable source locks and catalog recovery](../artifacts/research/2026-11-26/portable-source-lock/review.json)
  include two relocated Git builds and controlled Windows interruption recovery.
- [Detached skill delivery](../artifacts/research/2026-11-26/detached-skill-installation/review.json)
  covers a two-skill installation, native discovery, fresh provider setup, and
  a source-bound search in a separate Git project. Use the
  [package instructions](installation.md#export-and-verify-a-portable-zip) to extend
  qualification to more skills and supported clients.
- The frozen Prometheus source builds offline with the staged Go SDK. The
  original publisher verifier ran all 19 cases on the starting tree, with two
  passes and 17 failures. [Prometheus component evidence](../artifacts/research/2026-11-30/prometheus-publisher-components/review.json)
- The signed-in comparison target is **GPT-6.2 Sol at `max`** across the default,
  Karpathy-derived and collection conditions. Two Qwen3.5 9B studies each graded 16 requests on the
  same four public tasks. In the latest study, 10 of 16 complete files
  compiled. None passed the publisher's unfiltered rule and 15 rebuilt suites
  passed. Intact execution remains unmeasured. Qualify the isolated feedback
  collector on public fixtures before any new trial.
  Verify both with `python tools/validate_testgeneval_guidance.py --check --json`.
  [Test generation and file checks](testgeneval.md) · [Benchmark subject policy](benchmark-subject-policy.md)
- The [SWT-Bench exporter](swt-bench.md) reproduced the full submitted trees
  of both archived SQLFluff controls after native collection and patch replay.
  Qualify a live subject and the complete route to a fresh publisher grade
  before running comparisons. Preserve the test identity in both phases.
  [Fixture controls and replay](../artifacts/research/2026-12-14/swt-bench-sqlfluff-recovered-fixture/REPRODUCE.md)
- Codex 0.177.4 discovered the four declared skills in each detached Windows
  package and 35 enabled user skills in the empty workspace. The maintained
  qualifier now demonstrates that an owned user-scope skill enters a native
  request under the current flags. Disabling the exact path restored the
  baseline request. Qualify a clean Windows discovery and request path with
  the official signed-in client before a counted comparison.
  [Discovery controls](../artifacts/research/2026-12-14/architecture-audit-and-locks/review.json)
  · [User-scope controls](../artifacts/research/2026-12-14/native-user-skill-scope/REPRODUCE.md)

While model access is being qualified, advance the unheld skill reviews in the
[improvement ledger](../data/improvement_ledger.json). Keep mirrors immutable,
record independent evidence for revised skills, and follow the work order.
Publish verified batches to `main` through the official GitHub connector and
keep the release, scanner-remediation, and history holds in `AGENTS.md`.
