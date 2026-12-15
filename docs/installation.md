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
   resolve the source, resources, benchmark guide and required tool policy.
   [Mandatory agent tools](agent-tools.md)

## Find a skill before exporting

### Search by task or by name

Use `--task` to describe the job. This Windows example searches the portable
maintained skills for a way to test a parser.

```powershell
.\dev.ps1 python tools/package_skills.py find --task "Test a parser with generated inputs and round-trip properties" --maintained
```

On Linux, use the [locked environment](development.md#set-up-validation-from-a-fresh-clone)
and replace `.\dev.ps1 python` with `python3`.

Task search ranks matches across names, descriptions and committed
`SKILL.md` text. It reads instructions locally without executing them,
sending them to a model or writing an index. Each search reads the selected
instructions and keeps matches only for the requested words and phrases.
Original and maintained
versions can cover different tasks. In this example, the maintained
search puts property-based testing first. Omit `--maintained` to search
the original skills. The same request can return a different shortlist.

The search uses word overlap. A result can match part of your request
and miss a constraint or negation. Read the top suggestions and check
the supported platforms and required inputs. If no skill fits, you can
proceed without one. [Retrieval study and limitations](../artifacts/research/2026-12-14/skillret-discovery/REPRODUCE.md)

For a known ID, installed name or a few keywords, omit `--task`.
This faster lookup reads metadata only.

```powershell
.\dev.ps1 python tools/package_skills.py find "property testing"
```

### Read the results

- Read `description` and `mirror_risk` before choosing. Both describe the
  original skill. Open `agent_ready_path` to inspect its wrapper. Check
  [static findings](skill-risk-findings.md) for missing resources.
- A `maintained` object gives the separate instructions and their installed
  name. A null value means no portable maintained package is listed.
  Use `find --maintained` to browse just the portable alternatives.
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

Lookup checks committed metadata and current source holds. Export verifies
the selected package files. Neither operation measures task performance.

<a name="export-a-portable-installation"></a>

## Export and verify a portable ZIP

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
registers four project skills, including the three required tools. It keeps
all selected resources. Individual skills are available by path.

### Find a skill in an extracted library

If you know the installed name, open `library/skills/<name>/SKILL.md`.
Otherwise, run a short, non-sensitive search from the verified installation
directory. Python 3.11–3.14 needs no extra packages, network access or Git.

```sh
python -I -B library/find --task "check that required pytest cases actually ran"
python -I -B library/find --id "<catalog-id>"
```

On Windows x64 without Python, the included launcher can provision its
locked environment. The initial setup requires downloads.

```powershell
.\dev.ps1 library-find --task "check a build pipeline" --limit 2
```

Task search ranks the selected skills using their names, descriptions and
instruction text. It reads files locally and returns only entrypoint paths
and short previews. The default is three matches. Use `--limit` from 1 to 5.
When `more` is true, narrow the task or increase the limit. An unknown
`--id` returns no matches. Check the chosen wrapper and its benchmark status
before following instructions. If nothing fits, continue without a skill.

The [retrieval comparison](../artifacts/research/2026-12-15/installed-skill-search/REPRODUCE.md)
measures how reading the full instructions affects the top three suggestions.
For a full replay with training data, run both retrieval studies from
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

The library reduces the number of shortcuts a client discovers. Browsing
can require extra reads. For a small set you use often, direct installation
can be simpler.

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
```

### Linux x86_64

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
```

### Read the result and open the installation

`export`, `verify` and `extract` report the collection commit, selected
skill and file counts, and the archive `sha256`. Retain the SHA-256 from
the original export and compare it with the `verify` report for any copy.
The ZIP also contains a manifest with the recorded source identities and
file digests. Verification checks the manifest, exact member sizes and
digests before installing. Path comparisons treat case differences and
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

Codex 0.173.0 and 0.174.0 discovered both package variants and their required
tool skills after Linux x86_64 extraction. The 0.174.0 control used local
discovery with networking disabled. Use the manifest's collection revision
to resolve citations outside an installation. When GitHub renamed an upstream
repository, the manifest keeps the catalog's `source_repo` and records the
GitHub name in `upstream_repo`.
[Client discovery controls](../artifacts/research/2026-12-04/evidence-index-and-link-report/controls.json) · [Earlier client controls](../artifacts/research/2026-12-02/stable-client-discovery/controls.json)

## Set up the providers for actual work

Apply Caveman on each task. Use source-bound CocoIndex Code before conceptual
repository navigation and Crawl4AI for web research where those scopes
apply. Record the search and crawl receipts from the relevant work.
[Mandatory tool policy](agent-tools.md)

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
