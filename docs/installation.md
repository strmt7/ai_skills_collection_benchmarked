# Install and use a skill

Browse the catalog before installing tooling. Each entry links to its locked
source, bundled resources and evidence. Check the skill's operating system,
runtime, external service and data requirements against the agent that will
use it. [Catalog](catalog/index.md) · [Selected skills](selected-skills.md) · [Skill limitations](skill-limitations.md)

## Use the collection from a checkout

### Clone on Windows

Enable long paths for this checkout before Git writes its files.

```powershell
git clone --config core.longpaths=true https://github.com/strmt7/ai_skills_collection_benchmarked.git
Set-Location ai_skills_collection_benchmarked
```

[Git for Windows long paths](https://gitforwindows.org/git-cannot-create-a-file-or-directory-with-a-long-path.html)

### Clone on Linux

```sh
git clone https://github.com/strmt7/ai_skills_collection_benchmarked.git
cd ai_skills_collection_benchmarked
```

1. Choose the original source mirror or a documented maintained overlay that
   covers your task. Read its linked license, prerequisites and observations.
   [Source mirrors](../included/skills/README.md)
2. For a client that loads local skills, point its documented discovery
   settings to the selected folder. For a client that reads files, give it
   the selected `SKILL.md` path. [Agent-ready entrypoints](../included/agent-ready/README.md)
3. Keep the checkout and its relative links together so the agent can
   resolve the source, resources, benchmark guide and tool guide.
   [Agent tools](agent-tools.md)

## Find a skill before exporting

### Search by task or by name

Use `--task` to describe the job. This Windows example searches the portable
maintained skills for a way to test a parser.

```powershell
.\dev.ps1 python tools/package_skills.py find --task "Test a parser with generated inputs and round-trip properties" --maintained
```

On Linux, use the [locked environment](development.md#set-up-validation-from-a-fresh-clone)
and replace `.\dev.ps1 python` with `python3`.

Task search reads names, descriptions and `SKILL.md` files at the selected revision
locally. It keeps only the matches needed for your request. It never runs
the instructions, sends them to a model or writes an index to disk.

Use specific phrases such as `connection pool`. Search rewards adjacent
words in the same order, even when they appear only in the instructions.
It ignores most punctuation and common English words when forming pairs.
A match can still miss a constraint or negation. Check the supported
platforms and inputs before you follow a suggestion.

When a result looks unrelated, add `--explain` to see which parts of the
skill matched. This works with `--compact`, `--also` and both variants.

```powershell
.\dev.ps1 python tools/package_skills.py find --maintained --compact --explain --limit 3 --task "Audit spreadsheet formulas and preserve formatting when migrating a report"
```

Check the `overlap` counts for each result. A guide can mention a word
in an example (`instructions_only`) without listing it in its name or
description (`scope`). If important words are missing, try a more specific
phrase or repeat the search without `--maintained` to check the original
catalog. Read the warnings before using a guide. The counts explain word
matches and do not change the ranking.

For a task with several goals, try `--varied` if the first page repeats
one topic. This option keeps the top result and favors different
topics across the next eight positions. It runs before grouping and paging.
Keep the same options when using `--offset`.

```powershell
.\dev.ps1 python tools/package_skills.py find --maintained --varied --limit 3 --task "Review Python concurrency and check that required pytest tests actually ran"
```

The [paired retrieval study](../artifacts/research/2026-12-26/retrieval-tradeoffs/README.md)
found more complete sets of guides with this option. Some requests lost
their only useful match, so check the ordinary results too.

If several sources offer the same instructions, add `--distinct` to see
more alternatives on one page.

```powershell
.\dev.ps1 python tools/package_skills.py find --task "Edit a workbook and preserve formulas" --distinct
```

This groups matching entries by the exact bytes of the selected `SKILL.md`
before pagination. Files that differ only in whitespace stay separate.
With `--explain`, the counts describe the displayed source. Each result
shows the highest-ranked source and lists the other matching IDs in
`same_instruction_ids`. Check their supporting files, licenses and provenance
separately. Use an exact ID lookup to inspect a different source. With this
option, `total` and `--offset` count groups and `matched_entries` counts all
matches. Omit the option for one row per source.

For overlapping testing skills, choose by the decision you need to make.

| What you need to establish | Maintained skill |
| --- | --- |
| What behavior should change, and does the test fail first? | `tdd-workflow-current` |
| Does a rule hold across generated inputs and boundary cases? | `property-testing-current` |
| Would the existing tests catch a deliberate fault? | `mutation-testing-current` |
| Did the required checks pass on the build users actually receive? | `verification-loop-shell-status` |
| Are both sides of an agent comparison graded fairly, including incomplete trials? | `eval-harness-integrity` |
| Does each selected test reach the intended local application before it writes data? | `webapp-testing-current` |
| Does a Playwright check prove the user saw a change? | `e2e-testing-current` |

In the parser example, the maintained search puts property-based testing
first. Omit `--maintained` to search the originals. The same request can
return a different shortlist. If nothing fits, proceed without a skill.
[How we evaluated word pairs](../artifacts/research/2026-12-15/body-pair-ranking/REPRODUCE.md)

For a known ID, installed name or a few keywords, omit `--task`.
The default keyword lookup reads catalog metadata only. Add `--maintained`
to search portable alternatives by both their verified descriptions and
the original metadata. Use `--task` to rank by instruction text as well.

```powershell
.\dev.ps1 python tools/package_skills.py find "property testing"
```

### Shortlist skills with less output

Add `--compact` for one line of JSON. For example, to see the first three
maintained suggestions without printing descriptions of their upstream versions,
run the following command.

```powershell
.\dev.ps1 python tools/package_skills.py find --maintained --compact --limit 3 --task "Check API behavior in the installed version"
```

The page's `variant` determines which `install_name` and `description` you see.
`mirror_risk` always describes the original. Maintained rows include
`performance_status`. Original rows retain any compatibility notes.
Ranking, pagination, grouped IDs and the revision are unchanged. Keyword
matches can still come from original metadata. Look up the selected `id`
without `--compact` to check provenance and paths before exporting. Use the
same `--maintained` setting and verify that the revision still matches.

For several independent searches, repeat `--also` up to seven times. A batch
checks out no files and shares one verified revision. The response has one
`collection_commit` (or `collection_tree`) and a `pages` array in request order.
Each page keeps its own ranking, warnings, total and next offset. All searches
use the same flags. An invalid query fails the batch.

```powershell
.\dev.ps1 python tools/package_skills.py find --maintained --compact --task "Debug event delivery" --also "Check ordered results" --limit 3
```

### Read the results

- Read `description` and `mirror_risk` before choosing. Both describe the
  original skill. Open `agent_ready_path` to inspect its wrapper. Check
  [static findings](skill-risk-findings.md) for missing resources.
- A `maintained` object gives the separate instructions and their installed
  name. A null value means no portable maintained package is listed.
  Run `find --maintained` to browse portable alternatives and read
  `maintained.description` for the instructions you would install.
- Copy the chosen `id` into `--skill` in the export command below. Add
  `--maintained` to export the alternative. To keep the reviewed revision,
  pass `--expect-commit <collection_commit>` with the full hash from the
  lookup. If the checkout has advanced, repeat the lookup.

Without `--task`, IDs and installed names come first. Keyword searches require all
words across names, category, source repository and description. Case and
slug separators do not matter. Omit the query to browse. Task descriptions
can contain up to 4,096 characters. The default page
contains up to five results. Use `--limit` (1–25) and pass a non-null
`next_offset` as `--offset` for the next page at the same commit.

Lookup checks metadata and source holds at the selected revision. Export verifies
the selected package files. Neither operation measures task performance.

<a name="export-a-portable-installation"></a>

## Check proposed maintained instructions

Before committing, you can check the version in the Git index. Review
`git diff --cached` first. The command below reads staged files, so
unstaged edits and untracked files are outside the check.

```powershell
$tree = git write-tree
if ($LASTEXITCODE -ne 0) { throw "Cannot read the staged tree" }
.\dev.ps1 python tools/package_skills.py find --tree $tree --maintained --task "Python ordered concurrency with bounded read-ahead and duplicate inputs"
```

Include the language and the constraints that matter. A request like
“Keep repeated inputs in order” can match unrelated testing skills.
Check the description, then assign the exact `id` to `$catalogId`.
The preview returns `collection_tree`. After publication, run `find`
without `--tree` and use the returned `collection_commit` for export.
A tree ID cannot stand in for the publication commit.

```powershell
.\dev.ps1 python tools/package_skills.py preflight --tree $tree --skill $catalogId
```

Repeat `--skill` for additional IDs. The result names the tree and lists each selected overlay's file count,
size and original SHA-256. It checks inventory, provenance and wrapper
metadata without creating a ZIP.

To check every portable maintained skill together, replace `--skill $catalogId`
with `--all-portable`. This reads the manifest from the selected tree. The
report lists checkout-only repairs under `checkout_only_ids` so you can see
which skills need a full checkout. An unknown package location, duplicate ID
or empty portable selection fails the check. Export still requires explicit
selection.

Add `--layout direct` or `--layout library` to check the corresponding
installation before committing. For example, to include Linux code search
in a library check, run this command.

```powershell
.\dev.ps1 python tools/package_skills.py preflight --tree $tree --skill $catalogId --layout library --linux-cocoindex
```

The layout check reads the runtime files, generates routes and checks the
same citation targets and size limits as export. It creates no ZIP or commit.

To test actual installations from a committed checkout, run the following
in the project's test environment with Python 3.14 and `uv` available.

```sh
python -B -m pytest -n 0 -q tests/skill_sdk_replay.py -k installed
```

This downloads locked test dependencies. It exports all portable maintained
skills from the current commit in direct, inline and library layouts. Each
archive is verified against a rebuild, then extracted to a temporary directory.
The check compares each skill's installed files with the Git bytes, including
the original copies of documents with adjusted links. After running the examples,
the replay verifies each installation against the original ZIP, including
POSIX file permissions, then removes the temporary installations.

| Installed examples | What the replay checks |
| --- | --- |
| FastAPI and Pydantic | HTTP response schemas, media types, numeric limits, stored state and partial updates |
| Azure Blob Storage, Data Lake, Files and Queues | Download publication, append recovery, listing resumption and message processing |
| Azure Tables | Conditional updates, version headers, batch serialization and invalid rows |
| Event Grid, Event Hubs and Service Bus | Publishing, queue processing, batch handling and delivery behavior |
| Bash generator and validator, Makefile validator on Linux | Literal searches, compressed record handling, incremental builds and failed publication |
| Ansible generator and validator on Linux | Preview, application, repeat runs, drift and rejected inputs |

The replay loads its test drivers and expected results from the checkout.
It runs the example code from each extracted package, so an absent example
cannot be replaced by a file from the checkout. The Azure examples use local
test doubles. These checks cover selected examples from the commit, without
live service access or a model run.
To run only one family, use a filter such as `-k installed_messaging`.

On Linux x86-64 with curl and util-linux installed, replay all five LogQL
examples from the checkout with the following command.

```bash
python -B tests/skill_cli_replay.py NativeExamples.test_log_pipelines NativeExamples.test_loki_metrics -v
```

The tests download checksum-pinned LogCLI and Loki archives. LogCLI checks
the three line filters. A temporary Loki instance listens on loopback and
uses synthetic events to check the error count and mean latency across
regions and time windows. No existing Loki installation or log data is needed.

To compare two previews, use the same tree, skill selection and options.
Compare `manifest_sha256` with the other preview or the worker's staged tree
report. The digest covers the tree ID, skill metadata and each file's path,
mode, length and content hash. Equal file counts and sizes alone can miss
changed instructions.

`files` excludes the manifest. Both byte counts include it. Use
`preview_uncompressed_bytes` for the staged tree and `uncompressed_bytes`
for the projected export. A committed package records a commit ID and can
have different citation URLs. Verify that archive separately with `--rebuild`.

## Export and verify a portable ZIP

Use `verify` to check the ZIP against its own manifest. For a package you
plan to distribute, also run the following command from a checkout that
contains the recorded commit. Use the same version of the packaging tools.

```powershell
.\dev.ps1 python tools/package_skills.py verify ./skills.zip --rebuild
```

Look for `"manifest_reproduced": true`. The command checks each member,
rebuilds the selected skills and layout in temporary storage and compares
the complete manifest, including content digests and file modes. Compression
can differ. A missing commit, a tree ID in place of a commit or a different
manifest fails the check. Compare the reported commit with the one you
intended to distribute. Reproduction alone cannot establish publisher identity
or agent performance.

Use the exact catalog ID listed on the skill page. The exporter reads the
catalog, selected inputs and tool support files from the checkout's committed
`HEAD`. Repeat `--skill` for each ID. For maintained instructions, add
`--maintained` to `export` and select IDs with committed packages under
`included/improved/skills/`. This variant includes package resources, the
original source, its notice, and recorded provenance. The manifest labels
the maintained instructions as unbenchmarked. Use an intact repository
checkout for the [native testing repairs](research-native-testing-contracts.md).

### Choose how the agent finds skills

For a few skills, use the commands below. Each selection appears by its
installed name in clients that discover `.agents/skills/`.

If your client loads a skill but skips linked instructions, try a direct
maintained export with `--inline`. Use the catalog ID from your search.

```powershell
.\dev.ps1 python tools/package_skills.py export --maintained --inline --skill $catalogId --output inline.zip
.\dev.ps1 python tools/package_skills.py verify inline.zip --rebuild
```

This puts the guide body in the installed entrypoint and adjusts local
Markdown links. It keeps the separate guide, resources and provenance.
An activated skill can use more context. Use the regular linked export if
you prefer on-demand reading or if the exporter cannot relocate a link
unambiguously. Inline mode requires a direct maintained package.

To check an original skill before export, run
`python tools/package_skills.py preflight --tree <tree> --skill <id> --original --layout direct`.
Use `--layout library` for the shared router. Repeat `--skill` for more IDs.

Original and maintained exports preserve `disable-model-invocation: true`
from the pinned source. A library can suggest these skills, but its router
requires an explicit request before using one. Check that your agent honors
the flag before relying on manual activation. Re-export older packages if
verification reports a missing restriction.

For a large collection, add `--library` to the export command. Keep
`--skill` to limit the selection, or replace **all** `--skill <id>` pairs
with `--library` to include every original mirror. Maintained libraries
always require explicit IDs. For example, to export the full original
catalog from Windows into a new ZIP in the current directory, run

```powershell
.\dev.ps1 python tools/package_skills.py export --library --output ./library.zip
```

Verify and extract the ZIP using its actual path. Open the extracted
directory and ask the agent to use `skill-library` for your task. A library
registers four project skills, including the three optional tools. It keeps
all selected resources. Individual skills are available by path.

**Choose direct installation for a small set you use by name.** For a large
set, a library keeps the [first request](../artifacts/research/2026-12-18/layout-cost/README.md)
shorter. If you already know the installed name, open
`library/skills/<name>/SKILL.md` directly to avoid a search.

The cost can reverse after a search. In an
[eight-guide example](../artifacts/research/2026-12-18/lookup-cost/README.md),
the library saved 280 bytes initially but used 1,681 more bytes after
reading the router, one default search result list and the selected guide.
With 52 guides, the library still saved 1,374 bytes on a different task.
These are UTF-8 text measurements. Actual usage depends on what the agent
opens and how the client handles context.

Check [what the client lists](../artifacts/research/2026-12-15/package-discovery/review.json)
before relying on descriptions for discovery.

### If a listed skill does not load

Check the installed name and ask the client to show which instructions it
loaded. A listing alone cannot confirm that the client sent the guide.
Try exporting just the affected ID to a fresh directory at the same commit.
Keep the original installation for comparison.

In a [Windows check](../artifacts/research/2026-12-18/mention-form/README.md),
Codex CLI 0.178.0 omitted the FastAPI entrypoint in a 40-guide direct
installation and included the same bytes in a one-guide installation.
Using a file link did not resolve the omission in the larger package.
This observation does not establish a general size limit.

### Find a skill in an extracted library

If you know the installed name, open `library/skills/<name>/SKILL.md`.
Otherwise, run a short, non-sensitive search from the verified installation
directory. Python 3.11–3.14 needs no extra packages, network access or Git.

```sh
python -I -B library/find --task "check that required pytest cases actually ran"
python -I -B library/find --id "<catalog-id>"
```

For two to eight independent tasks with the same permissions, add
`--also` once per extra task. Check `python -I -B library/find --help` for
support in older installations.

```sh
python -I -B library/find --task "review a partial update" --also "check a build pipeline"
```

Read `pages` in order. Each page has the same fields as a separate search,
including empty results. Options apply to every task. Use separate calls
for different permissions or exact IDs. The program shares one scan within
the call and returns no pages if any request or checked file is invalid.

On Windows x64 without Python, the included launcher can provision its
locked environment. The initial setup requires downloads.

```powershell
.\dev.ps1 library-find --task "check a build pipeline" --limit 2
```

#### Keep a language or tool in scope

If a general guide outranks a specialist, compare the ordinary list with
a narrower one. For example, when drafting rules for a C++ project, try

```sh
python -I -B library/find --task "draft build rules" --require-scope C++ --require-scope Makefile --details
```

Each word must occur in the name or description. Repeat the flag up to
eight times. Use single words of up to 64 characters. Case and compatible
Unicode forms are normalized. `C`, `C#` and `C++` remain distinct. The tool
rejects phrases, punctuation that splits words and ignored terms such as
`the`. A filter cannot add a result or change its score. It applies to all
tasks in a batch before grouping identical files and paging.

Use this for browsing only. It cannot be combined with `--id` or
`--recommend`. A name can mention a tool the guide does not support.
Check the instructions. Remove the filter to recover alternatives that
use other terms or mention the tool only in the body.

#### Choose a procedure before acting

If you have limited access, check `python -I -B library/find --help` for
`--can`. In a maintained library, repeat it for each action the agent
**can still take within the task**. For example, before using a limited
number of source lookups, run

```sh
python -I -B library/find --task "trace a caller before adding a helper" --can read-code --can search-code
```

| Action | What to check |
|---|---|
| `read-prompt` | Reason from the supplied task and examples. No file or tool access is implied. |
| `read-code`, `search-code` | Read project code, or request additional source lookups, respectively. Fixed excerpts alone do not provide search. |
| `edit-code`, `write-tests` | The task permits changing production code or supplying tests, respectively. |
| `read-tests` | Inspect ordinary project tests, fixtures and configuration. |
| `run-tests`, `run-pytest`, `run-mutations` | Use the project runner, pytest or an isolated mutation runner, respectively. Declare each applicable action. |

Find each returned procedure ID in the maintained guide. Read the
corresponding instructions and check the wrapper's `compatibility`
before acting. If the ID is missing, verify the package revision
before relying on the recommendation. A test author may be able to supply a
regression test without running it. Only report execution when observed.
These flags neither inspect your host nor grant access.

For a React request race, start with code access alone.

```sh
python -I -B library/find --task "Trace a stale React fetch response after a newer refresh" --can read-code --recommend
```

The [React guide](../included/improved/skills/frontend-patterns-current/SKILL.md)
offers `trace-ui` to follow the request through the next render. With
`read-tests`, add `edit-code` to change the component, `write-tests` to
add a regression case or `run-tests` to run existing checks. Choose only
the actions available for your task.

If the request supplies a Python function description without a checkout, try

```sh
python -I -B library/find --task "Python sequence with duplicate values" --can read-prompt --recommend
```

The [Python guide](../included/improved/skills/python-ordered-work/SKILL.md)
can suggest `reason-from-spec`. Trace the contract using the supplied
examples. Reading a prompt does not authorize reading project files.
Use `compare-contracts` for supplied HTTP API definitions or
`identify-decision` for an unresolved requirement. Include relevant
definitions or prior decisions. For a Next.js build, `review-build`
compares the supplied command, configuration and CI restore path.
With `read-code`, `trace-build` can follow project scripts. Running a
build needs separate permission. See the [cache checks](../included/improved/skills/nextjs-turbopack-cache/references/cache-verification.md).
The support reply guide requires explicit user selection,
even when the draft is available. See the [installation checks](../artifacts/research/2026-12-28/prompt-review/observations.json).

If you already know the guide, check its declared requirements directly.
Use the catalog ID from `--details`. For example, in a maintained library
that includes the Python guide, run

```sh
python -I -B library/find --id zmb-uzh-omero-docker-extended-third-party-ecc-v1-10-0-skills-python-patterns-skill-md --requirements --can read-prompt
```

Look under `matches[0].requirements`. The `required_actions` map lists
each procedure. An empty map means the guide has no declaration. Repeat
`--can` for the actions you actually have to get a `missing_actions` map.
Here `reason-from-spec` has no gaps, while `trace-transformation` needs
both `read-code` and `read-tests`. Without `--can`, the lookup makes no
assumptions about access and omits the gap report.

This checks one ID without ranking or recommending it. The `topics` groups
apply to automatic suggestions only. If present, one group must match in
full. Always respect `manual_only` and the task's permissions even when no
actions are missing. Older installations may lack these options. Check
`python -I -B library/find --help` before using them.

For example, if you have a comparison report but no access to the grader,
look up the evaluation guide in a library that includes it.

```sh
python -I -B library/find --id affaan-m-everything-claude-code-agents-skills-eval-harness-skill-md --requirements --can read-prompt
```

Use `review-outcomes` to check how missing trials could change the result.
To inspect the grader you also need `read-code` and `read-tests`. To run
its controls you need `run-tests` as well. See the [worked comparison and
testing examples](../artifacts/research/2026-12-29/test-evidence/README.md).

When auditing repository instructions, check whether a command reaches
all the packages it names. Use the [workspace example](../included/improved/skills/claude-md-generator-current/references/workspace.md)
to compare script declarations without running them. For a rule copied
from a different project, choose the [conventions guide](../included/improved/skills/repository-conventions-current/SKILL.md)
and verify it at the affected file. A successful command can
[miss a required package or test](../artifacts/research/2026-12-29/project-scope/README.md).

For a backend job with an uncertain result, supply the delivery contract.

```sh
python -I -B library/find --task "Review a queue worker that lost the reply after a reservation" --can read-prompt --recommend
```

With `review-delivery`, distinguish the operation ID from a worker's claim.
Check what happens if the receiver commits but the worker exits before
acknowledging the job. The [backend guide](../included/improved/skills/backend-patterns-current/references/durable-jobs.md)
also covers code review, changes and recovery tests. Only run checks with
explicit permission and isolated test data.

If you can change production code but must keep tests intact, try

```sh
python -I -B library/find --task "fix a defect revealed by a failing existing regression test" --can read-code --can read-tests --can edit-code --can run-tests --recommend
```

Choose `repair-existing-failure` only if a relevant case already exists.
Run that case before editing. Check why it fails and repeat the same
case on the final code. If it passes before editing, you still need a
reproduction. Leave the tests intact. The `write-regression-tests` and
`red-green-refactor` procedures require permission to supply tests.

To review a feature flag that selects between two backends, try

```sh
python -I -B library/find --task "test a feature served by multiple backends" --can read-code --can read-tests --recommend
```

With those actions, `trace-dispatch` checks how the request reaches the
selected backend. Add `--can write-tests` to draft a case or `--can run-tests`
to execute existing ones. A mutation check also needs `--can run-mutations`.
Recommendations look for cues such as "multiple backends" or "feature flag".
The matcher also sees "feature flag" in "without a feature flag". Confirm
there are distinct paths to check. Omit `--recommend` to browse when the
task only implies the paths.
For JavaScript and TypeScript reviews, `trace-contract` checks a boundary
without editing it. Only declare `edit-code` when you can change the code.

One guide covers versioned API
documentation and compatibility checks. Two cover conditional reads and
writes in Azure App Configuration for Python and TypeScript. Four cover Python
settings, ordered transformations, Pydantic updates and FastAPI routes. To inspect why a partial
update loses a value, try

```sh
python -I -B library/find --task "Trace an omitted field through a Pydantic partial update" --can read-code --can read-tests --recommend
```

With those two actions the agent can trace the update. Add
`--can write-tests` to design a test or `--can run-tests` to verify behavior
with an existing case. Use an isolated test store for persistence checks.
Being able to write a test does not mean you can run it.

`availability` counts entries before ranking. Undeclared guides, procedures
with missing actions and manual-only guides are excluded. An empty result
can mean no declared procedure fits. Omit the filter for ordinary search
or use `--id` separately. The checkout's `package_skills.py find` and older
installations do not offer this filter.

Having a tool available does not mean the task needs it. Before adding
instructions, name the operation you need and check the suggested
procedure against it. Skip a suggestion that does not apply. In one
[offline check](../artifacts/research/2026-12-27/muse-lookup/routing.md),
only a source search guide met the action filter. It appeared even on
standalone math questions. The first result alone is a poor trigger for
automatic use.

For automated selection, first decide whether the task calls for a
procedure. Use `--recommend` to consider only the best match across
the whole maintained library. It must have an eligible
procedure and share a normalized task word with its name or description.
The program reads all guides before deciding, even those it cannot offer.

Some guides need more than a product name. For Azure App Configuration,
include the programming language. A client name can be shared by several
SDKs. For example,

```sh
python -I -B library/find --task "Inspect Azure App Configuration conditional reads in Python" --can read-code --can read-tests --recommend
```

This checks for the declared words anywhere in the task. It does not infer
a language from the checkout or grant permission to access the store.
A `candidate` decision returns one guide for review. These decisions
return an empty list.

| Decision | Why the library abstained |
|---|---|
| `no_match` | No matching words. |
| `unavailable` | The winner has no eligible procedure. |
| `no_scope` | The match came only from the instructions. |
| `no_topic` | No complete technology name or word group matched. |

For `no_topic`, include the technology if known or browse without
`--recommend`. A framework name in a comparison or a negated instruction
can still match. Check what the user actually wants to change.

Add `--explain` to see why the top guide was unavailable. The
`unavailable_reason` field describes that guide alone. The `availability`
counts cover the entire library.

| Reason | What to do |
|---|---|
| `undeclared` | No procedure is declared. Review the guide manually before use. |
| `manual_only` | The guide requires explicit selection. Leave it out of automatic suggestions. |
| `missing_actions` | No procedure fits the actions you supplied. Keep the existing permissions and look for another approach. |

The explanation omits the excluded guide's identity and text. Other
decisions omit this field. Review alternatives manually. In a
[retrieval study](../artifacts/research/2026-12-29/retrieval-fusion/README.md),
even when two alternative rankings agreed on the runner-up, only
52 of 216 additional offers had a positive label. The remaining offers
were unjudged.

For two independent goals with the same permissions, search for both in
one invocation. Check each page separately. For example, to review an API
change and clarify a separate requirement from the supplied text, run

```sh
python -I -B library/find --task "Review this HTTP API pagination change for backwards compatibility" --also "Which missing requirements need clarification before I proceed?" --can read-prompt --recommend --explain
```

Keep constraints and exceptions together with the task they qualify.
Use separate invocations when permissions differ. Splitting a request
at every sentence can [suggest unrelated work](../artifacts/research/2026-12-28/split-requests/README.md).
When a guide is unavailable, check the scope and keep existing permissions.

You can add `--details` for descriptions. For paging, alternative matches
or other filters, omit `--recommend`. In an [external retrieval study](../artifacts/research/2026-12-27/skill-routing/README.md)
this option also skipped useful guides.

#### Compare the suggestions

Task search ranks the selected skills using their names, descriptions and
instruction text. It reads files locally and returns only entrypoint paths
and short previews. The default is three matches. Use `--limit` from 1 to 5.
When `more` is true, repeat the same task with `--offset` equal to the number
of matches already seen. For example, after the default three results, add
`--offset 3`, then `--offset 6`. With `--focused`, only filtered matches count.
Restart at zero if the task, filter or library changes. Older libraries
without `--offset` in `--help` can narrow the query or raise the limit to five.
An unknown `--id` returns no matches. Check the chosen wrapper and its benchmark status
before following instructions. If nothing fits, continue without a skill.

### How many results should I read?

Start with three previews. List the steps in your task and check which ones
the suggestions cover. If the results cover only part of the task, search
for the missing step separately. For example, a guide to publishing events
may leave out consumer recovery. Search for the recovery behavior and the
specific service before loading another guide.

In a [SkillRet training comparison](../artifacts/research/2026-12-20/retrieval-depth/README.md),
the first three results included all labels for 1,173 of 1,321 requests
with one label, 343 of 1,344 with two and 37 of 1,431 with three.
Reading through rank nine raised those counts to 1,240, 502 and 135.

![Requests with any match and all labels found at depths three, six and nine](retrieval-depth.svg)

If none of the first three results fits, try the next page. It supplied
the first labeled match for 115 of 295 requests with no match on page one.
Of the 2,248 requests with partial coverage on page one, 250 reached full
coverage by rank nine. A [diversity experiment](../artifacts/research/2026-12-21/skillret-diversity/README.md)
improved coverage for multi-skill requests but lost some single-skill matches.
The default order remains unchanged.

**Check for missing steps even when a result looks useful.** Among the
4,096 requests, searching instructions as well as names and descriptions
returned more labeled skills in the first three results for 1,291 requests,
fewer for 102 and the same count for 2,703. Equal counts can hide different
matches. In 45 of the 102 losses, both searches still found some but not
all labels. Counting only first matches and complete sets misses these losses.

The study ranks 10,123 external skills. It measures agreement with the
training labels. It does not show which skills are essential, whether
separate searches help or how well a coding agent performs. To reproduce
the chart from the recorded rankings, run the following command from the
checkout. The JSON includes results with and without instruction text at
every depth from one through nine.

```sh
python tools/report_retrieval_depth.py --check --json
```

### Check a suggestion before loading it

A single shared word can produce a suggestion. For example, a match on
“React” alone tells you little about support for hydration. Check the
specific behavior in the linked instructions before loading more files.

For original skills, look for a `compatibility` note in checkout and library
search results. It describes a tested limitation of that source version.
The installed entrypoint repeats it. For example, see the
[Matplotlib checks](../artifacts/research/2026-12-20/matplotlib/README.md).
Notes do not influence ranking. An absent note does not establish compatibility.

If a preview ends in an ellipsis or several skills sound similar, add
`--details` to see the catalog ID and full description for each match.
This keeps the same order and limit. You can compare the scope of each
skill without opening its instructions.

```sh
python -I -B library/find --task "check that required pytest cases actually ran" --details --limit 2
```

Start with ordinary task search. If too many results look unrelated, compare
them with a focused search. Keep the original list available. In a
[SkillRet training comparison](../artifacts/research/2026-12-18/focused-retrieval/README.md),
the first three results contained a relevant guide for 7,653 of 8,192 requests
by default and 4,446 with the filter. That experiment searched the
external library. Only five published guide texts matched this catalog
in a [separate comparison](../artifacts/research/2026-12-28/skillret-transfer/README.md).
Even a nonempty filtered list can omit the guide you need.

```sh
python -I -B library/find --task "debug React hydration" --focused --explain
```

At least one distinct normalized task word must appear in the name or
description. More than half must appear somewhere in the skill, including
its instructions. Filtering happens before the result limit. Repeating a
word does not help it pass. Remove `--focused` to recover broader matches,
especially when paraphrasing or searching for an implementation detail.
Use `--id` on its own for a known catalog ID.

### When suggestions repeat

For several goals, try `--varied`. It keeps the top result and rearranges
eight more positions to cover different words in your request. Check the
default list too. A useful guide can move down.

If different sources have identical instructions, use `--distinct`. For example,

```sh
python -I -B library/find --task "Edit a workbook and preserve formulas" --varied --distinct --details
```

The first match represents each group. Previews show the number of other
matches in `other_matches`. With `--details`, `same_instruction_ids` lists
their catalog IDs instead. Use `--id` to inspect another source. Grouping
compares the original instruction bytes before link changes. Supporting
files, limits and licenses can still differ.

Ranking runs first, followed by any `--focused` filter, grouping and paging.
Keep the same options on each page. With `--distinct`, the offset counts
groups. For an older installation, check `python -I -B library/find --help`
for supported options.

### Explaining a result

If a result looks surprising, add `--explain` to a task search. It works
with previews or `--details`. The ranking and number of results stay the same.

```sh
python -I -B library/find --task "debug React hydration" --explain
```

In both checkout and library task search, the `overlap` object counts
distinct words after normalization and removal of common words. Each word
goes into exactly one group.

| Field | Where the word appeared |
| --- | --- |
| `scope` | Skill name or full description, even if the preview was cut short |
| `instructions_only` | Instruction file but neither name nor description |
| `missing` | None of those sources |

These counts explain word overlap. They do not measure confidence or
reconstruct the ranking score. A guide may mention React only to exclude it.
Another guide may cover hydration in a troubleshooting section without
naming it in its description. Check the behavior you need before using either.
Exact ID lookups do not accept `--explain`.

In an older library, check `python -I -B library/find --help`. If
`--details` is missing, read the description at the top of each returned
`SKILL.md`. Use the catalog ID to check `docs/benchmark-results.md`.

Older installations retain the search shipped with their library.
The [original study](../artifacts/research/2026-12-14/skillret-discovery/REPRODUCE.md)
and [installed search study](../artifacts/research/2026-12-15/installed-skill-search/REPRODUCE.md)
measure how reading full instructions affects retrieval.
For a full replay with training data, run those two studies from
[the revision with their pinned ranker](https://github.com/strmt7/ai_skills_collection_benchmarked/tree/d358b819f6efc9c71e6a691a47cb33e054043ce9).
You can check the recorded metrics on the current revision without the dataset.

For file-only clients and older libraries, browse the directory below
or search `library/pages/` for a distinctive phrase. For a known ID, find
the matching `entrypoint` in `package-manifest.json`.

### Browse an extracted library

Open `library/index.md` in any Markdown reader. Small selections list the
installed names beside each category link. Larger selections link to name
lists grouped by category. If a category spans several lists, the link shows
the first and last names in each range. Follow the link on the matching row
to compare descriptions and open a skill. Each description page covers at
most 16 skills.

For a large installation on Windows, start with `--library`. In the
[Codex 0.180.0 checks](../artifacts/research/2026-12-26/codex-0180/README.md),
the router loaded with all 126 guides. Installing those guides directly
hit the checker's process limit at startup. The same direct entrypoint
loaded with 40 guides. Test the selection you intend to use.

On Linux, the library saved 8,508 bytes of initial message text with project
instructions. It also required an extra wrapper read in the known-name
example. For a few frequently used guides, direct installation can be simpler.

### Check the manifest version

Use the exporter and verifier from the same checkout when possible.
This verifier supports direct installations (versions 1 and 2), libraries
(version 3), and maintained exports with pinned citations (version 4 in
either layout).

New libraries use `routing_version: 3`. Verification checks both lookup
program files against the hashes for that version. The current verifier
also reads earlier name lists and category ranges. Direct installations
have no routing version. Use the same checkout to export and verify a new
library, since older verifiers reject unknown routing versions.

Some maintained skills cite research files in this collection. During export,
those links point to the exact collection commit on GitHub. They work online
once that commit is available in the catalog repository. Offline, use the
same revision of the checkout. The ZIP retains the original form of each
adjusted document in the skill's `provenance/checkout/` folder. Verification
rebuilds the installed document from that copy and checks its digest.
The exporter checks the cited paths in Git without bundling the referenced
test scripts or research files.

### Windows x64

Open PowerShell in the collection checkout. The launcher prepares the locked
Python environment for these commands.

```powershell
$catalogId = '<catalog-id>'
$work = Join-Path $env:TEMP ([Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $work | Out-Null
$package = Join-Path $work 'ai-skills-package.zip'
$installation = Join-Path $work 'installation'
.\dev.ps1 python tools/package_skills.py export --skill $catalogId --output $package
.\dev.ps1 python tools/package_skills.py verify $package
.\dev.ps1 python tools/package_skills.py extract $package --destination $installation
.\dev.ps1 python tools/package_skills.py verify $package --installed $installation
```

### Linux x86_64

Choose a destination that preserves POSIX file permissions. Under WSL,
use the Linux home directory if a mounted Windows drive ignores mode
changes. Extraction checks the permissions of each staged file, including
the manifest, before publishing the installation. You can keep the ZIP
on a different drive.

Activate the locked development environment in the collection checkout. The
`--linux-cocoindex` flag includes the CPU setup and code search files. Use
an admitted Crawl4AI profile for page research. [Locked setup](development.md#set-up-validation-from-a-fresh-clone) · [Linux Crawl4AI](../toolchains/crawl4ai/README.md#install-and-use-on-linux-x86_64)

```sh
catalog_id='<catalog-id>'
work=$(mktemp -d)
python3 tools/package_skills.py export --linux-cocoindex \
  --skill "$catalog_id" --output "$work/ai-skills-package.zip"
python3 tools/package_skills.py verify "$work/ai-skills-package.zip"
python3 tools/package_skills.py extract "$work/ai-skills-package.zip" \
  --destination "$work/installation"
python3 tools/package_skills.py verify "$work/ai-skills-package.zip" \
  --installed "$work/installation"
```

### Read the result and open the installation

`export`, `verify` and `extract` report the collection commit, selected
skill and file counts, and the archive `sha256`. Retain the SHA-256 from
the original export and compare it with the `verify` report for any copy.
The ZIP also contains a manifest with the recorded source identities and
file digests. Verification checks the manifest, exact member sizes and
digests before installing. It checks each original wrapper’s catalog ID,
source commit, mirror path, policy link and results link. For maintained
skills, it rebuilds the wrapper from the installed instructions and checks
for an exact match. Each wrapper and each maintained frontmatter block,
including its closing line, must fit in 1 MiB. If verification fails, export
again from the intended revision and compare the two manifests.

Different compression libraries can produce different ZIP hashes for
identical files. Check the hash of the archive you received against the
publisher's value. Use `verify --rebuild` from the matching revision to
compare the package manifest with the source.

Use `verify --installed` on an idle installation before opening it in an
agent. Look for `"installation_verified": true`. The check compares the
entire directory with the ZIP, including the manifest, exact path spellings,
file contents and POSIX file permissions. It rejects links and extra entries,
including empty directories. Logs, caches and local edits also count as
changes. The check leaves the installation untouched. To keep local changes,
extract the original ZIP into a new directory and compare the two copies.

ZIP collision checks treat case differences and
equivalent Unicode spellings as the same path. ZIP entries keep their original
spelling. The 512 MiB uncompressed package limit includes
the manifest. The CLI reports verification errors, including ZIP versions
or features the current Python cannot read, and returns status `1`. A change
to the archive size or modification time during reading stops verification.

Before using an extracted skill, read its entry in `docs/benchmark-results.md`
inside the installation. Original mirrors include static findings from the
same revision as the packaged files. A blocking finding can mean a missing
local resource or incomplete skill metadata. The link check uses literal
paths. In the [skill risk report](skill-risk-findings.md), check both
unavailable links and code examples. An example can name a placeholder
or a file the skill expects you to supply. Maintained packages carry
their own evaluation status.
Archive verification alone cannot establish that the skill works.

### Recover a pinned Markdown example

If a recipe copied from the Makefile provenance fails with “missing separator”,
recover the upstream Markdown before copying the example. In two nested examples,
the catalog's whitespace normalization changes how a Markdown renderer handles
the recipe tabs. The maintained scaffold generator is separate.

Run this from the checkout with a maintained ZIP that contains the guide.
Choose an unused Markdown filename outside the checkout.

```powershell
$id = 'akin-ozer-cc-devops-skills-devops-skills-plugin-skills-makefile-generator-skill-md'
.\dev.ps1 python tools/package_skills.py recover $package --skill $id --output "$env:TEMP\makefile-source.md"
```

The same command works offline with linked, inline and library maintained ZIPs.
It checks the package, source URL and catalog bytes, then restores only reviewed
spacing and line endings. It writes the file only when the byte count, SHA-256
and Git blob ID match the pinned upstream file. The ZIP stays unchanged.
For an older ZIP with Windows line endings, recovery accepts only a recorded
earlier digest and verifies the LF copy against the current digest. The
receipt identifies the bytes in your ZIP.

Check the [supported IDs and revisions](../data/package_recovery.json) before
running recovery. An exact copy needs no recovery. Read its `source_entrypoint`
from `package-manifest.json` in the extracted ZIP. An unlisted ID can also
indicate an unsupported difference, such as a sanitized example. Recovery
rejects unlisted IDs and other revisions.

### Open a referenced file

For an original mirror, the wrapper under `.agents/skills/` or
`library/skills/` points to
`SKILL.md` under `sources/`. Use the original file's directory for its
[relative references](https://agentskills.io/specification#file-references).
Some instructions use the [OpenClaw placeholder](https://docs.openclaw.ai/tools/skills)
`{baseDir}`. If the client leaves it unresolved or selects the wrapper folder,
use the source directory named by the wrapper. For example, a link to
`{baseDir}/references/guide.md` in `sources/example/SKILL.md` refers to
`sources/example/references/guide.md`.

In `docs/benchmark-results.md`, search for the catalog ID. The **Packaged
references** section links to Markdown files and lists other files by path
from the installation root. It covers matching files in the original mirror
for simple inline targets containing ASCII letters, digits, dots, underscores,
slashes and hyphens. Static findings stay visible. Check remaining paths
against the source before use.

### Extract and load

Create the parent directory before exporting a new ZIP or extracting an
installation. `extract` verifies the archive before moving the complete files
into the new destination. POSIX extraction preserves executable permissions.
Open that directory as the agent workspace if the client
loads `.agents/skills`, or provide the extracted `SKILL.md` path. The
included `README.md` has setup and search instructions. To move the
installation, extract the verified ZIP at the new location and prepare
provider caches there.

Codex 0.173.0 and 0.174.0 discovered both package variants and their bundled
tool skills after Linux x86_64 extraction. The 0.174.0 control used local
discovery with networking disabled. Use the manifest's collection revision
to resolve citations outside an installation. When GitHub renamed an upstream
repository, the manifest keeps the catalog's `source_repo` and records the
GitHub name in `upstream_repo`.
[Client discovery controls](../artifacts/research/2026-12-04/evidence-index-and-link-report/controls.json) · [Earlier client controls](../artifacts/research/2026-12-02/stable-client-discovery/controls.json)

## Set up optional providers

Skip setup unless you need semantic retrieval or reproducible web captures.
Choose [agent tools](agent-tools.md) per task.

On Windows x64, run the launcher from the checkout or extracted package.
It provisions missing packages, native dependencies and the model or browser
in isolated caches. Fresh setup needs network access. If verification fails,
setup can prepare a fresh profile and retain the earlier profiles and failure
diagnostics.

```powershell
.\dev.ps1 cocoindex check
.\dev.ps1 crawl4ai check
```

Use CocoIndex Code's `--root` option when searching a different Git project.
The provider stays in the collection installation. The chosen project's
index and receipts use that project's `.venv` directory. Run the actual
search or crawl after checking provider setup. [Search another project](../toolchains/cocoindex-code/README.md#search-another-project) · [Crawl4AI operations](../toolchains/crawl4ai/README.md)

On Linux x86_64, follow the provider-specific prerequisite and setup guides.
The qualified Crawl4AI profile uses the Linux wheel and CPython 3.13.18.
Cached setup can run offline. Use the retained artifacts to recreate that
profile after a move. [Linux CocoIndex](../toolchains/cocoindex-code/README.md) · [Linux Crawl4AI](../toolchains/crawl4ai/README.md#install-and-use-on-linux-x86_64)

## Troubleshoot an installation

- If a link fails, start from the intact checkout or re-extract the full ZIP.
- If a provider is missing or stale, follow its setup guide and retain the
  failure diagnostics. Keep other projects' provider registrations and caches.
- If a skill's behavior is uncertain, try a small task in your actual agent
  environment and check the result against the listed evidence. [Evidence guide](coverage.md)

For changes to the collection, use the contributor guides. [Contributing](../CONTRIBUTING.md) · [Development and validation](development.md)
