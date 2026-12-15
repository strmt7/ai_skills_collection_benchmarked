# Grade a collected benchmark task

The native controller grades completed workspace captures using the original
SWE-Skills-Bench verifier and score mapper. It validates collection receipts,
seals the source changes, rebuilds a fresh grader tree and checks the native
score against the frozen testcase inventory. Its qualified development task
is `batch1/python-packaging`.

```text
python tools/grade_swe_skills_submission.py --task task.json --runtime runtime.json --baseline-collection baseline/collection --submission-collection attempt/collection --output .venv/native-attempt
```

Choose a new child directory under `.venv` for grader output. Keep it separate
from the runtime declaration, both capture receipt directories, and the
content trees named by those receipts. The caller must stop subject execution
before using the repository's bounded collector.
Supply its complete `collection` directories, including launch, process,
native output and result receipts. Keep the pinned baseline capture separate
from the attempted task.

The controller returns exit code 0 for a task pass, 1 for a measured task
failure and 2 for an incomplete or invalid grading operation. The final
`result.json` contains the status, fraction, testcase counts and source hashes.
Native streams, reconstruction receipts and container leases remain alongside
it for review.

Test deadlines up to 900 seconds are preserved in schema-2 and schema-3 tasks.
The native lease component supports deadlines up to 3,600 seconds, including
setup and cleanup. Do not lower a publisher's timeout to fit an adapter limit.

For project-build integration, `LeaseResources` declares CPU quota (1–4),
memory (256 MiB–8 GiB), temporary storage and repository storage separately.
Repository capacity defaults to 16 MiB with execution disabled; larger capacity
and executable build outputs require explicit settings. Combined temporary
mount capacities may use at most three quarters of the memory limit, including
all four optional task mounts. These are quotas, not preallocated host memory.
Choose the lease's PID ceiling from 32 to 256. Linux also counts threads
against that ceiling. Check cgroup process and memory events when a browser
or build worker exits before evaluation. Confirm that the required services
and the complete original test inventory ran before accepting a score.
The lease watchdog renews through a dedicated root-owned 64 KiB mount.
The watchdog allows 16 seconds between renewals and enforces the declared
maximum lifetime independently. A closed controller still removes its lease
promptly.
The grader can fill its task filesystem while the watchdog keeps renewing.
The [storage exhaustion control](../artifacts/research/2026-11-24/development-qualification/observations.json)
fills the task mount under the grader identity, observes a subsequent heartbeat,
and verifies that the owned container is removed.

The current grading CLI still uses its Python-verifier resource profile;
configurable full-project resources and build stages are not integrated there.

The [native resource controls](../artifacts/research/2026-11-13/native-project-resources/review.json)
verify kernel quotas, actual compilation/execution, storage limits, long-deadline
staging and watchdog cleanup after controller termination. They do not establish
complete task readiness or model performance. Requalify source-bound plans after
controller changes; old results remain historical evidence.

The completed Packaging fixture scored 11/11. Its unchanged capture scored
0/11, including the declared candidate-caused skip. Failed and interrupted
collections returned an error with no score before opening containers.
A separate process-death test verified automatic container removal after the
controller stopped. See the
[qualification evidence](../artifacts/research/2026-11-11/native-controller/review.json).

The controller targets Windows with an explicitly configured local Linux
Docker engine.

An anonymous local model can declare a separate model catalog through subject
runtime schema 3. Keep the existing CLI/Python fields, add `model_catalog` as a
`path` and `sha256` asset, and retain the complete dependency fields when needed.
The catalog must contain one model matching the plan, an explicit context window
from 1 to 2,000,000 tokens, and substantive instructions. Keep it outside the
subject's runtime read grants. Its exact bytes are archived with the attempt and
checked before and after execution; changed metadata invalidates the attempt.
Signed-in vendor catalogs retain their separate qualification and cannot accept
this local override. Older version-4 trial protocols cannot acquire it through
an edited launch record.

Treat model metadata as part of the frozen agent configuration. A catalog's
declared capabilities do not prove backend support. Independently verify the
loaded model, context and reasoning behavior, and use the same qualified profile
for every comparison condition. Preserve the native baseline's rendered coding
instructions and tool definitions: an upstream catalog may intentionally supply
empty instructions, while copying a raw upstream prompt can differ from the
instructions rendered by the installed binary. Qualify the resulting native
requests before inference. Catalog admission alone establishes neither execution
readiness nor model or skill performance.

The [local catalog controls](../artifacts/research/2026-11-14/local-model-catalog/review.json)
record the source-bound metadata, context, timeout and cleanup observations.

Experimental subject runtime schema 4 declares native tools beyond Python.
Retain the CLI/Python fields and add `toolchains` as a frozen `path`/`sha256`
asset. The complete Python dependency fields and `model_catalog` remain optional;
partial dependency declarations are rejected. This is a subject runtime version,
separate from the attempt plan's schema version and explicit resource budgets.

The toolchain manifest has `schema_version: 1` and a `toolchains` list. Each
entry declares `name`, `version`, absolute `root`, `files`, `directories` and
`commands`. `files` maps every relative file path to its `bytes` and `sha256`;
`directories` includes every directory, including empty ones. Each command maps
to a nonempty list of declared relative file paths: for example, Node's executable
followed by a pnpm script. Command arguments belong in the task invocation.
Use an empty command map for frozen dependency data such as an offline module
proxy. The data stay in their own read-only mount and produce no command prefix.

Provision supported tools through their qualified isolated setup before freezing
the manifest. Do not point it at an ambient installation or an entire shared
cache. Payload roots must be scoped and disjoint, preserve licenses, and exclude
controller inputs and evaluator assets. Declare all payload contents; symlinks,
undeclared files or directories, changed bytes and incomplete inventories fail
admission. The combined manifest permits at most eight toolchains, 32,000 file
and directory entries, and 4 GiB of payload bytes. These are explicit profile
limits, not evidence that every original benchmark runtime fits them.

The Windows Python dependency specification supports a local wheel in schema
version 2. Use `url: null`, an exact version, filename, byte count and SHA-256,
and place the wheel in the runtime's declared archive directory. Setup requires
that local file and verifies its bytes before offline installation. Registry
wheels use their pinned official HTTPS URLs. This keeps generated modules
available to the subject while the captured source remains the project input.

The runner archives the manifest and grants read access to the declared payloads.
Its common runtime instructions show a PowerShell invocation for the prepared
launcher. The launcher passes each declared command and its arguments directly
to the child process, restores the subject's temporary directory and returns the
child exit status. Go uses private build and module caches and the declared local
module proxy when available. The launcher and caches are stored in the reserved
subject profile outside the collected submission.

Use identical tool declarations and runtime instructions in every matched
condition. A tool bundle treatment requires its own experiment. The runner
checks the declared payloads and archives the launcher source for replay.
Scripted calibration verifies the same live command session through its exit
and checks its required output in both the tool returns and the native transcript.
Qualify compilation in the subject environment before admitting comparative
model trials. Run supported native checks and retain their outcomes. The Go
admission control compiles the publisher's packages and test binaries on
Windows, and the original Linux evaluator supplies the benchmark score.

The current Windows Node 26.13.1 file-entrypoint control fails with `EPERM`
when its normal module loader queries drive-root metadata under the minimal
filesystem policy. This is an open runtime compatibility gap. Do not widen
access to the host drive, suppress the failure or treat a built-in/eval probe
as qualification of a Node project. Schema admission and payload identity checks
do not admit the frozen pilot or establish support for its Nx/pnpm build.

The separate grader runtime file declares the following fields.

| Field | Required value |
| --- | --- |
| `schema_version` | `1` |
| `docker_cli`, `docker_cli_sha256` | Absolute path and digest of the admitted executable |
| `endpoint`, `engine_id` | Observed local named-pipe endpoint and engine identity |
| `image_reference` | Public `docker.io/...` reference pinned by SHA-256 |
| `image_manifest` | Absolute path to the captured platform-specific manifest |

The controller verifies the CLI and manifest bytes before checking the engine
and image. A missing image is pulled at its frozen digest. Runtime declarations
are local configuration and belong outside tracked source.

Public Docker Hub image reads use an explicit anonymous client configuration.
An empty auth map alone lets Docker discover a platform credential helper.
The controller instead declares an empty Hub entry and empty store/helper
settings before its first native request. A live owned-helper control reproduced
the old discovery behavior and verified that the corrected configuration avoids
it. See the [native client controls](../artifacts/research/2026-11-13/anonymous-registry-client/review.json).

Freeze a schema-version-2 `task.json` before model evaluation. It binds the
following inputs.

| Input | Declaration |
| --- | --- |
| Task identity | `id`, `source.repository`, `source.commit`, `source_directory` |
| Source capture | `collection_policy`, `baseline_manifest_sha256` |
| Native execution | `image_reference`, `grader_user`, `import_paths`, `python_safe_path`, `test_timeout_seconds`, `min_pass_rate` |
| Imported code | `import_origins` maps module names to image paths and hashes or captured `source_path` values |
| Verification | `verifier`, `inventory` assets with explicit paths and SHA-256 digests |
| Publisher scorer | `scorer.files`, `scorer.wheels`, `scorer.versions` |
| Controller version | `execution_source_sha256`, produced by `grade_swe_skills_submission.source_hashes()` |

Each scorer file also declares its destination under `src/`. Each wheel
declares its project and version. The controller installs those hashed wheels
offline inside the scorer container and checks the resolved package versions.
Review and pin the author package before generating a task declaration.

The controller checks framework and project import origins before running
tests. Image modules declare `image_path` and `sha256`. Project modules
declare `source_path`, whose digest comes from the completed submission.
The Packaging profile enables Python safe-path behavior while retaining its
explicit source import path. A root-level project helper named `pytest.py`
then passes without replacing the framework. A conflicting helper on the
explicit source path yields an error with no score and remains in attempt
accounting. See the [runtime-origin review](research-native-runtime-origins.md).

Grader and scorer containers have separate leases. Each uses a read-only root,
bounded temporary storage, a process limit and disabled networking. The grader
closes before the scorer starts. Its verdict must agree with the console,
JUnit report, exit status and declared candidate-skip rules.

The grader streams the frozen baseline files and sealed handoff into a
deterministic packet. File-backed inputs are hashed while the controller writes
the packet. The container expands it into private scratch space and publishes
the input directory after verifying the complete transfer. The grader's
declared temporary-space capacity bounds the packet.

## GitLab source and dependency intake

The GitLab control transferred and verified the complete pinned source and
720 package archives, including Bundler 2.7.1. The native RubyGems inspection
found 68 packages with extensions to build. The locked `io-event` 1.14.4
requires Ruby 3.3 or later, and the publisher image provides Ruby 3.2.3.
Every captured package's declared Ruby requirement accepts the project's
pinned Ruby 3.3.10.

The official Ruby 3.3.10 build used its installation prefix inside a private
container mount. It ran Bundler 2.7.1, compiled `io-event` and initialized
its EPoll selector. Separate controls compiled and loaded `pg` 1.6.3 and
`charlock_holmes` 0.7.9 using PostgreSQL and ICU inputs from signed Ubuntu
indexes. [Ruby build release](https://github.com/ruby/ruby-builder/releases/tag/ruby-3.3.10) · [Ubuntu archive authentication](https://manpages.ubuntu.com/manpages/noble/man8/apt-secure.8.html)

The [offline preparation command](../artifacts/research/2026-12-13/gitlab-offline-inputs/README.md)
reacquired and verified 80 Ubuntu packages and 213 Rust crates. The derived
Linux x86-64 image verified every installed package version, including Clang
for Ruby extension bindings. The Ubuntu snapshot reproduced three signed
release files byte for byte. All three native Rust graphs resolved offline
with their original lockfiles. The GitLab query-language extension used a
separately scoped local source for the exact published Git tag.

The independent public-task control passed four RSpec examples under the
pinned Ruby runtime. The frozen offline bundle installed and `bundle check`
passed under Ruby 3.3.10 with Bundler 2.7.1. The original verifier passed
23/23 cases on the independent reference and 0/23 on the pristine tree.

For replay, set `BUNDLE_FROZEN=true` and point `BUNDLE_CACHE_PATH` at the verified
gem directory. Run `bundle install --local --no-cache --jobs=2` with
`GRPC_RUBY_BUILD_PROCS=2` and `CARGO_BUILD_JOBS=2`. The passing build used
`EXTRA_CFLAGS=-g0` and `EXTRA_CXXFLAGS=-g0` and kept Cargo offline. The
original verifier emitted cache-permission warnings for the immutable input
directory and reported all 23 named cases in both runs.

The [native build controls](../artifacts/research/2026-12-13/gitlab-offline-inputs/controls.json)
record the exact image and input identities. The [intake evidence](../artifacts/research/2026-12-13/gitlab-streamed-intake/controls.json)
retains the original image, source and [Ruby gem inventory](../artifacts/research/2026-12-13/gitlab-streamed-intake/gem-lock.json).

Live model evaluation also needs the qualified subject launcher and matched
experimental conditions described in the
[benchmark execution plan](benchmark-execution-plan.md).

## Frozen Python dependencies

Schema-3 grading tasks add `python_environment` when a project needs Python
packages absent from the pinned image. The profile declares schema version 1,
the exact native `python_version`, `machine: "x86_64"`, `setup_timeout_seconds`
(30–240), and `resources` with `memory_bytes` and `tmpfs_bytes`. Set the optional
`repository_bytes` when restored sources and peak writes need more than the
default 16 MiB. The native lease validates both mounts against the combined
memory budget. Existing schema-2 tasks retain their image-based framework
and resource profile.

The `wheels` array lists the complete, target-qualified graph, including `pip`
and `pytest`. Each entry declares `project`, `version`, absolute `path` and
`sha256`. The profile accepts at most 64 wheels and 48 MiB of compressed bytes;
the entire staged task must still fit the existing 64 MiB transfer limit.
Installed dependencies are bounded to 20,000 objects and 256 MiB. Capture
publisher provenance and resolve the graph on the target interpreter before
freezing it; a cross-platform candidate download is insufficient.

The grader creates a private environment inside its network-disabled lease.
It bootstraps the declared pip wheel with the image installer, then installs
the complete graph using that pinned pip with hash checking and no index,
cache, source builds or global installation. Native dependency checks and exact
installed versions must agree with the profile. This follows pip's documented
[hash-checking requirements](https://pip.pypa.io/en/stable/topics/secure-installs/).

Framework and dependency imports declare `environment_path` relative to the
private environment, plus the module file's SHA-256. The evaluator inventory
must declare the same pytest version. Project imports continue to declare
`source_path` so an installed wheel cannot silently replace submitted code.
The original verifier runs as the unprivileged task user with the private
interpreter, including its child Python processes. A complete root-owned,
read-only inventory must remain identical after evaluation. The original
publisher scorer still runs separately, and model execution remains subject
to its existing qualification gate.

The restored project tree is writable inside the disposable grader namespace
so original verifiers can create their normal scratch files. The task user
receives a fresh home and XDG directories in the bounded temporary filesystem;
the image's read-only home is never used for project configuration. A native
write probe checks the restored tree before grading. None of these guest
paths refers to a host installation or changes a host profile.

## Subject-to-grader integration

`tools/run_swe_skills_trial.py` adds a single-attempt adapter around the same
native grader. Its default entrypoint refuses model launches. A current,
independently checked boundary receipt can admit the specific anonymous local
development profile described below. Other tasks, account profiles and general
model execution remain unqualified. Development controls use an owned
deterministic endpoint; they are not model evaluations.

The adapter admits frozen inputs and reconstructs the complete baseline in a
fresh subject workspace. Before subject launch, the selected collector runtime
must recapture that tree and confirm its unchanged file and directory namespace.
The adapter then runs the scoped CLI controller and requires a terminated owned
job before collecting its submission. Incomplete turns, resource-limit failures and
invalid captures retain an error with no score. A completed capture enters the
original Linux verifier and scorer, preserving their score and denominator.

### Native TestEval handoff

The TestEval adapter reconstructs the frozen public task in a fresh workspace
outside the checkout. It verifies the starting capture before launch and
accepts a submission after the owned native job closes and a single turn
completes. The controller records missing output, invalid test data, extra
workspace edits and interrupted execution separately. A valid `tests.json`
is sealed with its exact bytes and passed to the existing TestEval collector.

Seven controls exercised this route using the official Codex CLI and a
deterministic local peer. A completed tool wrote the passing submission while
the grader-only canary stayed inaccessible. The other six controls produced
no grade. A failed tool call inside an exit-zero turn was recorded as a
missing submission. Live model admission remains a separate gate.
[Native controls and reproduction](../artifacts/research/2026-11-26/testeval-native-subject/review.json)

### Software repair plans

A schema-1 plan declares `id`, `partition`, `condition`, `model`,
`reasoning_effort`, `time_limit_seconds`, `provider`, `baseline_collection`,
`task`, `prompt`, `interventions`, `subject_runtime`, `grader_runtime` and
`execution_source_sha256`. Each input asset declares exactly an absolute
`path` and `sha256`. The default condition requires an empty intervention list.
Repeated interventions and instructions identical to evaluator assets are
rejected. All prompt text together must fit one MiB; inputs are never truncated.
`_native_trial_plan.execution_sources()` produces the source binding.

Schema-2 plans add `write_io_limit_bytes`, an integer from 1 byte to one GiB.
Schema-3 plans also require a `storage_limits` object. The public native route
requires schema 3 and a current scoped boundary qualification. Schemas 1
and 2 retain their original contracts for historical controls; they are not
silently assigned new budgets.

### Qualify an anonymous development profile

`tools/qualify_native_trial_boundary.py` verifies eleven native controls for
each admitted task and checks the recorded context controls.
It checks the original scorer's passing and failing results, incomplete streams,
write and storage limits, observation errors, an interrupted running tool,
protected-path and network access, and owned-process cleanup. A marker in a
requested command is insufficient: successful controls require the matching
tool output. Changed native evidence or execution source invalidates a receipt.
Execution sources and admission-checker sources are bound separately. Updating
the checker invalidates its receipt without relabelling or rerunning unchanged
native execution evidence. The admitted checker bytes are checked again before
execution and after grading.

Context qualification keeps its controller profiles and workspaces in one
disposable directory. It removes the directory before recording qualification
and retains native observations in the selected evidence directory.

The timeout control also observes the running tool's PID and creation time from
the host and confirms its termination; an empty CLI job alone is insufficient.

Set `schema_version` to 1 and select `windows-native-packaging-anonymous-v1`,
`windows-native-go-monads-anonymous-v1` or
`windows-native-black-anonymous-v1` for the matching task. Supply
`execution_source_sha256`, an absolute `context_directory`, and a `controls`
object mapping `edited`, `unchanged`, `truncated`, `budget`, `accounting`,
`logical`, `space`, `spaceerror`, `preflight-space`, `timeout` and `isolation`
to their absolute evidence directories. Generate these paths in the current
checkout's ignored `.venv`. The checker trusts the controller's custody of
these files and verifies the native evidence against that record.

The Go profile binds the original Go Monads prompt, project revision,
publisher image and verifier. The admitted Windows compiler must match the
grader's Go release, and its data-only module proxy must contain the same
records by path and digest. Successful edited controls verify the compiler
and the read-only proxy from the actual subject shell. The reference scores
14/14 and the unchanged project scores 3/14.

The Black profile binds the original Mypy task prompt and verifier, the
Black checkout, the publisher image and scorer, and both dependency
graphs. Its Windows dependency specification includes a source-built
Black wheel in the declared archive directory. The native shell verified
the restored Black import and generated version module, passed Mypy and
12 subject tests, and handed the edit to the Linux grader. The reference
scored 19/19 and the unchanged project scored 0/19.
[Windows dependency specification](../artifacts/research/2026-12-13/black-native-subject/windows-python-specification.json) · [Native controls](../artifacts/research/2026-12-13/black-native-subject/controls.json)

```powershell
.\dev.ps1 python tools/qualify_native_trial_boundary.py --specification .venv/native-controls/specification.json --output .venv/native-controls/qualified
.\dev.ps1 python tools/qualify_native_trial_boundary.py --check .venv/native-controls/qualified
.\dev.ps1 python tools/run_swe_skills_trial.py --plan .venv/native-controls/trial.json --qualification .venv/native-controls/qualified --output .venv/native-controls/attempt
```

Admission binds the model, reasoning setting, runtime, task, baseline and storage
budgets to the qualified profile. It permits HTTP Responses on numeric IPv4
loopback only. The plan is checked again before setup; the receipt and its
evidence are checked before execution and after grading. A mismatch withholds
the score. Holdouts and other task/runtime combinations require separate work.

Execution-boundary qualification does not establish the backend's actual model
identity, local generation compatibility, matched model comparisons or skill
gains. Verify those separately. OpenAI sign-in admission and the release hold
remain unchanged; no API key or copied personal profile is required by this
anonymous local route.

The agent process retains its 2 GiB job limit. The owned-process helper also
admits explicitly configured backend jobs up to 16 GiB; a controller must select
an appropriate limit from current host headroom. It reads the configured limits
back from Windows and records `job_peak_memory_used_bytes` separately. This
native peak can include a rejected allocation: controlled commit probes admitted
1 GiB and rejected 9 GiB under an 8 GiB limit, then admitted 9 GiB and rejected
17 GiB under a 16 GiB limit. Those probes wrote only two bytes to an admitted
range, released it and did not populate the intervening pages. They establish
commit admission, not physical RAM or GPU capacity. See Microsoft's
[job-limit fields](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_extended_limit_information)
and [virtual-allocation semantics](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualalloc).

Provider authentication uses the [explicit trial-provider contract](agent-trial-protocol.md#declared-provider-authentication).
Existing `base_url`/`credential_env` declarations retain their behavior. An owned
numeric-loopback provider can instead declare `base_url` with
`authentication: "none"`, without inventing a dummy credential. It still needs
runtime/transport qualification and does not bypass the model-launch refusal.
The [native authentication controls](../artifacts/research/2026-11-11/native-provider-authentication/review.json)
cover positive, unchanged, truncated and authenticated-regression attempts on a
deterministic IPv4 endpoint. They do not qualify an actual local model backend.

Explicit `codex_signin` declarations retain native official CLI authentication
without copying credentials or exporting tokens. Six
[native sign-in controls](../artifacts/research/2026-11-11/native-signin-controller/review.json)
cover edited/unchanged grading, truncated native transport, API-key rejection,
global-instruction rejection and deliberate config-leak detection. The admitted
subject was denied read/write access to the synthetic store. Shared-profile
stability, refresh, remaining context channels and real model identity remain
open; these deterministic controls do not open the model-launch gate.

| Storage field | Admitted range |
| --- | --- |
| `min_free_bytes` | 1 byte through one TiB of caller-available space |
| `max_workspace_bytes` | 1 byte through one GiB of logical data-stream lengths |
| `max_workspace_entries` | 1 through 65,536 files, directories and data streams combined |

Choose adequate limits using the unchanged task and freeze them across every
comparison condition. The controller checks available space before setup,
around wheel capture, during installation and runtime checks, throughout the
subject process, before collection and grading, and after grading. Active
processes use a 0.5-second polling interval plus forced boundary checks. A low
observation or native error stays latched for that phase and withholds a score.
Every declared writable location is queried separately; no common volume or
preinstalled host layout is assumed.

Before launch and after proven job termination, a separate bounded measurement
counts the complete workspace, including the writable profile, caches and
alternate data streams on files and directories. It uses held native handles
and reads metadata without reading file contents. Root data streams count;
the root directory itself does not. File and directory objects and their data
streams each count toward the entry limit. Reparse points, multiply linked
files, unsupported metadata, excessive path depth and malformed observations
fail admission. Enumeration is also bounded to 64 directory levels, four MiB
of path names, 32,770 entries per directory and a 64-KiB stream metadata buffer.

`initial-storage.json`, `final-storage.json`, `setup-space.json` and the
process's `space_budget` retain the observations. A limit-exceeding scan retains
its measured partial count with `complete: false`; an observation failure
retains its error rather than a fabricated zero. Only a complete consistent
measurement within the frozen limits can enter grading.
An early rejected attempt can contain only its plan bindings and diagnostics;
it does not imply that a subject or installer launched. See the
[controlled storage qualification](../artifacts/research/2026-11-11/native-storage-budget/review.json).

The runner polls cumulative write transfers for the owned Windows job,
including exited members, and checks again after termination. Attempts exceeding
the budget stop without a score. Accounting failures also stop execution and
retain the native diagnostic. The process record includes the configured limit,
observed count, overshoot and enforcement kind. A failed observation retains the
last successful count, or `null` when none was available. Admission checks that
these fields agree before collection and grading.

This is a polled I/O budget, not a hard filesystem quota, physical allocation
measurement or I/O-rate limit. Setup and grading have their own bounds. See the
[controlled write-budget qualification](../artifacts/research/2026-11-11/native-write-budget/review.json).
The storage guards are observations, not reservations or hard quotas. Logical
lengths do not measure physical allocation, and usage can grow between polls
or before a stopped-workspace scan. They do not isolate other host processes
or account for every service-created write. Retained scratch is preserved.

The Windows subject launcher monitors the owned job's completion port.
An active-process-limit notification interrupts the subject and records
`active_process_limit` in the process evidence. A failed monitor records
`process_limit_observation_error`. An interrupted attempt stays in its
assigned condition without a grade, even if a completed turn or successful
exit was captured before the final poll. Ordinary shell errors remain
part of the model's task evidence.

Windows delivers these notifications on a best-effort basis. Review
native command errors and unfinished sessions even when the recorded
notification field is false.
[Windows job notifications](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_associate_completion_port)

The subject runtime declares `schema_version: 1`, `cli_package_root`, `python`
and `python_sha256`. Automatic CLI setup supplies the package root. Admission
checks its complete pinned payload and licenses, rejects additional package
objects and verifies the explicit Python executable. Read grants cover the
CLI runtime and Python directory; grants exposing controller or evaluator
inputs are rejected. Runtime declarations and plans belong in local evidence,
not tracked machine-specific configuration.

Schema 2 adds `dependencies`, `installer`, `archive_directory` and `import_paths`.
`dependencies` references a frozen JSON specification by absolute path and
SHA-256; `installer` names the admitted UV executable. The optional archive
directory supplies already captured wheels. Missing wheels download from their
exact pinned official PyPI URLs. `import_paths` lists safe workspace-relative
source directories, such as `src`, which precede the dependency bundle.

The specification declares `schema_version: 1`, `python_version`,
`architecture: "AMD64"`, selected module `imports` and a complete `packages`
list. Each package declares canonical `name`, stable numeric `version`,
`extras`, wheel `filename`, official `url`, `bytes` and `sha256`. Only wheels
are admitted; source builds and unconstrained resolution are unsupported.
The selected Python must match the declared Windows x64 runtime.

Each attempt automatically installs that graph into a fresh private target
using uv with hashes, offline resolution, binary packages and copied files.
The installer uses a private temporary cache. The controller removes it when
installation finishes or raises an error. The attempt retains native setup
logs, requirements, wheel bytes, selected import origins and a complete
file and directory inventory.
The subject receives a read grant for the package directory and an explicit
tool-only `PYTHONPATH`; controller credentials and package paths remain separate.
Inventory drift before or after grading withholds the score. Each attempt has
its own writable installation target; existing profiles are preserved.

On Windows, the dependency checker and subject shell give Python the same
extended-length path to the admitted package directory. The subject searches
its declared source directories first. Inventory verification and the subject's
read grant use the installed directory.
[Windows path formats](https://learn.microsoft.com/en-us/windows/win32/fileio/maximum-file-path-limitation) · [Relocation qualification](../artifacts/research/2026-12-13/windows-native-dependency-paths/review.json)

To qualify a dependency specification separately, run:

```powershell
.\dev.ps1 python tools/prepare_subject_dependencies.py `
  --specification <frozen-specification.json> --python <admitted-python.exe> `
  --output .venv/trial-dependencies/qualification-a
```

The managed launcher provisions and explicitly binds UV. A direct invocation
must supply its admitted executable with `--installer`; no host PATH lookup is
used. Selected imports are checked against the owned installation. This does
not prove every transitive import or every task-specific build command works.
Use unchanged project checks inside the subject sandbox to qualify each task.
[Installer qualification](../artifacts/research/2026-12-13/uv-01315-managed/review.json)

The native trial controller admits the frozen plan before creating the attempt
directory. It checks the destination against the plan, baseline capture,
captured source tree, and admitted runtime roots. A plan or destination error
in this step returns a structured `harness_error` with exit code 2 before
creating evidence at the requested path.

Attempt evidence retains its exact plan, input assets, implementation sources,
launch, transcript, process result, collection and native grading result.
Changed frozen inputs withhold the score. Credentials remain in the controller
and their binding closes before collection; no desktop profile is imported.
The controller and subject shell each have a private PowerShell module analysis
cache. The subject cache lives in its reserved runtime profile, outside the
captured source files.

On Windows, the runner reserves temporary paths within the path budget
qualified for the pinned native shell. A long redirected temporary directory
can stall basic shell commands before they produce output. The runner first
tries the system temporary directory, then resolves the default Local AppData
through Windows and reserves fresh sibling workspace and controller
directories there if needed. If neither location is usable, set `TEMP` and
`TMP` for the controller process to a short, writable local path. Storage
checks cover the selected location.

The Python dependency installer and import checker use a separate short-lived
profile in that owned scratch root. Their wheels, installed packages and
diagnostics stay in the requested attempt directory. The Windows controls
reproduced the timeout with a 261-character installer temporary path and
verified both phases from a 231-character evidence directory after moving
the profile. [Path and cleanup controls](../artifacts/research/2026-12-14/architecture-audit-and-locks/review.json)

Inspect the recorded command outcomes of a completed or interrupted attempt:

```powershell
.\dev.ps1 python tools/analyze_native_trial_commands.py --attempt <attempt-directory>
```

The analyzer verifies the transcript's recorded SHA-256 before reading its
events. Its JSON reports zero exits, nonzero exits, and commands observed
without an exit. It counts adjacent identical nonzero commands when the
previous command finished before the next appeared. A turn boundary or an
intervening tool action breaks the streak. The summary contains counts and
evidence hashes. Use the grader result for the task score and the private
transcript for command details.

### Interpret a partial transcript

A [JSON Lines](https://jsonlines.org/) record can be complete without a
final newline. The controller checks that record normally. A scored
attempt requires a complete transcript.

When recovery is enabled for an interrupted attempt, the reader can omit
an unfinished final object. It checks the [JSON syntax](https://www.rfc-editor.org/rfc/rfc8259.html)
at the cut, including incomplete escapes, numbers and UTF-8 characters.
Only complete events contribute commands or token usage. A terminated
invalid line or malformed trailing text invalidates the transcript. In
that case a missing command count means the measurement is unavailable.
Zero means the readable events contain no completed commands.

Keep the original transcript and process result together. Replay both
before comparing a changed parser with an earlier report. The
[interruption checks](../artifacts/research/2026-12-15/interrupted-trial-transcripts/review.json)
include the archived harness error whose result lacks a command count.

This adapter uses a Windows subject and a Linux grader. It does not reproduce
the publisher's complete agent harness. Task-specific subject dependency
readiness still requires its own qualification. Tasks depending on POSIX executable modes need additional
admission because the current capture contract records source bytes. A frozen
single-attempt plan also does not establish independent sampling, contamination
controls or a matched efficacy experiment. Those remain requirements before
counted model comparisons or commercial-readiness claims.

## Go repository verifiers

Native grading task schema 4 adds a `go_environment` to the requirements for
an original publisher pytest verifier. Declare the exact Go release and
executable hash in the pinned Linux x64 image, a setup timeout and explicit
guest memory, CPU and temporary filesystem budgets. List the offline proxy
records by portable `module/@v/version.extension` target, absolute asset path and
SHA-256. Each version has its original `.info` and `.mod` bytes, with a `.zip`
when the graph needs the module source. The proxy fits within the 48 MiB input
budget and shares the native packet limit with the other task assets.

The runner checks the image's Go executable and prepares the dependencies with
the publisher's `go mod download` command on a private copy of the frozen
starting tree. Freeze the publisher's starting tree after any setup that
changes module declarations. The original pytest command then evaluates the
actual submitted tree under the same unprivileged identity and offline module
graph. The runner verifies the proxy bytes before setup and after evaluation.

Publisher and independent grading retain the original case inventory and
threshold. A missing frozen dependency stops setup and produces an unscored
attempt. A malformed submission proceeds to the original verifier. Supply
identical compiler and proxy payloads, neutral setup, and resource limits to
every compared subject. Qualify the actual subject tools and any other enabled
publisher stages before running a model.

## Account, quota and model metadata

Use a fresh source-bound native plan to check the existing official CLI sign-in
without starting a thread, model turn or subject command:

```powershell
.\dev.ps1 python tools/check_native_trial_readiness.py --plan .venv/benchmarks/run-plan.json --output .venv/readiness/run-1
```

Prepare the plan and admitted runtime as described above; regenerate source
identities after implementation changes. Automatic tool setup is described in
the [installation guide](installation.md). The output directory must be new and
separate from authentication, runtime and tracked source inputs.

Add `--summary` for a smaller console report with the eligibility decision,
reason codes and actionable diagnostics. It preserves the exit status and
the full `readiness.json` written by the check.

Exit status 0 means the selected CLI profile supplied eligible account/quota/model
metadata. Status 1 means metadata did not establish eligibility; status 2 means
setup or execution was incomplete. The checker requires a ChatGPT account,
explicit permission for ordinary included usage, consistent account identity
before and after the reads, and a complete model inventory supporting the
requested model and reasoning effort. It requests no token export, interactive
login, Reserve operation or explicit forced refresh. Native authentication can
still refresh credentials when its normal lifecycle requires it.

The metadata check accepts a declared sign-in profile with global instruction
entries and reports their presence from filesystem metadata. Subject launch
still requires an instruction-free profile and a source-bound execution
qualification.

The checker uses disposable controller and workspace directories separate from
the report path. This gives native SQLite a shorter temporary path on Windows.
It removes the scratch directories when the check closes and discards raw RPC
responses and stderr. The evidence directory retains implementation sources,
process results, sanitized decisions and an account-identity hash. The official
CLI maintains its normal sign-in state in the declared profile.

Codex CLI 0.172.0 passed 13 synthetic readiness controls covering account and
model metadata, refresh, profile inputs and configuration stability.
[Codex CLI 0.172.0 qualification](../artifacts/research/2026-11-25/codex-0172-runtime/review.json)

The live metadata check listed GPT-6.1 Sol with high reasoning effort and
confirmed ordinary account usage.
[Live metadata evidence](../artifacts/research/2026-11-25/official-signed-metadata/review.json)

The [11 native controls](../artifacts/research/2026-11-11/native-account-readiness/review.json)
include successful metadata, unavailable or denied usage, an unavailable model,
global instructions and rejected refresh. Transient refresh failure can still
return a ChatGPT account; permanent rejection can return a null account without
a JSON-RPC error. Neither account presence nor RPC success proves refresh success.

The check also reads configuration before and after its metadata requests.
Invalid responses, changed effective configuration or origin versions, and an
explicit `model_catalog_json` override withhold metadata eligibility. Raw
configuration, instructions and origin paths stay in memory. Equal snapshots
do not freeze a shared profile; a native model catalog can still be bundled or
cached. The absence of an explicit override does not establish live model entitlement.

This check honors app-server's selected profile configuration. The subject's
`exec --ignore-user-config` has a different loading contract. Configuration
concordance, shared-profile stability and the complete trial boundary remain
unproved. Completed metadata results explicitly mark configuration matching and
full trial qualification as false. Native controls confirmed that isolated exec
ignored a valid profile catalog marker; deliberately removing its isolation flag
exposed the marker and withheld the result. This is a scoped scripted control,
not evidence about a real model or all cache channels. See the
[configuration review](../artifacts/research/2026-11-11/native-configuration-readiness/review.json).
Identity fields are qualified for
the pinned native CLI wire format; absence is not inferred identity. Eligible
metadata does not open the model-launch guard, prove future quota or establish
model effectiveness. No real account, keyring or TLS route was qualified by the
synthetic controls.

Eligible metadata also does not establish live model entitlement, inference
success or a specific backend weights snapshot.

## Vendor catalog and shared-profile limits

The admitted CLI is 0.177.4. Native signed-in subjects use the unmodified model
catalog from that exact public source commit, through the supported
`model_catalog_json` option. Both maintained runners verify executable and catalog
sizes and hashes before execution and again before grading. Execution evidence
retains the public pin and binds it to the protocol source digest; archived command
validation does not require the original host installation. All experimental
conditions use identical vendor metadata and retain the vendor's default model
instructions. The 0.172.0 and 0.177.4 public catalogs list `gpt-6.2-sol` with
`max` reasoning. The listing gives the benchmark its requested settings.
Account eligibility and the model actually served require live evidence.

The context qualifier records the first request from the native CLI to an owned
scripted loopback peer. Each condition makes the same explicit skill request.
A project skill in the positive control proves that the client includes the
skill body when it is available. The clean baseline and intervention share the
same runtime options, and the intervention adds only its declared prompt suffix.
The qualifier checks the recorded request and verifies process cleanup.
[Codex CLI 0.177.4 qualification](../artifacts/research/2026-12-13/codex-0177-runtime/review.json)

The qualifier also installs one synthetic skill in its private user profile. The
current native options let the client append that skill body to the request.
Disabling its exact `SKILL.md` path through `skills.config` restores the
baseline request. A separate inventory and activation control confirmed
that the native snapshot flag leaves user-scope skills enabled when the client
needs discovery. Disabling one entry leaves other enabled user skills available.
[User-scope controls and replay](../artifacts/research/2026-12-14/native-user-skill-scope/REPRODUCE.md)

### Check that the comparison changes only the intended instructions

To capture the five anonymous requests on Windows, set `$cli`, `$python` and
`$git` to the verified executables for the study. Set `$cliRoot` to the pinned
`runtime_root` under the admitted CLI package and `$output` to a new absolute
directory under this checkout's `.venv`. Keep the CLI and Python runtime
directories separate from the subject workspace and controller home.

```powershell
./dev.ps1 python tools/qualify_trial_context.py --cli $cli --python $python --git $git `
  --readable-root $cliRoot --readable-root (Split-Path -Parent $python) --output $output --json
if ($LASTEXITCODE) { throw "Context capture failed" }
./dev.ps1 python tools/qualify_trial_context.py --check --output $output --json
if ($LASTEXITCODE) { throw "Context verification failed" }
```

Use the same CLI and checkout as the original run. The check
rereads the native requests and compares the recorded specification with
the one defined by the controller. A changed specification requires a new
qualification.

Each request must have internally consistent model, effort, session, turn,
window and prompt-cache metadata. Sessions and turns must be distinct across
the five captures. The four paired captures must agree on all other request
settings, including fields newly added by the client. The positive control
deliberately uses a different profile and permission setup.

An omitted top-level tools list and an empty one are equivalent here. The
client can also place tools in an `additional_tools` input item. Those
declarations must match, including JSON value types. The verifier retains
unknown options and compares the final user message with the declared
prompt. A separate control checks the exact extra message caused by an
enabled synthetic skill.

The [native replay results](../artifacts/research/2026-12-15/native-request-comparison/review.json)
cover scripted local requests. They establish neither a signed-in session
nor the model that a remote service would actually serve.

### Check the baseline for unrelated skills

Run the following command on Windows with a fresh, trusted local result from
`qualify_trial_context.py`. Use the same checkout and toolchain. Substitute
the directory containing `qualification.json` for `<context-output>`.

```powershell
./dev.ps1 python tools/qualify_skill_inventory.py --qualification <context-output> --json
```

The check uses an anonymous profile and a scripted local response. It asks
the client to [disable each discovered skill by name](https://learn.chatgpt.com/docs/config-file/config-reference)
for that invocation. The positive control must load three synthetic skills
from the following locations.

| Scope | Fixture location |
| --- | --- |
| User | `$CODEX_HOME/skills` |
| Repository | `.agents/skills` in the workspace |
| Project configuration | `.codex/skills` in the workspace |

The [skill discovery guide](https://learn.chatgpt.com/docs/build-skills)
describes the repository and user locations. The pinned
[client implementation](https://github.com/openai/codex/blob/50c90d2e9294930c2a5ee77eb106498f1e2a096e/codex-rs/ext/skills/src/host_roots.rs#L136-L178)
also checks a project's configuration directory. A temporary skill in that
directory reached a request while the original before and after listings
agreed. See the [reproduction and results](../artifacts/research/2026-12-15/native-project-skill-isolation/review.json).

With all listed skills disabled, the same prompt must match the request made
before the fixtures existed. A paired prompt may add only its declared final
instruction. Comparison normalizes session identifiers, timestamps and the
private launcher directory. Tool declarations and model settings remain in
the comparison.

### What the comparison checks

The first scripted request initializes client state. Its normalized contents
must match a second request under observation. Both the app server and the
command-line client use the same private
[`sqlite_home`](https://learn.chatgpt.com/docs/config-file/config-reference)
outside the instruction directory. This separates routine database creation
and cleanup from changes to the filenames in the profile.

The controller requests [fresh skill listings](https://learn.chatgpt.com/docs/app-server)
before and after each guarded request. It rejects enabled skills, changes to
the listing and differences outside the declared intervention. It compares
the outside entries against the original inventory when the fixture set
changes. A name match alone cannot establish that the same file was listed.

The Windows controller holds the disposable directories open and registers
[change notifications](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-findfirstchangenotificationw)
before discovery.

- It watches the profile's `skills` and `.agents` trees and the workspace's
  `.agents` and `.codex` trees recursively. Each transient test adds and
  removes an unmentioned skill within one request. The controller must detect
  the change even when both listings and the request match.
- Before either guarded listing runs, the controller opens the files in all
  four disposable trees with [read sharing only](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/nf-ntifs-ntcreatefile).
  This includes reference files and scripts absent from the skill listing.
  An existing writer prevents discovery. Reads remain available through
  the final listing. Every listed fixture entrypoint must already be held.
  Normal updates can resume after the handles close.
- Across those four trees the controller admits up to 1,024 entries (files
  and subdirectories), 1 MiB of UTF-8 relative paths and 32 components per
  path. A repeated parent counts in each path. An ambiguous name, a reparse
  point or an exceeded limit invalidates the run.
- The profile root must start without `AGENTS.md` or `AGENTS.override.md`.
  Each temporary global file must reach the captured request and invalidate
  the observation after removal.

A passing run reports four `transient_changes_rejected`, three
`protected_fixture_entrypoints` in the initial populated fixture and both
names under `global_changes_rejected`. A signal from the wrong directory,
a failed setup, a wait error or a failed handle close invalidates the test.

Inspect these fields together before interpreting a pass.

| Field | What it measures |
| --- | --- |
| `discovered_outside_watched_trees` | All entries outside the disposable trees, including disabled ones |
| `outside_by_scope` | External entries reported by the CLI under user or repository scope |
| `outside_enabled_before_controls` | External entries active in the original listing |
| `outside_enabled_with_controls` | External entries still active after disabling the listed skills. A passing control requires zero. |

When adding fixtures, the controller checks which external entries are enabled.
A matching total can conceal one skill replacing another. The report omits
names and paths. The pinned CLI's [user discovery rules](https://github.com/openai/codex/blob/50c90d2e9294930c2a5ee77eb106498f1e2a096e/codex-rs/ext/skills/src/host_roots.rs)
include both a configuration location and a home-directory location. A temporary
profile can therefore still see external entries. Keep shared user directories
unchanged. For an independent comparison, use an isolated runner and verify
its discovery sources separately. See the [native replay results](../artifacts/research/2026-12-15/native-paths-and-skill-activation/review.json).

The controller does not open external skill files or monitor their directories. Two identical
listings cannot exclude temporary changes there. A zero count also cannot
exclude a location that was empty when listed. A directory notification
can arrive after the check when a writer remains open. The read handles
cover existing files in the disposable trees only. The
[Windows controls](../artifacts/research/2026-12-15/native-fixture-resources/review.json)
exercise both writer conflicts and cleanup. They do not establish signed-in
isolation or authorize a counted trial. Repeat them after a source change.

### Other instruction sources

The catalog control addresses an observed channel: `--ignore-user-config` alone still permits
matching cached model instructions when online catalog refresh fails. Three
scripted controls exercise the maintained repair, an actual edit graded by the
original external verifier, and deliberate removal of the catalog option.
The [review](../artifacts/research/2026-11-13/native-vendor-catalog/review.json)
retains the initial failed online-cache hypothesis and the qualifying controls.
These results do not establish real model identity or complete profile isolation.

Global `AGENTS.md` and `AGENTS.override.md` remain a separate channel. The official
CLI loads them independently of ignored configuration and the project-document
budget. Admission rejects their presence without reading or modifying them.
A generated-profile control also proves that creating such a file after admission
can contaminate a request; admission checks do not freeze a shared profile.
Metadata-only discovery found a global instruction file in the actual sign-in
home, so that home remains ineligible. Do not move user files, copy credentials
or clear vendor base instructions to bypass this limitation. Complete launch
admission remains unqualified and the public model-launch guard stays closed.

## Qualified local image archives

The [automatic Node replay setup](../toolchains/native-node-replay/README.md)
downloads its pinned dependencies, builds a labelled local archive and runs
bounded native probes. It also retains implementation snapshots and supports
offline artifact verification. Its [qualification](../artifacts/research/2026-11-13/maintained-node-replay-setup/review.json)
distinguishes current-source controls from earlier native builds and reports
same-host byte reproducibility across ASCII and Unicode output paths. Complete
task admission and cross-host reproduction remain unqualified.

An unavailable publisher image must remain recorded as unavailable. A separately
qualified replay can use runtime schema 2, with the same `docker_cli`,
`docker_cli_sha256`, `endpoint` and `engine_id` fields as schema 1:

```json
{
  "schema_version": 2,
  "image_reference": "sha256:<configuration digest>",
  "image_archive": "<absolute path inside this checkout's .venv>",
  "image_archive_sha256": "<archive digest>"
}
```

Include the four common fields in the actual runtime document. The example is a
field guide, not an executable configuration. Generate paths from the current
checkout and hashes from the admitted files; do not copy another host's runtime.

The controller first checks the exact configuration ID on the qualified engine.
If it is missing, it verifies the archive hash, its sole image, Linux AMD64
platform, configuration digest, layer content addresses and declared filesystem
metadata before loading it. Archives must be untagged so the replay cannot
replace another image's tag. The flat format accepts only declared members.
A Docker save with a single-image OCI index and a matching Docker manifest may
also include independently content-addressed auxiliary metadata. See the
[archive verification guide](native-image-archives.md).
An already installed exact image ID needs no archive read or registry request.
Container ownership, resource limits, network policy and cleanup leases apply to
both runtime schemas.

The [Node replay qualification](../artifacts/research/2026-11-13/node-local-replay/review.json)
keeps the publisher's Node 20/22 Enroot export recipes separate from a modern
Node 26.13.1 replay. The replay preserves the pinned Python base layers, adds a
checksum-verified official Node distribution, and prepends its binary directory
to PATH. Foreground assembly uses the reviewed official `crane` output operation;
it creates no build daemon and performs no registry write. Generated archives and
host-specific runtime documents stay in ignored private state.

Runtime probes qualify Node, npm and npx only. They do not establish task
dependency readiness, equivalence to the publisher environment, successful
evaluation of the twelve-task frame, or improvement from the skill collection.
