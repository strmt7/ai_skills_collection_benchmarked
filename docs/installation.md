# Install and use a skill

You can [browse the catalog](catalog/index.md) without installing the Python
tooling. Each entry links to its locked source, bundled resources and recorded
evidence. Catalog inclusion does not establish compatibility with your agent or
successful execution in your environment.

## Get a local copy

Clone the collection into a directory you choose:

```powershell
git clone https://github.com/strmt7/ai_skills_collection_benchmarked.git
cd ai_skills_collection_benchmarked
```

Keep the repository structure intact. Agent-ready entrypoints and maintained
overlays contain relative links to resources, provenance and the agent-tool
policy. Copying a `SKILL.md` file alone can break those links.

## Choose a skill

1. Find your task in the [catalog](catalog/index.md) or
   [selected skills](selected-skills.md).
2. Read the skill's requirements, licence and evidence. Check the required
   operating system, runtime, external service and data access.
3. Choose the locked [source mirror](../included/skills/README.md) for the
   original instructions, or an explicitly documented repaired/maintained
   overlay when its tested scope fits your task. The original mirror remains
   available for comparison.

Check the [documented skill limitations](skill-limitations.md) for your
selected skill and follow its linked reviews before using it.

## Load it in your agent

For an agent that accepts local skill folders, use that agent's documented
configuration to point to the selected folder in your clone. For a file-reading
agent, provide the selected `SKILL.md` path and ask it to read linked resources
as needed. Compact starting points are under
[agent-ready skills](../included/agent-ready/README.md). Their folder names
match the Agent Skills names. Keep the checkout together so each entrypoint can
resolve its mirror, benchmark guide and mandatory tool instructions.

Agents using this collection must follow the
[mandatory agent tools](agent-tools.md): Caveman for every task, source-bound
CocoIndex Code before conceptual repository navigation, and Crawl4AI for web-page
research. Keep the local policy and all linked resources accessible. Tool setup
and actual execution receipts are required where those scopes apply; installing
a skill or copying an entrypoint does not prove compliance.

### Export a portable installation

From the collection checkout, export one or more catalog IDs into a new ZIP.
Find each ID on the skill's catalog page. The Windows launcher prepares the
export tool and its dependencies using the collection's locked setup.

```powershell
$package = Join-Path $env:TEMP 'ai-skills-package.zip'
.\dev.ps1 python tools/package_skills.py export --skill '<catalog-id>' --output $package
.\dev.ps1 python tools/package_skills.py verify $package
```

Repeat `--skill` for each additional ID. The exporter records the current
Git revision and the upstream commit and digests for each selected skill.
Retain the output SHA-256 to verify a copy before extraction.

```powershell
$installation = Join-Path $env:TEMP 'ai-skills-installation'
.\dev.ps1 python tools/package_skills.py extract $package --destination $installation
```

On Linux x86_64, export and verify a package with the Linux CPU CocoIndex tools
from a locked development environment. Use a new destination for extraction.
[Locked development setup](development.md#set-up-validation-from-a-fresh-clone)

```sh
python3 tools/package_skills.py export --linux-cocoindex --skill '<catalog-id>' --output ai-skills-package.zip
python3 tools/package_skills.py verify ai-skills-package.zip
python3 tools/package_skills.py extract ai-skills-package.zip --destination ai-skills-installation
```

The extracted `README.md` gives the Linux setup and search commands. The
provider installs in the extracted package, and search binds to a separately
selected Git project. Page research requires an admitted Crawl4AI provider.

Add `--maintained` to export the maintained instructions for each selected
catalog ID. Each ID must have a committed maintained package. The ZIP keeps the
package's relative resource paths, original instructions, and recorded license
notice. The manifest identifies the exact collection and source revisions and
marks the maintained instructions as unbenchmarked. For citations to research
outside the installed directory, use the collection revision in the manifest.
Use the same `verify` and `extract` commands.

Codex 0.173.0 discovered the selected skills and mandatory tools in both
variants after extraction on Linux x86_64. Open the extracted directory as
the workspace. The tested packages contained no Git directory.
[Native discovery results](../artifacts/research/2026-12-02/stable-client-discovery/controls.json)

`extract` verifies the archive while installing it into a new directory. On
Linux it preserves executable permissions from the package. Open the directory
in an agent that discovers `.agents/skills`, or provide the extracted `SKILL.md`
path to your agent.
Keep the package together so the agent can read the source material and
mandatory policy. The extracted `README.md` explains provider setup.
On Windows x64, the included launcher provisions missing mandatory tools
using isolated caches. To move an installation, extract the ZIP at its new
location and allow the launcher to prepare caches for that location.

### Set up the required providers

On Windows x64, the required providers have automatic setup entrypoints:

Use CocoIndex Code's `--root` option to search the project where you apply a
skill. The provider stays in this collection clone, while the selected project's
index and search receipts stay under its own `.venv`. See
[searching another project](../toolchains/cocoindex-code/README.md#search-another-project).

```powershell
.\dev.ps1 cocoindex check
.\dev.ps1 crawl4ai check
```

Run the command for the operation you need. Missing Python, native libraries,
packages and the matching model or browser install into owned isolated caches
from verified, locked inputs. Setup needs network access and preserves global
packages, persistent PATH, registry settings and other applications' providers.
If a provider fails verification, setup creates a fresh profile and retains
earlier profiles and failure diagnostics. A failed download or readiness check
remains an error, with diagnostics to investigate.

For actual searches and page captures, follow the
[local CocoIndex guide](../toolchains/cocoindex-code/README.md) and
[Crawl4AI guide](../toolchains/crawl4ai/README.md). Their `check` commands verify
installation; they do not replace the search or crawl receipts required for
relevant agent work.

On Linux x86_64, manage and reuse a Crawl4AI profile with the qualified Linux
wheel and CPython 3.13.18. A cached setup can run offline. Use the same
artifacts to recreate the profile after moving it.
[Linux Crawl4AI setup](../toolchains/crawl4ai/README.md#install-and-use-on-linux-x86_64)

Run a small task in your actual agent environment and inspect its output before
depending on broader behaviour. [Read the evidence guide](coverage.md) to
distinguish packaging checks, component tests and agent trials.

## Requirements and troubleshooting

Host-agnostic means no fixed machine, username, installation path or AI client.
Each component keeps its documented operating-system requirements. Crawl4AI
and local CocoIndex have separate Windows x64 and Linux x86_64 setup paths.
Refer to each skill's own requirements for its supported environments.
[Crawl4AI](../toolchains/crawl4ai/README.md) · [Local CocoIndex](../toolchains/cocoindex-code/README.md)

If a resource link fails, open the skill from the intact clone. If a required
provider is missing or stale, follow [the tool setup policy](agent-tools.md)
and restore it before dependent work. Keep other projects' provider registrations
and caches intact.

For changes to this collection, use the separate
[contributor guide](../CONTRIBUTING.md) and
[development setup](development.md), including reproducible regeneration and
all local quality gates.
