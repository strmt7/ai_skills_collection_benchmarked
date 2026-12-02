# Develop and validate the collection

For installation and skill use, start with [the user guide](installation.md).
This page covers maintaining and validating the collection.

Host-agnostic means no dependency on a particular machine, user profile,
installation path or AI agent. Operating-system requirements remain explicit
for each component. The qualified [Crawl4AI](../toolchains/crawl4ai/README.md) and
[local CocoIndex](../toolchains/cocoindex-code/README.md) providers target Windows
x64. Their guides cover fresh isolated setup without a fixed host path or AI
client.

Follow the [agent efficiency rules](../AGENTS.md#communication-and-execution-efficiency):
bound source reads and tool output, reuse applicable evidence and maintained
runners, and reserve the complete required checks for a frozen publication
batch. These rules preserve reasoning depth, verification and failure reporting.

Windows thread diagnostics use the native Toolhelp snapshot API without starting
PowerShell. They report thread IDs and base priorities; wait states and per-thread
CPU time are unavailable through that API. Process CPU measurements remain
separate. Error and cancellation controls verify ownership of snapshot handles.

Catalog validation and Python unit tests exercise supported Python 3.11–3.14
on Linux and the current validation runtime on Windows. Native provider controls
use their documented Windows interpreter and dependency graph. These checks need
no administrator access, specific username or fixed installation path.

Use a supported Python 3.11–3.14 environment. The main offline validation
matrix uses Python 3.11.18, 3.12.16, 3.13.18 and 3.14.10 on Linux, plus
3.14.10 on Windows. The Ruff job uses 3.14.10 and mypy checks all four series.
Some specialized jobs use their own documented interpreter versions. Python
3.10 has reached end of life. Live services, devices, GPUs, external data sources,
and installed agent runtimes need separate qualification; an offline catalog
check does not prove their behavior. On Windows, use the active environment's
`Scripts/python.exe` in place of `python3` in the commands below.

The main offline-validation matrix explicitly provisions Node 26.13.1 for its
native controls. When qualifying external Python tools in isolated mode, use
explicit text encodings and, where required by the tool, `-I -X utf8 -B`.
`-I` ignores `PYTHONUTF8`; setting that environment variable does not establish
UTF-8 mode for an isolated interpreter.

## Set up validation from a fresh clone

On Windows x64, the automatic entrypoint provisions the complete qualified
validation toolset into an owned cache:

```powershell
.\dev.ps1 doctor
.\dev.ps1 python --version
```

Use focused checks while editing and run the
[pre-publication gates](../CONTRIBUTING.md#quality-gates-must-pass-before-push)
on the batch you intend to publish.

The qualification index binds current components to their tested source bytes.
Historical reviews retain their original source digests and native artifacts.
Ordinary edits and removals outside current qualification scopes can proceed
without qualifying an old revision again.

No preinstalled Python, uv, Git, Node or JDK is required. Setup checks pinned
downloads, creates isolated Python environments and supplies native tool paths
to child processes. It preserves global packages, persistent PATH, registry
settings and shell profiles. Missing components trigger automatic setup;
recovery preserves prior profiles. See the
[bootstrap guide](../toolchains/bootstrap/README.md) for cache selection and
readiness diagnostics. Native provider setup remains documented separately.

The managed Windows environment enables Git's long-path support for child
commands without changing host Git configuration. Keep full-suite temporary
directories outside the checkout: Git's non-repository fixtures must not
discover the collection as a parent repository. The automatic entrypoint
provides a private temporary directory; use its default for the full suite.

Native setup qualification also recompiles the tracked process supervisor twice
and rejects stale or altered inputs before cache mutation. See the
[rebuild instructions](../toolchains/bootstrap/README.md). Keep a qualification's
complete source and test-fixture inputs unchanged until its process has ended
and its terminal receipt is present. Preserve failed and interrupted attempts;
an observation timeout is not permission to launch a duplicate. Admit actual
output and cleanup evidence as well as exit status. Verify fixture completeness
and the intended failure cause before treating a failed control as a product bug.

For an existing supported Python environment or the Linux CI jobs, use the
locked setup below.

The Ruff, mypy and main offline-validation jobs use
`requirements-dev-lock.txt` with the version pinned in
[`toolchains/bootstrap/uv.toml`](../toolchains/bootstrap/uv.toml).
It locks the project runtime, test, lint and build requirements, including
distribution hashes. Their lock check resolves the existing pins again against
PyPI and rejects changed inputs or hashes. To reproduce the locked environment,
install that version of uv,
create and activate a Python 3.11–3.14 virtual environment, then run:

```bash
python tools/verify_dev_lock.py --json
uv pip sync --require-hashes --only-binary=:all: requirements-dev-lock.txt
uv pip install --no-deps --no-build-isolation -e .
uv pip check
```

Lock verification requires network access. The offline verifier controls use
synthetic wheels and are required in the Ruff and main offline-validation jobs;
without the pinned uv executable they are skipped in other local test runs. A
universal resolution is not a guarantee that binary distributions exist for
every Python or platform. On the weekly schedule and manual dispatch, a separate
test matrix resolves the latest versions allowed by the project requirements and
runs the suite. Those canary environments do not produce the locked coverage
reports or replace the pinned validation jobs.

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
markers for newer interpreters. The hosted report checks use Python 3.14.10
and verify the active packages and hashes for that environment.

```bash
cp requirements-reports-lock.txt .venv/requirements-reports-lock.generated.txt
uv pip compile pyproject.toml --extra reports --universal --python-version 3.11.18 --generate-hashes --no-strip-markers --only-binary=:all: --no-annotate --no-header --no-config --default-index https://pypi.org/simple --constraint requirements-dev-lock.txt --output-file .venv/requirements-reports-lock.generated.txt
```

Keep shared pins aligned in the development, reporting and bootstrap locks.
Verify the reporting layer in isolated supported environments. Run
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

With the locked environment activated, run the applicable checks:

```bash
# 1. Catalog & cross-reference validation (collects all errors, exits non-zero
#    on any drift). Runs offline; no source checkouts required.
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

After dependency installation, the validation commands above run without network access. Initial package installation needs the declared package sources. CI uses the same gates plus
`gitleaks` (MIT, pinned binary) as a second-opinion secret scan.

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

A full rebuild needs clean upstream repositories at the intended commits. The
generator looks in `--source-root`, then `AI_SKILL_SOURCE_ROOT`, then
`.venv/source-checkouts` inside this checkout. Use the directory names from the
source declarations in `tools/build_catalog.py`. The source-lock validator runs
offline unless you pass a root or set the variable. Each declared source
directory must be the root reported by Git. A linked worktree qualifies when
Git reports that directory as its own root. When a catalog is present, each
locked skill must have a unique catalog entry and a valid mirror.
[Git worktree root](https://github.com/git/git/blob/2fc11e33820f1032ad6f253f386717746a8dce97/Documentation/git-rev-parse.adoc#L284)

```bash
export AI_SKILL_SOURCE_ROOT=$HOME/ai-skill-sources   # any directory you choose
python3 tools/build_catalog.py
python3 tools/validate_source_lock.py --source-root "$AI_SKILL_SOURCE_ROOT" --strict
```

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

If catalog generation stops during publication, run the recovery command in the
same checkout:

```powershell
.\dev.ps1 python tools/build_catalog.py --recover-publication --json
```

Recovery acquires the writer lock and checks the actual target, backup and
staged bytes. It restores an interrupted transaction or verifies a completed
one before clearing its marker. It also removes an incomplete build from the
owned staging slot. Legacy journals and conflicting files are preserved for
inspection. The recovery evidence covers writer process termination and
records each output move and journal boundary. Ordinary readers may briefly
see a mixture of generations during publication.
[Process-exit controls](../artifacts/research/2026-12-02/catalog-source-identity/controls.json)

For a scoped publication, the pointer at
`.venv/generation-staging/publication.lock` names the transaction directory.
Read `journal.json` in that directory and pass each `outputs[].path` in journal
order with `--recover-output`. The command checks the supplied scope against
the retained journal before restoring its files.

```bash
python3 tools/build_catalog.py --recover-publication --json \
  --recover-output data/skills_catalog.json \
  --recover-output artifacts/research/example/publication.json
```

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
