# Can Muse use an installed skill while repairing code?

This development study compares Muse with no skills against the same Muse
offered two installed guides. A task stays in its assigned condition even
if the model ignores both guides. The primary outcome is the share of
issues resolved by the publisher, including preservation of passing tests.

We reuse the [PHP-CS-Fixer development cohort](muse-transfer.md) to check
the measurement process on known environments. The [original allocation](../benchmarks/agent-effectiveness/development/muse-repair-v3/plans.json)
determines eligibility and order. Six issues remain on hold. Each of the
other four has a [frozen plan](../benchmarks/agent-effectiveness/development/muse-installed/plans.json).
They contribute **zero** new confirmation tasks. Do not pool this replay
with the prior study. The input, edit process and intervention changed.

## What differs between conditions

Both conditions get one navigation, one draft and one review request
per issue. Each request is a fresh single message under the same Muse
profile, reasoning setting and output limit. The benchmark controller
provides read-only views. The model has no shell, host skills, development
conversation, network, tests, reference solution or grader feedback.

1. **Navigate.** Both conditions see the original issue and the same
   production code preview. Each may request six source lookups. The
   collection condition also sees two names and descriptions from the
   installed entrypoints. One optional `GUIDE name` line can select a
   guide without spending a lookup. Missing, invalid and multiple
   selections load nothing. The comparison measures this small menu.
   It leaves full-library search and independent file navigation untested.
2. **Draft.** Each condition receives the issue, excerpts built from its
   own lookups and identical editing rules. A valid selection adds the
   exact installed wrapper and its linked guide. The controller resolves
   the link. Delivery does not prove that the model followed the advice.
3. **Review.** Each condition sees its own draft and the same mechanical
   feedback mechanism. First check whether the replacements apply to
   the unchanged, visible source. For applicable drafts, look up the first
   eight distinct names after PHP member access, static access or `new`
   in added lines. Show at most two matching declaration lines per name
   from the original production tree. Exact spelling can miss dynamic or
   inherited behavior and match unrelated declarations or comments. The
   lookup is a reading aid. It cannot certify correctness or grant edit
   access to additional files. No draft runs on the host.

Only an exact `KEEP` after trimming whitespace submits the original draft.
Every other review answer replaces it in full, even if worse. Submit only
the final answer. Never pick the better patch, retry a failed generation,
drop a rejection or grade a partial run as complete. Report selections,
rejections, truncation, changed drafts, regressions and paired outcomes
separately. A missing request or invalid environment leaves the comparison
incomplete. One issue accounts for 25 percentage points here.

When comparing regressions, also show the cases from issues where **both**
edits received a native grade. A rejected edit ran no tests. Comparing
total failures across unequal sets can reward a condition for failing to
submit. This subset depends on model behavior and cannot estimate the
effect of offering a guide. Keep every rejection in the primary outcome.

## Reproduce the installation

The package comes from [the revision before this study](https://github.com/strmt7/ai_skills_collection_benchmarked/tree/7f6efd2c9bcbda54fe21c962928f2fbc2c2a6efa).
We selected two existing procedures relevant to reuse and regression
testing. The available operations limit which steps Muse can carry out.
Both guides are self-contained. No new instructions were written for
these issues.

From a checkout containing that revision, use a fresh private directory
outside the checkout. The following PowerShell example uses the active
Python environment.

```powershell
$work = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid()))
$package = Join-Path $work 'skills.zip'
$installed = Join-Path $work 'installed'
@'
from pathlib import Path
import sys
sys.path.insert(0, str(Path("tools").resolve()))
from package_skills import assemble

assemble(
    Path.cwd(),
    "7f6efd2c9bcbda54fe21c962928f2fbc2c2a6efa",
    [
        "affaan-m-everything-claude-code-agents-skills-tdd-workflow-skill-md",
        "zmb-uzh-omero-docker-extended-third-party-ecc-v1-10-0-skills-search-first-skill-md",
    ],
    Path(sys.argv[1]),
    maintained=True,
)
'@ | python -B - $package
if ($LASTEXITCODE) { throw 'Package assembly failed' }
python tools/package_skills.py extract $package --destination $installed
if ($LASTEXITCODE) { throw 'Package extraction failed' }
python tools/package_skills.py verify $package --installed $installed --rebuild
```

The [offline controller](../tools/muse_installed.py) checks the ZIP, the
installation and a rebuild from the recorded revision. It pins the manifest
and rechecks the exact bytes used for each message. It rejects inline,
library and manual-only routes. The two wrappers expose no other guide.
The names, descriptions and procedure content stay out of default requests.

## Replay the evidence privately

Follow the [native replay requirements](muse-transfer.md#replay-privately).
Use `python tools/muse_installed.py --help` for the path arguments. Pin the
published plan list with `--manifest-sha256 e6d667d3dee053bed9e32a1fae5ebb804584866a3eafc332f5c1fbff35151b1b`.
The controller has no model transport. Use the approved on-demand route
for collection. Keep the run and its execution evidence private.

- Run `freeze` for every assigned issue before inference. Match the
  original archive, unchanged run, reference repair and editor control.
  Inspect the plan digests and issue order before the first readiness probe.
- Save native attempts, responses and metadata serially. The first request
  for each condition is frozen at positions 1 and 4. Use `advance` at
  positions 2, 3, 5 and 6. Each step reconstructs and checks the full
  preceding record before writing a new request.
- Run `audit` for every issue. Then run the cross-issue check below.
  Keep the cache counters. These cannot certify erasure of server memory.
- Use `grade` with the reviewed record digest for each issue. Reproduce
  the controls and score the final submissions with the unmodified
  publisher evaluator. Repeat grading on the same captured bytes.
  Resolve any disagreement before reporting results.

### Verify the whole cohort before grading

Use one directory per issue under `$sessions`, named by the full issue ID.
Retain the JSON receipt from each `advance` next to the responses, for
example `002.receipt`. Store the original production archives as
`<issue-id>.tar.gz` under `$archives`. The checks use the same local model
identifier file and pinned dataset as `freeze`. No model runs during replay.

```powershell
python tools/audit_muse_installed.py --sessions $sessions --archives $archives `
  --package $package --installed $installed --model-file $modelFile --parquet $parquet --json
```

The audit reconstructs every request, checks each recorded response against
its input and verifies the preceding record digest for each dependent step.
It rejects incorrect guide delivery, repeated response or session identities,
overlap between issues and changes in profile revision. Use the resulting
record digests for grading. A failed audit leaves the comparison incomplete.

The post-run `edit_checks` distinguish an identical replacement from
source text that exists outside an excerpt or never occurs verbatim in
the file. For a multi-edit rejection only the first editor error is
reported. These details are unavailable during inference. They never
change the submitted edit or the publisher score.

To investigate what ordinary project tests could have reported at review
time, [replay the recorded drafts](../artifacts/research/2026-12-27/draft-feedback/README.md#reproduce).
The separate controller builds prospective requests offline. It cannot
send them or replace the original replies.

See the [development results](../artifacts/research/2026-12-27/muse-installed/README.md)
and [requirements for independent confirmation](benchmark-validity.md).
