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

Some reviewed instructions have known limitations:

- The Biopython sequence reference can leave qualities and feature coordinates
  unchanged during reversal and assumes automatic gzip decoding. A
  [record I/O repair](../included/repaired/skills/by-category/science-research-data-analysis/latest-release-community/biopython-record-io/SKILL.md)
  covers selected transformations. [See the controls and limits](research-biopython-record-io.md).

- The pinned verification skill can report a failed command as successful after
  piping its output. The experimental [verification overlay](../included/improved/skills/verification-loop-shell-status/SKILL.md)
  distinguishes native PowerShell statuses and cmdlet errors; [see the shell controls](research-powershell-exit-status.md).
  It has not been evaluated in an agent trial.
- The pinned evaluation-harness skill treats pass@k as a reliability trend.
  The experimental [evaluation overlay](../included/improved/skills/eval-harness-integrity/SKILL.md)
  adds native score verification and distinguishes task weighting, any-of-k and
  all-of-k. The [research review](research-evaluation-and-resumption.md) records
  the metric controls. The [runtime-origin review](research-native-runtime-origins.md)
  covers imported code, unchanged-input headroom and the limits of the evidence.
- The experimental [checkpoint overlay](../included/improved/skills/strategic-compact-resume/SKILL.md)
  records job ownership and current evidence so a resumed agent can distinguish
  a slow observation from a finished run. [See the same research review](research-evaluation-and-resumption.md).
- The pinned Claude instruction generator requires a retired external model and
  imposes a fixed line limit. The experimental [current-agent alternative](../included/improved/skills/claude-md-generator-current/SKILL.md)
  uses project evidence and documents Claude's import behavior. [See the review](research-claude-md-generator.md).
- The pinned GitHub Actions generator lists unsupported input types for
  reusable workflows. The experimental [workflow-call input overlay](../included/improved/skills/workflow-call-inputs/SKILL.md)
  distinguishes reusable and manual-dispatch inputs. [See the controls](research-workflow-call-inputs.md).
- Its Node setup example can skip npm installation after restoring only the
  package cache. The [npm cache repair](../included/repaired/skills/by-category/devops-cloud-operations/latest-release-devops/npm-cache-install/SKILL.md)
  keeps installation unconditional. [See the component review](research-npm-cache-install.md).
- Yarn 4: the [Yarn cache repair](../included/repaired/skills/by-category/devops-cloud-operations/latest-release-devops/yarn-cache-install/SKILL.md)
  covers locked installation after cache restoration. [See the component review](research-yarn-cache-install.md).
- pnpm 12: the [pnpm cache repair](../included/repaired/skills/by-category/devops-cloud-operations/latest-release-devops/pnpm-cache-install/SKILL.md)
  installs the locked project after restoring its store. [See the component review](research-pnpm-cache-install.md).
- The pinned clarification skill can require repeated confirmation after the
  user has already authorized proceeding. The experimental
  [clarification overlay](../included/improved/skills/clarify-when-needed/SKILL.md)
  narrows that rule; it has not been evaluated in an agent trial.
- The locked Polars skill uses arguments removed in Polars 2 and includes a
  filter-before-aggregation example with different semantics. The
  [lazy-query overlay](../included/repaired/skills/by-category/science-research-data-analysis/latest-release-community/polars-lazy-queries/SKILL.md)
  covers selected corrected cases. [See the dataframe compatibility review](research-dataframe-compatibility.md).
- The locked Dask `sorted=True` index example assumes pre-sorted data. The
  [index overlay](../included/repaired/skills/by-category/science-research-data-analysis/latest-release-community/dask-index-queries/SKILL.md)
  covers selected unsorted inputs. Vaex 4.19 has Python and Dask version
  constraints; its [statistics overlay](../included/repaired/skills/by-category/science-research-data-analysis/latest-release-community/vaex-delayed-statistics/SKILL.md)
  corrects selected delayed-execution guidance. [See the tested scope](research-dataframe-compatibility.md).
- The locked Zarr Python skill has version-specific API errors. The
  [Zarr basics overlay](../included/repaired/skills/by-category/science-research-data-analysis/latest-release-community/zarr-python-basics/SKILL.md)
  covers selected array operations; [see the review](research-zarr-python.md).
- The locked FlowIO examples misuse its writer arguments and describe gain
  scaling incorrectly for the tested case. The [FCS basics overlay](../included/repaired/skills/by-category/science-research-data-analysis/latest-release-community/flowio-fcs-basics/SKILL.md)
  covers selected read/write behavior. [See the component review](research-flowio-fcs.md).
- The pinned AnnData skill incorrectly says backed-mode metadata changes are
  saved automatically. The [AnnData I/O overlay](../included/repaired/skills/by-category/science-research-data-analysis/latest-release-community/anndata-io/SKILL.md)
  covers selected 10x readers and metadata writes. Its [component controls](../artifacts/repaired-skill-readiness/anndata-io-v2/qualification.json)
  use pinned dependencies and synthetic inputs; [the I/O review](research-anndata-10x.md)
  explains the remaining limits and other known issues. The separate [general I/O overlay](../included/repaired/skills/by-category/science-research-data-analysis/latest-release-community/anndata-general-io/SKILL.md)
  covers selected generic matrix, Excel, HDF5 element and backed-collection operations.
- The pinned Scanpy workflow labels a log-normalized snapshot as raw counts and
  plots Leiden labels before creating them. The [counts and clustering overlay](../included/repaired/skills/by-category/science-research-data-analysis/latest-release-community/scanpy-counts-clustering/SKILL.md)
  covers these cases; [the review](research-scanpy-workflow.md) describes its tested scope.
- The pinned scvi-tools skill applies its count-input advice to all models. The
  [model-input overlay](../included/repaired/skills/by-category/science-research-data-analysis/latest-release-community/scvi-model-inputs/SKILL.md)
  distinguishes SCVI and SysVI; [the review](research-scvi-model-inputs.md) explains the evidence and limits.
- The pinned CELLxGENE Census skill misreads summary counts and averages only
  stored sparse entries. The [summary and mean overlay](../included/repaired/skills/by-category/science-research-data-analysis/latest-release-community/cellxgene-census-summary-and-mean/SKILL.md)
  covers these operations; [the review](research-cellxgene-census.md) explains its scope
  and a separately tested AnnData-to-SOMA version incompatibility.
- The pinned Census ML examples use a removed loader. The [streaming overlay](../included/repaired/skills/by-category/science-research-data-analysis/latest-release-community/cellxgene-census-ml-streaming/SKILL.md)
  shows the replacement API; its [review](research-cellxgene-census.md#streaming-data-for-machine-learning)
  describes the component test and its limits.
- With GNU Make 4.4.1, the pinned Makefile generator's selective `.NOTPARALLEL`
  example does not serialize the named target recipes. The [parallelism overlay](../included/repaired/skills/by-category/coding-refactoring-repository-automation/latest-release-devops/makefile-parallelism/SKILL.md)
  covers explicit ordering and invocation-wide serialization. [See the controls](research-makefile-parallelism.md).
- The pinned DOCX skill's global npm installation does not necessarily make the
  library importable by a local script. [See the portability control](research-docx-portability.md).
- The bundled LibreOffice helper in the DOCX, PPTX and XLSX skills fails to
  start on the tested Windows Python runtimes. [See the shared-helper control](research-office-helper-windows.md).
- The pinned PDF skill's metadata example fails without an information
  dictionary, and its image example does not always produce JPEGs. [See the tested cases](research-pdf-metadata.md).
- Several text examples in the pinned theme showcase have low contrast.
  [Review the measured colors](research-theme-contrast.md) before applying a theme.
- The pinned infographic exporter can report success without producing an SVG
  when its converter is missing. [See the export control](research-infographic-export.md).

- The pinned XLSX helpers can misreport simulated timeouts and literal error
  text. [See the recalculation controls](research-xlsx-recalculation.md).
- The pinned docs-from-code fallbacks can miss or misidentify routes, and the
  TypeScript fallback failed to start in the tested environment. A
  [Python source inventory](../included/repaired/skills/by-category/documents-spreadsheets-presentations/reddit-verified-gtm-registry/docs-from-code-python-inventory/SKILL.md)
  addresses selected Python cases; its results still need source and runtime
  verification. [See the extractor controls](research-docs-from-code.md).
- Eight skills hardcode a retired Gemini model; one more names it while allowing
  an alternative. [See the model review](research-retired-gemini-model.md).
- One Google image-skill example names a shut-down preview model; the related
  OpenRouter ID is a separate provider entry. [See the image-model review](research-gemini-image-lifecycle.md).
- The ComfyUI skill recommends a retired Anthropic model while allowing a
  different model choice. [See the model review](research-comfyui-model-lifecycle.md).
- The design skill's local searches and HTML renderer can report success when
  required input is missing. A [local-search repair](../included/repaired/skills/by-category/documents-spreadsheets-presentations/latest-release-creative/ckm-design/SKILL.md)
  is available; the brief generator and renderer remain unchanged. [See the tested cases](research-design-search.md).
- The testing-workflow skill's Jest threshold example uses an unrecognized
  option. A [testing-workflow repair](../included/repaired/skills/by-category/testing-qa-benchmarking/selected-structure-reference/tdd-workflow-everything-claude-code/SKILL.md)
  corrects it. [See the tested cases](research-tdd-jest-configuration.md).
  An [experimental revision](../included/improved/skills/tdd-workflow-current/SKILL.md)
  also explains how to distinguish a meaningful failing test from a setup error.
  [See the control and its limits](research-tdd-red-phase.md).
- The pull-request explanation skill can miss later changes when it reads only
  the start of a large diff. A [review-scope overlay](../included/repaired/skills/by-category/coding-refactoring-repository-automation/reddit-verified-gtm-registry/explain-this-pr/SKILL.md)
  makes incomplete coverage explicit. [See the control](research-explain-this-pr.md).

- The E2E skill can register its response wait too late. An [E2E repair](../included/repaired/skills/by-category/testing-qa-benchmarking/selected-structure-reference/e2e-testing/SKILL.md)
  addresses the ordering. [See the timing controls](research-e2e-response-order.md).
  The broader [maintained E2E candidate](../included/improved/skills/e2e-testing-current/SKILL.md)
  also covers business readiness, observable HTTP errors and owned test resources.
  The [Windows browser controls](../artifacts/research/2026-11-25/ecc-testing-requalification/review.json)
  check whether a delayed response can overwrite newer results in the UI.
  Agent efficacy remains unbenchmarked.

- For Bun projects, use the [maintained Bun runtime skill](../included/improved/skills/bun-runtime-current/SKILL.md) to verify the
  lockfile, runtime and test behavior. The [Windows and Linux controls](../artifacts/repaired-skill-readiness/bun-runtime-v2/review.json) tested Bun 1.4.5.

- The maintained [local web app testing skill](../included/improved/skills/webapp-testing-current/SKILL.md)
  includes a tested Playwright server configuration and an instance check.
  The [lifecycle controls](../artifacts/research/2026-11-25/webapp-managed-service/review.json)
  cover occupied endpoints, startup output, timeouts and cleanup on Linux.

- The Playwright skill executor replaces the caller’s module search path. A
  [maintained executor](../included/repaired/skills/by-category/testing-qa-benchmarking/latest-release-browser-automation/playwright-skill/SKILL.md)
  preserves it. [See the tested cases](research-playwright-executor.md).

- The Makefile generator can lose required PIC flags and ignore shared-link
  settings. A [C generator repair](../included/repaired/skills/by-category/coding-refactoring-repository-automation/latest-release-devops/makefile-generator-c/SKILL.md)
  covers C executables and Linux ELF libraries. [See the build controls](research-makefile-generator-c.md).

- Its C++ scaffold drops compiler runtime flags during linking and assumes an
  executable implements `--test`. The [maintained C++ overlay](../included/improved/skills/makefile-generator-cpp/SKILL.md)
  preserves the link contract and uses actual project tests. Its optional
  scaffold supports flat `.cpp`/`.cc`/`.cxx` sources; Windows qualification covers
  file generation, while Linux controls exercise compilation and rebuilding.
  [See the qualified scope and remaining work](../artifacts/research/2026-11-13/makefile-cpp/review.json).

- Its Go wrapper can retain an old executable after an embedded resource changes
  or disappears. The [Go instruction repair](../included/repaired/skills/by-category/coding-refactoring-repository-automation/latest-release-devops/makefile-generator-go/SKILL.md)
  delegates dependency discovery and caching to Go and preserves real test
  failures. [See the native controls and setup limitations](../artifacts/research/2026-11-13/makefile-go/review.json).
  Agent efficacy remains unbenchmarked; native Windows execution is unqualified.

- Its Python/Java/generic wrappers can clean dependency caches, miss changed
  classpath inputs or report success without executing tests. The
  [project-wrapper instruction repair](../included/repaired/skills/by-category/coding-refactoring-repository-automation/latest-release-devops/makefile-generator-project-wrappers/SKILL.md)
  preserves the actual project tools and distinguishes real work from scaffolds.
  [See the verified behavior and limits](../artifacts/research/2026-11-13/makefile-project-wrappers/review.json).
  These Linux component controls do not establish native Windows language setup
  or agent performance gains.

- The shell generator's bundled checks do not validate the generated output,
  and its Bash template is not a POSIX `sh` scaffold. A [shell-generation repair](../included/repaired/skills/by-category/devops-cloud-operations/latest-release-devops/bash-script-generator/SKILL.md)
  addresses both issues. [See the component controls](research-bash-generator.md).

- The Next.js skill overlooks version-specific bundler and cache behavior. The
  experimental [cache-aware overlay](../included/improved/skills/nextjs-turbopack-cache/SKILL.md)
  and [package controls](research-next-cache-defaults.md) cover selected releases.
  The [earlier 16.4.3 repair](research-next-turbopack.md) remains available.

- The Anthropic API skill contains an older model table and default. [Review the
  current-source comparison](research-anthropic-api.md) before selecting a model.

- A [source comparison](research-anthropic-upstream.md) records upstream changes
  for all 17 pinned Anthropic skills; it does not qualify the changed files.

- The pinned Azure Pipelines basic example assumes a specific npm test flag and allows lint failure. A [Node CI overlay](../included/repaired/skills/by-category/cloud-azure-microsoft-sdks/latest-release-devops/azure-pipelines-node-ci/SKILL.md) covers a tested native-test-runner case. [See the review and limits](research-azure-pipelines-node.md).

- The pinned Azure Pipelines syntax component accepts tested bare sequence entries. A [limited sequence preflight](../included/repaired/skills/by-category/cloud-azure-microsoft-sdks/latest-release-devops/azure-pipelines-sequence-preflight/SKILL.md) identifies those shapes without claiming Azure schema validation. [See the controls and limits](research-azure-pipelines-syntax.md).

  - The five pinned Event Hubs skills have selected batching, checkpointing or
    package-compatibility limitations. Maintained examples address the tested
    [.NET batching](../included/repaired/skills/by-category/cloud-azure-microsoft-sdks/official-vendor-reference/azure-eventhub-dotnet-batching/SKILL.md),
    [Java batching](../included/repaired/skills/by-category/cloud-azure-microsoft-sdks/official-vendor-reference/azure-eventhub-java-batching/SKILL.md),
    [synchronous Python checkpointing](../included/repaired/skills/by-category/cloud-azure-microsoft-sdks/official-vendor-reference/azure-eventhub-python-checkpoint/SKILL.md),
    [TypeScript checkpoint callbacks](../included/repaired/skills/by-category/cloud-azure-microsoft-sdks/official-vendor-reference/azure-eventhub-ts-checkpoint/SKILL.md),
    and [Rust batching](../included/repaired/skills/by-category/cloud-azure-microsoft-sdks/official-vendor-reference/azure-eventhub-rust-batching/SKILL.md)
    cases. [See the family review](research-azure-event-hubs.md).

  - The pinned Azure AI Projects .NET skill describes older SDK guidance. A
  [stable Foundry example](../included/repaired/skills/by-category/cloud-azure-microsoft-sdks/official-vendor-reference/azure-ai-projects-dotnet-stable/SKILL.md)
  covers prompt-agent creation for the tested SDK versions. [See the version and compilation review](research-azure-ai-projects-dotnet.md).

- The pinned slides template can advance when Space is pressed on its focused previous button.
  A [maintained template](../included/repaired/skills/by-category/documents-spreadsheets-presentations/latest-release-creative/ckm-slides/SKILL.md)
  addresses tested navigation, scrolling and reduced-motion cases. [See the controls and limits](research-slides-keyboard.md).

- The pinned Anthropic frontend skill uses broad aesthetic rules. [See the
  accessibility and upstream review](research-anthropic-frontend.md).

These examples are not an exhaustive review of the catalog.
The [upstream tree inventory](research-upstream-skill-trees.md) identifies
selected source changes that still require review before adoption.
The [scientific source provenance review](research-scientific-provenance.md)
records an author notice and a later license declaration for one skill.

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

Run a small task in your actual agent environment and inspect its output before
depending on broader behaviour. [Read the evidence guide](coverage.md) to
distinguish packaging checks, component tests and agent trials.

## Requirements and troubleshooting

Host-agnostic means no fixed machine, username, installation path or AI client.
Each component keeps its documented operating-system requirements. The qualified
[Crawl4AI](../toolchains/crawl4ai/README.md) and
[local CocoIndex](../toolchains/cocoindex-code/README.md) providers support Windows x64.
Catalog-validation CI also exercises Linux; that does not port the Windows
provider or certify every mirrored skill on Linux.

If a resource link fails, open the skill from the intact clone. If a required
provider is missing or stale, follow [the tool setup policy](agent-tools.md)
and restore it before dependent work. Keep other projects' provider registrations
and caches intact.

For changes to this collection, use the separate
[contributor guide](../CONTRIBUTING.md) and
[development setup](development.md), including reproducible regeneration and
all local quality gates.
