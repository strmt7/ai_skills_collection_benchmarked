# Crawl4AI research provider

The provider uses **0.9.6+catalog.portable1**, built from the published
[Crawl4AI 0.9.6 release](https://github.com/unclecode/crawl4ai/releases/tag/v0.9.6).
The downstream version identifies this collection's portable adaptations.

## Install and use

From an intact clone on **Windows x64**:

```powershell
./dev.ps1 crawl4ai check
./dev.ps1 crawl4ai crawl --check-robots --url https://docs.crawl4ai.com/core/browser-crawler-config/ --output .venv/research/config.native.json --metadata .venv/research/config.metadata.json
```

Missing dependencies install automatically. No preinstalled Python, Python
launcher, browser, package manager or AI client is required. The frontend admits
CPython **3.13.18**, its app-local native runtime, the complete hashed package
graph and the matching **Playwright 1.65.2 / Chromium 159.0.8154.6** payloads.
It does not change global packages, persistent PATH, registry, shell profiles or
another repository's provider. Foundation downloads use an owned OS cache;
provider profiles, browsers and diagnostics stay inside this clone's `.venv`.

Setup builds the admitted wheel, installs dependencies normally, and verifies
all 87 provider files, the exact distribution graph and all 596 browser/support
files. The browser pins were measured from complete publisher ZIP payloads;
they are not independent publisher signatures. Native controls and actual
headless-browser controls must pass before the active profile is published.
Patchright remains a package dependency; ordinary research uses Playwright's
browser. Their browser revisions differ and cannot be substituted.

Subsequent commands verify and reuse the admitted profile. Missing or modified
dependencies trigger a new isolated installation under an exclusive setup lock.
The previous profile and failure evidence are preserved. An interrupted download,
wrong platform or failed qualification reports the exact failure; it does not
change host policies or install an unqualified alternative. See the
[foundation setup guide](../bootstrap/README.md) for cache selection.

A capture checks actual browser processes, disclosed automation and the temporary
profile. Retain and read the native result before accepting a source; metadata
starts with `scope_reviewed: false`. Failures retain native results and process
diagnostics without retry or fallback. Setup controls qualify the crawler,
not an external page or coding-agent improvement.

The [Windows qualification](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/f14b7f2ce774b9878f4b6670cd3cb17af7a66bed/artifacts/research/2026-11-25/portable-crawl4ai-096/review.json)
records the browser payloads, package build, automatic install and interrupted
setup recovery for this release.

For explicit profile management, the admitted CPython 3.13.18 interpreter can run
`tools/crawl4ai_tool.py --home .venv/agent-tools/<name> setup`, then `check` or
`crawl`. The automatic frontend manages its own profiles and rejects `--home`.
Browser caches and host-specific receipts must remain outside Git.

## Install and use on Linux x86_64

Use the full repository checkout for these Linux commands. The portable ZIP
omits the Linux crawler setup scripts and profile.

Use CPython 3.13.18, the [pinned uv release](../bootstrap/uv.toml),
the qualified Linux wheel, and the system libraries Chromium needs. The default
profile lives in `.venv/agent-tools/crawl4ai-linux`. Supply `--home PATH`
before the operation to select another dedicated directory.

To prepare the wheel, download the exact source archive named in the source
pin and set `CRAWL4AI_SDIST` to its path. Select a new stage. The builder checks
the licensed source adaptation, installs the complete build lock, and verifies
the resulting wheel before printing its path. With a warmed build cache, supply
`--offline --uv-cache PATH` to build offline. [Source pin](source.json) · [Build evidence](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/4da98c1c1674b321bcec5df0b16cbc3d0dd9de0a/artifacts/research/2026-12-02/linux-wheel-builder/controls.json)

```bash
python3.13 tools/build_crawl4ai_wheel_linux.py --archive "$CRAWL4AI_SDIST" --stage .venv/crawl4ai-wheel
```

Set `CRAWL4AI_WHEEL` to the verified wheel path. Use new destinations for each
native result and its metadata.

```bash
python3.13 tools/setup_crawl4ai_linux.py setup --wheel "$CRAWL4AI_WHEEL"
python3.13 tools/setup_crawl4ai_linux.py check
mkdir -p .venv/research
python3.13 tools/setup_crawl4ai_linux.py crawl --url https://docs.python.org/3/library/venv.html \
  --output .venv/research/python-venv.native.json --metadata .venv/research/python-venv.metadata.json
```

Cold setup can fetch the pinned runtime dependencies and official headless
browser. To install offline, supply `setup --offline --wheel PATH
--browser-cache PATH --uv-cache PATH` with the complete cached dependencies
and pinned Playwright payload. Reuse an admitted profile with `setup --offline`.
Setup verifies the private runtime and browser files and launches Chromium
before it activates a new profile. For a profile that moved to another path,
run setup with the original artifacts to recreate its virtual environment.
Failed replacement attempts retain the prior profile and active receipt.
[Linux profile](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/4da98c1c1674b321bcec5df0b16cbc3d0dd9de0a/toolchains/crawl4ai/linux.json) · [Native setup and recovery controls](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/4da98c1c1674b321bcec5df0b16cbc3d0dd9de0a/artifacts/research/2026-12-02/linux-crawler-setup/controls.json) · [System browser dependencies](https://playwright.dev/python/docs/browsers#install-system-dependencies)

## Source adaptation

The adaptation fixes Windows no-follow downloads, a conflicting `fit_html`
property that breaks native failure JSON, and an automation-hiding browser flag
that was active even with `enable_stealth=False`. Original upstream archives and
catalog skill mirrors remain unchanged. The download helper has an explicit
Apache-2.0 license from its pinned source; its copyright, full license and source
URL are preserved in `vendor/`, `source.json` and `CATALOG_BUILD_NOTICE.txt`.
Every modified upstream file also carries its own change notice. Earlier
portable3 source pins and native results remain recorded separately.

## Reproduction and checks

The [native CI workflow](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/f14b7f2ce774b9878f4b6670cd3cb17af7a66bed/.github/workflows/crawl4ai-provider.yml) downloads
the exact sdist, prepares two independent adaptations, installs the complete
hashed build graph normally, and requires both wheels to match the qualified
SHA-256 in `source.json`. No post-install source patching is used. The workflow
then installs complete original and repaired dependency graphs normally, runs
`pip check`, verifies all 87 repaired runtime source files, and uploads results
from the same 20 native consumer controls against each package. Original
failures are retained as measurements; repaired failures fail the workflow.

`prepare_crawl4ai_source.py` accepts an existing archive and a new workspace
`.venv` stage, or `--check` to verify a stage without replacing it.
`verify_crawl4ai_wheel.py` admits exact wheel bytes and generates a local install
lock replacing only the original Crawl4AI record. The version-controlled
`requirements.txt` retains public upstream coordinates for advisory services.
The runtime, build and bootstrap records are tracked by Dependabot. Windows
uses the original qualified pins. Linux uses the shared runtime lock with a
different admitted wheel and browser inventory. Paths come from the current
checkout and explicit arguments. The Linux component replay takes an existing
wheel and verifies its derived installation lock. [Linux component replay](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/4da98c1c1674b321bcec5df0b16cbc3d0dd9de0a/artifacts/research/2026-12-02/linux-crawler-admission/reproduce.py)

The complete Windows graph uses current compatible releases. Patchright 1.64.4
requires `pyee<15,>=13`, which resolves to 14.0.0. Crawl4AI 0.9.6 requires
`xxhash~=3.4` and `snowballstemmer~=2.2`, which resolve to 3.8.2 and 2.2.0.
For earlier major-version resolution failures, see the
[resolver review](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/f14b7f2ce774b9878f4b6670cd3cb17af7a66bed/artifacts/research/2026-10-25/crawl4ai-dependency-pr-review.json).

**Build isolation matters:** upstream `setup.py` clears the cache under
`CRAWL4_AI_BASE_DIRECTORY`, a different spelling from `CRAWL4AI_BASE_DIRECTORY`.
Do not build against a personal profile or shared cache. CI confines both to a
new job-owned tree and verifies that a separate profile cache survives.
The preparation tool does not execute source, install packages or modify a
provider. Building wheels executes reviewed upstream/build-tool code.

## Research policy and limits

Browser research still requires the [mandatory tool policy](../../docs/agent-tools.md),
an isolated admitted runtime and actual native crawl receipts. The 20 CI controls
exercise package contracts. Separate Windows tests exercised eight native
headless-browser controls and nine NLTK controls, and captured three official
pages. Local Linux qualification covers fresh offline setup, browser download,
profile reuse and recreation after relocation, and a public page capture.
[Linux setup replay](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/4da98c1c1674b321bcec5df0b16cbc3d0dd9de0a/artifacts/research/2026-12-02/linux-crawler-setup/reproduce.py)

The example above enforces `robots.txt`. Without the flag the launcher uses
advisory mode. Both managed commands support `--check-robots`. The capture receipt
records the selected mode in `strict_policy.robots`. Both modes honor HTTP access denials.
Captures use TLS verification, Chromium sandbox opt-in, `enable_stealth=False`,
an identifying user agent, a temporary profile and bounded deadlines. The launcher
disables external LLMs, retries and fallback. A live check must
show `navigator.webdriver === true` and no automation-hiding flags. Setting a
configuration boolean alone did not establish this in the unmodified package.
Do not launch the optional stealth mode during research; CI only checks its
argument-generation contract.

Full `CrawlResult.model_json_schema()` remains unsupported for the arbitrary
`SSLCertificate` type. The native evaluator records that separate capability
failure. Valid result and failure JSON are supported by the repaired contracts.
Component controls measure provider behavior; they do not measure coding-agent
efficacy or establish an advantage over an unskilled agent.

This product includes software developed by UncleCode (https://x.com/unclecode)
as part of the Crawl4AI project (https://github.com/unclecode/crawl4ai).
