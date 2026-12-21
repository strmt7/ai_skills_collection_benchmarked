# Automatic validation setup

Run repository tooling on Windows x64 without installing Python or development
tools globally:

```powershell
.\dev.ps1 doctor
.\dev.ps1 python --version
.\dev.ps1 cocoindex check
.\dev.ps1 crawl4ai check
.\dev.ps1 codex
```

The validation profile provisions its complete tested toolset automatically.
Downloads and packages have pinned hashes. A portable PowerShell runtime, Python
environments, Git and shell tools, Node and the JDK stay in an owned cache for this
checkout. Windows PowerShell starts setup using managed APIs; the admitted portable
runtime compiles and runs the native helpers, including when temporary paths
contain spaces, apostrophes or Unicode. Setup requires
network access initially, checks actual readiness and reuses admitted installations.

No administrator access, global packages, persistent PATH changes, registry
registration, shell-profile edits or specific AI client are required. Existing
profiles are preserved when a missing or changed component needs recovery.
Concurrent setup requests share one installation.

The Windows installer verifies the uv archive and binary listed in
[the bootstrap manifest](manifest.json). Hosted workflows read the same exact
version from [uv.toml](uv.toml). Update both inputs together and verify the
development lock with the selected version.

uv 0.13.15 passed fresh setup and reuse in both managed Windows Python
profiles. Managed commands expose the owned package directory once, including
through Windows extended-length paths. The current Microsoft runtime notice
download was verified against its pinned SHA-256.
[Setup evidence](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/4da98c1c1674b321bcec5df0b16cbc3d0dd9de0a/artifacts/research/2026-12-13/uv-01315-managed/review.json)

Development commands default to a 4 GiB aggregate memory ceiling; the enclosing
PowerShell handoff permits 6 GiB and the first bootstrap hop permits 8 GiB.
The frontend assigns that first hop to an owned Windows job before it starts,
so terminating the frontend also stops bootstrap descendants. For an operation with a separately qualified
larger resource budget, put `--command-memory-gib 18` before `python`. The integer
range is 1–32 GiB. The selected command ceiling propagates through the handoff,
which retains at least 2 GiB of additional headroom. The first hop retains another
2 GiB. Limits are recorded in the diagnostics. First-hop records are retained
under the selected temporary directory in `ai-skills-frontend-<unique-id>`;
command and handoff records remain in the managed cache. This option applies
only to the `python` operation.

Development commands normally allow 64 concurrent processes. When you run
`tools/qualify_package_activation.py` or `tools/qualify_skill_inventory.py`
directly through the Python launcher, the limit rises to 124 to accommodate
the client's 120-process job. Inventory with `--check-discovery` keeps the
ordinary limit. Check `command-resources.json` for the selected ceiling.

Output and errors use standard PowerShell streams, so assignments, pipelines,
redirection and `Tee-Object` can consume the results. Native output is replayed
after the owned process finishes. The diagnostic files retain its exact bytes;
PowerShell formats the displayed output and error records.

These limits are ceilings, not memory reservations. The selected operation must
still check available host resources and enforce its own bounds. A nested 16 GiB
job cannot overcome a smaller enclosing job. Increasing the command ceiling
does not change an agent's or tool's separately declared memory, time or I/O
limits, and does not establish that a model can load or a benchmark can run.

`codex` provisions the pinned stable benchmark CLI from its official npm platform
package, its complete payload, source licenses and unmodified vendor model catalog,
checks its version, and returns its executable and runtime
read-root paths as JSON. It installs no Python environment or global application
and accepts no execution arguments. Use the returned paths for model-free
context qualification; model trials remain disabled until the complete runner
boundary is qualified. Provisioning the CLI does not authorize a model request.

The active package and complete payload are pinned in [codex.json](codex.json).
Codex 0.179.0 passed a fresh Windows x64 installation and cache reuse in a
relocated checkout. Each run verified all 47 files and three public resources.
Windows checks also covered scripted requests for direct and library
installations. In a full source checkout, see
`artifacts/research/2026-12-18/codex-0179-runtime/README.md` for the results.

The [0.169.0 CLI and 0.13.8 installer review](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/f14b7f2ce774b9878f4b6670cd3cb17af7a66bed/artifacts/research/2026-11-13/windows-pydicom-and-stable-tools/review.json)
records publisher integrity, nine native setup controls and Windows source,
pytest and grading-handoff checks. It also revokes two earlier candidate
claims that incorrectly relied on an echoed marker. These controls made no
real model requests. The earlier
[0.167.2 catalog review](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/f14b7f2ce774b9878f4b6670cd3cb17af7a66bed/artifacts/research/2026-11-13/native-vendor-catalog/review.json)
remains historical evidence, not current-version qualification.

The package is extracted with the admitted PowerShell runtime's managed tar
reader. Setup verifies every declared file and rejects missing, additional,
duplicate or linked members. The CLI profile does not require npm or a host
archive utility. Native controls verify fresh setup, reuse, helper and license
recovery, concurrent callers and refusal to execute agent arguments through
this provisioning operation. A version check alone does not establish working
agent tools; file-editing and image-reading controls remain part of runtime
qualification.

Temporary files use a separate owned directory in the operating system's
temporary location. Each operation records its location with the diagnostics.

The CLI defaults to this checkout's `.venv/cli` cache. Other bootstrap profiles
use Windows' local application-data location. Choose another writable location
with `--cache-root PATH` before the operation. Native
tools must support that location; readiness rejects a path where their helper
discovery fails. The script respects the host's execution policy.

Custom CLI caches must pass the native context and file-tool controls before
benchmark use. On the qualification host, identical admitted CLI bytes passed
those controls in the checkout cache but failed file-helper launches in an
external application-data cache. Those failures remain retained; the underlying
external-cache limitation is not established as repaired. A successful install
and version query do not qualify sandboxed agent execution at another location.

Source pins, complete licenses, runtime checks and private diagnostic records
support reproducible maintenance. Use the repository's development guide for
the full quality gates and [local code search instructions](../cocoindex-code/README.md). Component
qualification does not establish coding-agent benchmark gains or release readiness.

To qualify setup from a fresh cache, run `./tests/qualify_windows_bootstrap.ps1`
from the checkout. It checks installation, reuse, missing packages and tools,
concurrent callers, command arguments, process limits and preservation of an
unowned cache. The controls use a private Unicode temporary path and verify
recovery when a required PowerShell module is missing. They also cover
single-argument commands and Windows extended-path spelling for the engine. Records stay under `.venv/bootstrap-qualification/`; each run uses
a separate owned runtime cache. The [Windows setup workflow](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/f14b7f2ce774b9878f4b6670cd3cb17af7a66bed/.github/workflows/bootstrap.yml)
runs the same controls and retains their diagnostics. The code-search workflow
exercises automatic CocoIndex installation and retrieval. The
[crawler workflow](https://github.com/strmt7/ai_skills_collection_benchmarked/blob/f14b7f2ce774b9878f4b6670cd3cb17af7a66bed/.github/workflows/crawl4ai-provider.yml) checks source
builds, automatic setup, native browser controls and reuse. Each provider has
its own isolated profiles and verifies its complete declared runtime inputs.

For a CLI-only update, run
`./tests/qualify_windows_bootstrap.ps1 -Profile codex`. This selects the same
CLI installation, reuse, helper, license and vendor catalog recovery, argument refusal,
concurrent setup and default-cache controls without installing the validation
toolchain. The report records `qualification_profile: codex`; it does not
establish Python, Git, Node, JDK or provider readiness. The default `all` profile
and the setup workflow retain the complete qualification sequence.

The portable shell is pinned in `powershell.json` to Microsoft's stable Windows
x64 ZIP, its publisher-reported SHA-256 and every extracted file. No installation,
remoting or policy-registration scripts from that archive are run. Setup uses no
host PowerShell 7 installation, disables its update and telemetry checks in the
child process, and keeps module discovery and its analysis cache in the owned
installation. Handoff leaves the parent's environment unchanged and uses an
owned Windows job with an explicit executable path, bounded output and process
budgets. Noninteractive child shells use Windows' multi-threaded apartment mode.
Architecture admission uses the runtime's OS and process architecture APIs;
missing or incorrect inherited CPU environment variables do not determine it.

The initial Windows PowerShell stage loads `NativeSupervisor.dll` only after
checking its byte count, SHA-256 and `OwnedProcess.cs` source pin. It invokes no
legacy C# compiler; that compiler cannot reliably build under Unicode temporary
paths. The supervisor handles extended executable and output paths without
shortening the selected cache path.

After changing `OwnedProcess.cs`, rebuild from the checkout:

```powershell
./toolchains/bootstrap/build_supervisor.ps1
./toolchains/bootstrap/build_supervisor.ps1 -Check
```

The builder automatically admits the pinned portable shell and Microsoft's
.NET Framework 4.8 reference package into an owned cache. It uses the shell's
pinned Roslyn compiler and treats reference assemblies as metadata only. Two
independent compilations must produce identical bytes. `-Check` recompiles and
checks the tracked binary, source and build-input pins without changing them.
Native diagnostics remain in `.venv/supervisor-build/`. No installed SDK or
host PowerShell 7 is required. A missing or corrupt tracked seed must be restored
before rebuilding; ordinary setup rejects stale source or binary pins. The
reference package's MIT notice is retained in `FRAMEWORK-REFERENCES-LICENSE.txt`.
The internal `supervisor-build` provisioning profile accepts no development
commands or credential forwarding.

Development commands inherit no API credentials by default. When a command needs
one, select its existing environment variable explicitly before the operation:

```powershell
.\dev.ps1 --credential-env PROVIDER_TOKEN python tools/your_command.py
```

Repeat `--credential-env` for additional declared variables, up to 16. Only their
names enter the command line; values are passed to the selected development
process without printing them. Empty, malformed, duplicate and runtime-reserved
selections are rejected. These settings change neither the parent environment
nor persistent host configuration. Keep credentials out of scripts and reports.
