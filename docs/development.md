# Develop and validate the collection

Use this guide to set up a development environment, validate a change and
regenerate the catalog. For skill selection and client setup, use the
[installation guide](installation.md). Follow the repository's
[source-bound workflow](../AGENTS.md#communication-and-execution-efficiency)
and use focused checks before running the pre-publication gates on a frozen
batch. [Pre-publication gates](../CONTRIBUTING.md#quality-gates-must-pass-before-push)

## Supported validation environments

The main offline matrix uses Python 3.11.18, 3.12.16, 3.13.18 and 3.14.11 on
Linux, plus 3.14.11 on Windows. The Ruff job uses Python 3.14.11. Mypy uses
all four series. Specialized jobs declare their own interpreter versions.
Native controls in the main matrix use Node 26.13.1. On Windows, use the
active environment's `Scripts/python.exe` for commands shown with `python3`.

CocoIndex Code and Crawl4AI have separate qualified Windows x64 and Linux
x86_64 configurations. Check the provider instructions for the native model,
browser and runtime requirements. Live services, GPUs, devices and installed
agents require their own qualification. [CocoIndex Code](../toolchains/cocoindex-code/README.md) · [Crawl4AI](../toolchains/crawl4ai/README.md)

Use explicit encoding when running a Python tool in isolated mode. For tools
that need UTF-8 mode, pass `-I -X utf8 -B`. Isolated mode bypasses Python
environment variables such as `PYTHONUTF8`.

## Set up validation from a fresh clone

Use a native checkout for each operating system. If you run Linux checks
under WSL, clone into the Linux filesystem. A Windows mount can report
every file as executable. The catalog checks compare those permissions
against the recorded Git modes, so the same revision can fail there.
For a reported mismatch, compare `git ls-files --stage -- <path>` with
`stat -c %a -- <path>` in Linux. A regular file recorded as `100644`
must have no execute bits. Preserve the mirror and recheck in a native
checkout before diagnosing source drift.

### Windows x64 managed setup

The launcher provisions the qualified Python, uv, Git, Node and JDK tools
into an owned cache and supplies the verified paths to child processes.
Use its private temporary directory for the full suite. Git fixtures need
that separation to avoid finding the collection as a parent repository.

```powershell
.\dev.ps1 doctor
.\dev.ps1 python --version
```

For large runs, choose an existing private scratch directory on a volume
with enough space. Set `TEMP` and `TMP` in the launching process to put
temporary work there. Keep the existing tool cache if it still verifies.
For a new installation, `.\dev.ps1 --cache-root $cacheRoot doctor` selects
a writable cache location. Reuse that option for subsequent commands.
Changing the cache root can download another toolchain. It does not move
the temporary directory, container storage or controller evidence.
See [cache and CLI qualification](../toolchains/bootstrap/README.md)
before changing an admitted setup.

The readiness probe requires the package directory created by setup, even for
an empty graph. A failed probe exits without a JSON readiness record. When
calling the Python probe in process, its temporary import path ends with the
probe, including after a validation error. The `python -c` launcher exposes the
command namespace as `__main__` and uses the interpreter's normal compilation
flags for the command text. Python 3.14 and later also remove common indentation
from that text before compiling it.

The managed interpreter already disables bytecode writes. You can include
`-B` before `-m`, `-c`, a checkout script or a version query. Other interpreter
options are unsupported. Arguments after the entrypoint go to the program.

For options containing a colon, invoke the script directly in PowerShell.
Starting a new shell with `pwsh -File` can split an argument such as
`--junitxml=C:\results.xml` at the drive colon before the script receives it.
Use a single argument for the report path, including when it contains spaces.

```powershell
$report = Join-Path ([IO.Path]::GetTempPath()) "collection tests.xml"
& .\dev.ps1 python -B -m pytest -q tests/test_bootstrap_tar.py "--junitxml=$report"
```

The bootstrap verifies pinned inputs, supports long Git paths for child
commands and retains previous profiles during recovery. Native setup
qualification recompiles the tracked process supervisor twice and checks
source identity before changing its cache. [Bootstrap and rebuild instructions](../toolchains/bootstrap/README.md)

Keep the exact source and fixture inputs for a native qualification until its
process ends and the terminal receipt is present. Retain the output, cleanup
and exit status for failed and interrupted cases. Investigate an observation
timeout using the existing process and verify the actual failure cause. Windows
thread diagnostics use the native Toolhelp snapshot API. They report IDs and
base priorities. Wait-state and per-thread CPU measurements use separate sources.

### Locked Python setup

Use the uv version in the bootstrap manifest and an installed supported
Python interpreter. Create a virtual environment and sync the combined
runtime, test, lint and build requirements from their hashed lock. The jobs
that produce locked coverage use this dependency graph. [Pinned uv setup](../toolchains/bootstrap/uv.toml) · [uv pip sync](https://docs.astral.sh/uv/pip/compile/#syncing-an-environment)

```bash
uv venv --python python3 .venv
source .venv/bin/activate
uv pip sync --require-hashes --only-binary=:all: requirements-dev-lock.txt
uv pip install --no-deps --no-build-isolation -e .
uv pip check
```

With the declared packages already cached, add `--offline` to the sync and
install commands for a disconnected replay. To refresh lock evidence, run
`python tools/verify_dev_lock.py --json` with connectivity to the declared
package source. That verifier reads the same uv version file as the workflow
installers, resolves the seeded pins again, and checks their hashes. The
offline unit controls use synthetic wheels and require the pinned
uv for the Ruff and main validation jobs.

Choose a cache directory with `--cache-dir` during compilation. Use that cache
for a disconnected verification:

```bash
python tools/verify_dev_lock.py --offline-cache .venv/uv-cache --json
```

This mode uses cached registry metadata and artifacts and labels the JSON
result `offline-cache`. A missing cached dependency causes resolution to
fail. Registry freshness remains covered by the online checks. [uv cache documentation](https://docs.astral.sh/uv/concepts/cache/)

Binary availability is checked for each supported runtime. The weekly and
manual latest-compatible matrix has its own dependency resolution and evidence.

A fresh Linux environment reproduced the cached developer lock with
networking disabled. uv 0.13.9 installed the hashed graph on Python 3.12.14
and `uv pip check` passed for 30 distributions. [Locked setup evidence](../artifacts/research/2026-12-03/installation-contracts/controls.json)

The qualification index binds current components to their tested source bytes.
When changing a qualified component, update its evidence for the changed
scope. Historical rows retain their original source digests and artifacts.
[Development status](development-status.md)

### Check the Ansible examples

On Linux with Python 3.14, the development dependencies and uv, run
`python -B -m pytest -n 0 -q tests/skill_sdk_replay.py -k ansible`.
The test installs the locked controller in a disposable environment. It
runs both playbooks on the local controller with temporary inputs and no
remote inventory. It checks predicted changes against disk, file modes,
repeat runs, drift recovery and rejection of invalid template inputs.

### Check the command-line examples

Run `python -B tests/skill_cli_replay.py BashExample MakeExample -v` in the development
environment on Linux with Bash, GNU grep, gzip, GNU Make, awk and coreutils. Every Linux Python 3.14
validation run checks literal searches, unusual filenames and pipeline failures,
including a bad checksum after a successful match. The Make exercise verifies
a parallel build, a missing output, incremental changes and recovery after
an invalid input without cleaning the workspace.

For a full replay on Linux x86-64, run
`python -B tests/skill_cli_replay.py -v` with curl available. The additional
tests download pinned archives for Helm 3 and 4, promtool, LogCLI, ShellCheck,
Terraform and OpenTofu into temporary directories. They verify SHA-256 digests before
running the tools. Allow network access to GitHub release assets, get.helm.sh
and releases.hashicorp.com. Scheduled and manual Linux Python 3.14 validation
runs include these downloads once per workflow.
To update a tool, verify the release digest and rerun the affected tests before
changing its version and hash together.

The Helm replay checks source charts and packages, including upgrade identity,
Service routing across releases and named ports. The other monitoring examples
exercise synthetic Prometheus rules and three log pipelines using standard input.
The replay starts no services and contacts no cluster. Loki metric queries need
a separate Loki instance.

Run `python -B tests/skill_cli_replay.py InfrastructureExample -v` to check
Terraform and OpenTofu separately from the monitoring examples. Each tool
applies a fixed fixture using the built-in `terraform_data` resource in a
temporary directory. The replay then copies the guide's sample and runs it
in plan mode only. It checks defaults, insertion, disabling a service and
renaming a key with and without a `moved` block. A separate local module
tests how both engines report invalid configurations, rejected inputs,
warnings and output changes. No cloud account is needed.

Passing these examples does not measure model performance.

### Replay the Azure, FastAPI and Pydantic examples

With the development environment active, Python 3.14 and the pinned uv on
PATH, run `python -B -m pytest -n 0 -q tests/skill_sdk_replay.py` from the checkout
root. The Windows and Linux Python 3.14 validation jobs run this separately
from the ordinary unit suite. The first run downloads hash-locked wheels into
the uv cache. Set `UV_OFFLINE=1` to reuse a populated cache without network
access.

The suite creates and removes separate Storage, messaging and web environments.
The web tests replay interval updates and HTTP responses against their recorded
expectations. Interval checks cover duplicate JSON names on both read paths,
snapshot immutability and validation after serialization. A local FastAPI
test client checks integer boundaries, accepted
write formats and agreement with OpenAPI. It reads back each rejected write
to verify that the stored state stayed intact. No running server is required.

The Storage tests check request construction, four maintained helpers and
their recorded regressions using local responses. If a helper or
fixture changes, review the new behavior and its evidence before updating
the recorded digest.

The messaging tests exercise Event Hubs batch routing and checkpoints,
Service Bus settlement and SQLite replay after an interruption. The launcher
rejects skipped checks, expected failures and unexpected test counts.
Run just these suites with `-k messaging`. No Azure account is required.
These checks cover local SDK behavior only.

After reviewing changes to the three messaging pins, regenerate the lock
under Python 3.14 and rerun the replay on Windows and Linux.

```text
uv pip compile --no-config --python 3.14 --universal --generate-hashes --only-binary=:all: --no-header --no-annotate --no-emit-index-url -o tests/fixtures/messaging.lock tests/fixtures/messaging.in
```

## Update the dependency locks

To regenerate the developer lock after changing project or build requirements,
first create and activate `.venv` and install the pinned uv version. Then run:

```bash
python -c "import pathlib,tomllib; p=pathlib.Path('pyproject.toml'); r=tomllib.loads(p.read_text(encoding='utf-8'))['build-system']['requires']; pathlib.Path('.venv/dev-build.in').write_text('\n'.join(r)+'\n', encoding='utf-8')"
uv pip compile pyproject.toml .venv/dev-build.in --extra test --extra lint --universal --python-version 3.11.18 --generate-hashes --no-strip-markers --only-binary=:all: --no-annotate --no-header --no-config --default-index https://pypi.org/simple --output-file requirements-dev-lock.txt
python tools/verify_dev_lock.py --json
```

Review dependency changes and run the affected checks before committing. Add
`--upgrade` when intentionally updating the resolved versions. The test and
lint lock does not replace the separate audit and report dependency locks.

Resolve the report lock with the same pinned uv, the development lock as
constraints, and the project's oldest tested Python. Preserve the environment
markers for newer interpreters. The hosted report checks use Python 3.14.11
and verify the active packages and hashes for that environment.

```bash
cp requirements-reports-lock.txt .venv/requirements-reports-lock.generated.txt
uv pip compile pyproject.toml --extra reports --universal --python-version 3.11.18 --generate-hashes --no-strip-markers --only-binary=:all: --no-annotate --no-header --no-config --default-index https://pypi.org/simple --constraint requirements-dev-lock.txt --output-file .venv/requirements-reports-lock.generated.txt
```

Keep shared pins aligned in the development, reporting and bootstrap locks.
Verify the reporting layer in isolated supported environments. The seeded
pip-tools check verifies that the project metadata and lock still match their
original bytes after resolution. Run
`uv pip check` and exercise a schema validation and a rendered report. Verify
the combined installation through `./dev.ps1`. Preserve the report lock's
recorded line endings when replacing the generated dependencies.

The lock tests compare active shared versions by canonical package name,
including extras such as `coverage[toml]`. The tests cover the development and
audit locks together, the audit install group, and the development, report,
runtime and bootstrap group. The isolated Windows bootstrap retains its own
pip version.

The hosted audit resolves `requirements-lock.txt`, `requirements-reports-lock.txt`
and `requirements-coverage-lock.txt` together. When shared versions change,
regenerate `requirements-lock.txt` with its header command on Windows Python
3.14.10 in an isolated environment installed from the current lock. Add
`--upgrade-package name==version` for each shared version you are aligning with
the reviewed development or report lock. This preserves the seeded versions
outside the update. Copy the current PyYAML requirement and its hashes into
`requirements-runtime-lock.txt` when that pin changes. Verify the seeded runtime
and report locks and resolve
the combined graph before publishing.

```bash
python -m pytest -q tests/test_dependency_lock.py
python tools/verify_dependency_lock.py --json
python tools/verify_dependency_lock.py --lock requirements-reports-lock.txt --extra reports --json
python -m pip install --dry-run --ignore-installed --only-binary=:all: --require-hashes -r requirements-lock.txt -r requirements-reports-lock.txt -r requirements-coverage-lock.txt
```

## Run validation

Activate the locked environment and run the applicable checks.

```bash
# 1. Offline catalog and cross-reference validation.
python3 tools/validate_catalog.py
python3 tools/validate_agent_tool_policy.py --check --json

# 2. Source-lock validator (offline unless a checkout root is configured).
python3 tools/validate_source_lock.py

# 3. Static benchmarks freshness check.
python3 tools/run_static_benchmarks.py --check

# 4. Skill quality / risk audit freshness check.
python3 tools/audit_skill_quality.py --check

# 5. Markdown link reporter (writes docs/local-markdown-link-failures.md).
python3 tools/report_local_markdown_link_failures.py --check

# 6. Scan the working tree and reachable Git history separately.
python3 tools/check_no_secret_patterns.py
python3 tools/check_no_secret_patterns.py --history

# 7. Lint, format, type-check, and run the full test suite.
ruff check tools tests
ruff format --check tools tests
mypy tools tests
python3 -m pytest -q -n 0
```

Use `python tools/validate_catalog.py --json` for catalog counts and
diagnostics, including input read and decoding errors. Validation failures
return exit status 1. In text mode, `--max-errors 0` prints the failure total.

For a focused check, pass a test path or node ID. The standard test command
reports test outcomes without generating a coverage report. Use the
[measured test command](coverage.md#run-tests-with-coverage) when you need to reproduce
the coverage gate locally.

Run local development checks serially. Hosted CI sets concurrency for its
isolated runners.

When starting managed native tools from Python, use their verified full paths.
The frontend declares `AI_SKILLS_GIT`, `AI_SKILLS_BASH`, `AI_SKILLS_DASH` and
`AI_SKILLS_UNIX_BIN`; maintained shell consumers use those bindings. Resolve
other supplied tools against the private `PATH` before passing their absolute
paths to `subprocess`. Windows can select a system executable before searching
`PATH` for a bare command, including the system WSL `bash` alias. The Windows
toolchain does not require WSL.

The in-repository scanner checks its known patterns in replacement-decoded text
and binary file bytes. It does not unpack archives or recognize every encoding
or credential. CI also runs Gitleaks across fetched Git history.

The local validation block runs with the installed dependencies and checkout.
Initial package installation and lock re-resolution use their declared package
sources. CI uses the same validation gates and its pinned Gitleaks binary.

## Reproducible / deterministic regeneration

Generators that produce dated artifacts (catalog, runtime batches, repaired
overlays) honour the [reproducible-builds.org][repro] precedence:

1. `SOURCE_DATE_EPOCH` (Unix seconds since epoch) — explicit pin.
2. The previous run's manifest value — idempotent regeneration.
3. The latest commit time of the relevant input — input-anchored fallback.

```bash
# Pin every dated artifact to a specific instant for reproducible CI builds.
export SOURCE_DATE_EPOCH=1745870400
python3 tools/build_catalog.py --source-root /path/to/ai_skill_sources
```

## Catalog rebuild (requires upstream checkouts)

Validate the lock and committed mirrors without upstream checkouts by
leaving `AI_SKILL_SOURCE_ROOT` unset.

```bash
python tools/validate_source_lock.py --json
```

A full rebuild needs clean upstream checkouts at the intended commits. Use
the declared directory names. The generator tries `--source-root`, then
`AI_SKILL_SOURCE_ROOT`, then `.venv/source-checkouts`. Git must report each
declared checkout or linked worktree as its own root.
[Git worktree root](https://github.com/git/git/blob/2fc11e33820f1032ad6f253f386717746a8dce97/Documentation/git-rev-parse.adoc#L284)

```bash
export AI_SKILL_SOURCE_ROOT="$HOME/ai-skill-sources"
python tools/build_catalog.py
python tools/validate_source_lock.py --source-root "$AI_SKILL_SOURCE_ROOT" --strict --json
```

The live check adds the pinned commit, tree, origin and upstream skill
hashes. Each Git call has a 60-second timeout. `--strict` also rejects dirty
checkouts and undeclared directories.
Skill paths must be relative to their collection or upstream root and may
not traverse links. The validator returns `0` for success and `1` for
input or validation errors. The JSON report includes the mode, number of
checked sources and skills, and every reported error.

To update an already cataloged source without re-resolving unrelated repositories,
first verify its stable upstream release, update its declaration in
`tools/build_catalog.py`, and prepare a clean checkout at that exact pinned ref.
Then stage a scoped refresh:

```bash
python3 tools/build_catalog.py --source-root /path/to/ai-skill-sources \
  --credential-policy 3 --refresh-source hugohe3/ppt-master --check --json
```

An expected update makes `--check` report every changed output and exit 1.
The check removes its temporary output after comparing it with the checkout.
Repeat without `--check` to publish the regenerated catalog, then run the
applicable quality gates above. The tool verifies all existing
locked mirrors, preserves unrelated source signatures and contents, and records
legacy Git executable modes explicitly for portable staging. It refuses an
update that would rename unrelated skills. Only selected repositories need
source checkouts; retaining a mirror does not establish upstream freshness or
runtime readiness for that source. Neither mode fetches upstream repositories.

The graph registry attaches an approved npm package pair to an exact repository,
commit and skill path. The generator verifies the original and replacement
SHA-256 values after CRLF-to-LF normalization, checks the declared direct
dependency changes against the verified source manifest, and requires the
v3 lock's root dependency map to match the replacement manifest. The ordinary
catalog validator checks both committed mirror files against the registry.
[Graph registry](../data/dependency_graphs.json) · [npm package-lock format](https://docs.npmjs.com/cli/v11/configuring-npm/package-lock-json/)

Run recovery in the same checkout after an interrupted catalog publication.

```bash
python tools/build_catalog.py --recover-publication --json
```

With the Windows bootstrap, run the same command through `dev.ps1`.

```powershell
.\dev.ps1 python tools/build_catalog.py --recover-publication --json
```

Recovery acquires the writer guard, compares targets, backups and staged
outputs, and reports `status` and `recovery_directory`. Status `none` means
there is no pending publication. Status `rolled_back` means the previous
version was restored. Status `published` means the installed versions were
verified. `partial_build_removed` reports cleanup of the reserved incomplete
build slot. Failed recovery preserves the marker and retained files for
inspection. Ordinary readers may briefly see mixed generations during
publication. [Process-exit controls](../artifacts/research/2026-12-02/catalog-source-identity/controls.json)

Publication checks the retained prepared journal under the writer guard before
creating the recovery marker or moving catalog outputs. Keep the staged files
for inspection if the journal is missing, changed, or unreadable.

For scoped recovery, read the staging pointer
`.venv/generation-staging/publication.lock`. In its retained transaction
directory, pass every `journal.json` output path in order. Substitute the
journal's paths for the example below.

```bash
python tools/build_catalog.py --recover-publication --json \
  --recover-output data/skills_catalog.json \
  --recover-output artifacts/research/example/publication.json
```

The skill quality audit publishes its JSON and Markdown through the same
transaction. After an interrupted audit publication, check the staging pointer
and recover its two outputs in journal order.

```bash
python tools/build_catalog.py --recover-publication --json \
  --recover-output data/skill_risk_audit.json \
  --recover-output docs/skill-risk-findings.md
```

Recovery accepts a version-2 journal up to 1 MiB and a staging pointer up to
64 KiB. When a journal fails validation, retain its directory and inspect it
before attempting recovery again.

When a source spans multiple release pins, give each ref its own checkout
directory and declare the exact skill paths assigned to it. Preserve existing
skill IDs when the same upstream repository changes its GitHub name. Archive
any earlier source versions referenced by published evidence before a refresh.

Evaluator schemas under `evaluators/` are maintained scoring inputs in the
independent artifact loop. The root README is maintained separately, with its
badge block managed by `tools/update_readme_badges.py`.

The [Windows Node control timeout investigation](research-windows-node-timeout.md)
records an intermittent hosted test failure, local controls and its unresolved
cause. A passing retry does not establish that the timeout is fixed.

## Why the catalog is host-portable

Tree hashes used in `data/skills_catalog.json`, the manifests, and
`data/source_lock.json` use a git-style portable file mode (`0o100644` /
`0o100755`) so a clone made with `umask 0002` produces the same tree hash as a
clone made with `umask 0022`. The `tests/test_hash_portability.py` module
checks the invariant.

Source lock version 2 records the required checkout names, public GitHub origins,
commits, tree IDs and skill hashes. The checkout root and other directories in
it do not affect the lock. GitHub HTTPS and SSH clone URLs for the declared
repository produce the same recorded origin. Live validation with `--strict`
also checks for unexpected checkout directories. The validator and tree
comparison tool still accept archived version 1 locks. A scoped refresh upgrades
the working lock to version 2 while retaining its unrelated source pins.

[repro]: https://reproducible-builds.org/docs/source-date-epoch/
