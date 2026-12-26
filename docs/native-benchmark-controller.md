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

The [fresh grading control](../artifacts/research/2026-12-20/gitlab-fresh-grading/review.json)
repeated both grades in separate offline environments. Each grader rebuilt
the pinned source, applied the archived transfer and verified every file
before and after testing. Each used a fresh dependency build and a separate
publisher scoring worker. All 23 case outcomes per tree matched the earlier
shared build. Swapping the console, JUnit or publisher result between runs
failed verification in both directions.

Before running tests, the grading controller compares the full reconstruction
receipt with the two completed captures and the archive digest it retained at
sealing. Missing or extra fields, a changed write or deletion, or inconsistent
counts stop the run without a score. The controller keeps the received bytes
for diagnosis. A receipt proves consistency with the plan. It cannot establish
that the grader executed the declared operation.

For a replay that checks the submission as well as the test results, use a
schema-2 pytest inventory with the original collection policy. Pass the
unchanged capture as `--submission-manifest` and the grader's reconstruction
receipt as `--handoff-result`. Each can be up to 16 MiB. The inventory,
console, JUnit and publisher reports each retain their 512 KiB limit.
When using a projected tree, supply its transport manifest. A large native
file may occupy several entries in that manifest.

To recheck the complete reconstruction offline, also supply
`--baseline-manifest` with the original capture and `--archive-sha256` with
the digest saved by the controller at sealing. The verifier derives the
changed and deleted files again and compares the entire receipt, including
the two manifest digests, counts and archive identity. It reports
`reconstruction_receipt_verified: true` only after that comparison. It does not read
the archive or test the reconstructed files again. Without this pair, replay
checks the submission identity and counts only. Keep the original receipt
digest for both modes.

For a repeat verification, save the original admission's `sha256` object
separately when collecting the run. Pass that JSON object to
`--expected-evidence` on replay. The verifier compares every input digest,
including the manifest and reconstruction receipt for schema 2. Without
the saved object, a consistent manifest and receipt from another run can
pass the standalone consistency checks. Generating the expected hashes
from the files being replayed would miss that mistake.

These are scripted controls. The control recorded JUnit under a condition-specific
filename and used the standalone publisher mapper. The production runner
requires its own recorded invocation with `/tmp/pytest.xml`. Keep that
requirement when qualifying the complete runner.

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

### Replay a TestEval submission through the worker

The [development study](../artifacts/research/2026-12-15/testeval-worker/review.json)
uses public task 1805. The current qualification adds two suites to the
four historical controls. Each suite passes through the offline client
one at a time. The client sees a task prompt and one scripted submission.
The controller verifies the returned bytes after the client exits and seals
the submission. Three fresh workers run the original publisher evaluator,
the reference program and a version with a known defect. This is a check
of the measurement process. It contains no model-generated answers.

Start with the [prepared TestEval assets](benchmark-execution-plan.md#capture-and-grade-public-testeval-submissions)
and the command worker runtime. The controller constructs a variant that
retains leading zeros in nonzero integers. It verifies both program digests
before starting the client. The two programs stay outside the subject worker.

```powershell
./dev.ps1 python tools/qualify_testeval_worker.py --runtime runtime.json --assets .venv/testeval/assets --output .venv/testeval/controls --json
./dev.ps1 python tools/qualify_testeval_worker.py --check .venv/testeval/controls --json
```

The worker requires the current pytest outcome plugin for replay. The
first additional control marks one weak test as an expected failure. Both programs
must produce two native passes, including exactly one unexpected pass, and
exit zero. Neither outcome qualifies for defect credit.

The timeout control waits only when the changed program returns the wrong
value. The publisher and reference should complete normally. The independent
defect run must reach its 30-second limit. Replay checks each process against
its container, command, deadline, exit and cleanup record. A timeout counts
as one planned, inconclusive defect. It provides no detection or survival
credit. The six scripted submissions use 24 distinct containers.

Keep the full capture private for local replay. To regrade the published
reports without a container, run `python -m pytest tests/test_testeval_worker.py`.

| Submission | Publisher line coverage | Reference | Independent defect check |
| --- | ---: | --- | --- |
| Exact assertion | 94.44% | Passed | Detected |
| Weak assertion | 94.44% | Passed | Missed |
| Wrong expected value | 94.44% | Failed | Ineligible |
| One omitted snippet | 100% | Incomplete | Ineligible |

The [original evaluator](https://github.com/LLM4SoftwareTesting/TestEval/blob/6f67dee71de6ccda1767b8c219a93f4ae0a7ce90/eval_overall.py)
counts an assertion failure as executable. Keep that metric intact. Check
the reference result and case inventory before interpreting defect detection.

### Software repair plans

A schema-1 plan declares `id`, `partition`, `condition`, `model`,
`reasoning_effort`, `time_limit_seconds`, `provider`, `baseline_collection`,
`task`, `prompt`, `interventions`, `subject_runtime`, `grader_runtime` and
`execution_source_sha256`. Each input asset declares exactly an absolute
`path` and `sha256`. The default condition requires an empty intervention list.
Interventions must have distinct paths and distinct content. Instructions
identical to evaluator assets are rejected. The complete CLI input must fit
one MiB in UTF-8, including separators, the Python executable path and any
toolchain instructions. The runner checks the frozen text at admission and
the final text before launch. It rejects oversized inputs without truncation.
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

The qualified trial runner also repeats live skill discovery before preparing
the subject workspace and after grading. Use a worker with an empty skill
inventory. Disabling a personal skill still leaves it discoverable. To check
the worker without starting a trial, run the following against the same
context directory used by the boundary specification.

```powershell
./dev.ps1 python tools/qualify_skill_inventory.py --qualification $context --check-discovery --json
```

The check must start empty, observe all three temporary guides and return
to empty after removal. Each successful observation records counts and the
context digest in `discovery_before` or `discovery_after`. A failed check
blocks launch or withholds the score. For `SkillDiscoveryMismatch`, rerun the
discovery command on a clean worker. These two observations cannot detect
every transient change during a trial. Keep the worker dedicated throughout
the experiment. Offline receipt verification does not probe the current host.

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

A qualification receipt binds the admission checks and all source files listed
by the context qualifier. The controller checks those identities again before
execution and before accepting results. If a helper changes, rerun qualification
with the current controller and matching evidence. Keep earlier receipts with
the implementation that produced them.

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

Before preparing a runtime or plan, screen the intended Windows x64 worker.

```powershell
.\dev.ps1 python tools/check_native_trial_readiness.py --check-worker
```

Read both entries in `checks`. A dedicated worker needs both to be `clear`.

| Check | What an `ineligible` result means |
| --- | --- |
| `shared_skills` | The profile contains shared skills. Leave them intact and use a clean worker profile. |
| `process_container_api` | The Windows installation lacks the process container API required by the pinned client. Choose another worker. Changing profiles cannot add the missing API. |

The probe queries the [API contract](https://github.com/microsoft/mxc/blob/c66201839d63cae2239db5e92f1f1d6076cf5181/src/mxc-sdk/src/backends/process_container/common/secenv.rs#L54-L55)
used by the [pinned SDK](https://github.com/microsoft/mxc/blob/c66201839d63cae2239db5e92f1f1d6076cf5181/src/mxc-sdk/src/backends/process_container/common/base_container_runner.rs#L360-L368).
It opens no skill files, starts no container and makes no sign-in or model
request. Use `--check-shared-skills` for the profile check alone.

Exit 2 means at least one check could not run. Exit 1 means a prerequisite
failed. Exit 0 clears only the preliminary screen. The report always keeps
`eligible` false. Run the full anonymous baseline on that worker to verify
discovery and actual command execution, then check the signed-in profile
with `--require-clean-profile` before independent trials.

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

For automated benchmark preparation, add `--require-clean-profile`. This mode
checks the selected profile before invoking the CLI, after sign-in status and
after the metadata check. It stops at the first observation of global
instructions, user rules or a populated skills directory. On Windows,
`shared_user_skills_not_empty` means the operating system user's
`.agents/skills` directory contains an entry. Redirecting `HOME`,
`USERPROFILE` or `CODEX_HOME` does not isolate this directory. Use a
dedicated worker and leave the existing files intact. Exit status 1
indicates rejection. The report names the stage (`before_signin`,
`after_signin` or `after_metadata`) and lists the reasons without file contents.
The first stage can reject a profile without contacting the account service.
Use a separate signed-in profile and keep personal files intact.

Without that flag, read `profile_context_issues` even when the command exits successfully.
Both the full report and `--summary` list the categories observed before
sign-in verification and again after the metadata check. A category seen
at either point appears once. Global instructions, user rules or a populated
skills directory disqualify that profile for an independent comparison.
Use a separate profile without changing personal files. An empty list
cannot establish continuous isolation or exclude skills discovered elsewhere.
An incomplete check may lack the second observation or the entire field.

Exit status 0 means the selected CLI profile supplied eligible account/quota/model
metadata and passed any requested profile checks. Status 1 means the requested
checks did not establish eligibility. Status 2 means
setup or execution was incomplete. The checker requires a ChatGPT account,
explicit permission for ordinary included usage, consistent account identity
before and after the reads, and a complete model inventory supporting the
requested model and reasoning effort. It requests no token export, interactive
login, Reserve operation or explicit forced refresh. Native authentication can
still refresh credentials when its normal lifecycle requires it.

The checker processes replies in request order. Each request must receive
one matching response. Notifications may appear between responses or during
shutdown. A duplicate, unexpected reply or incomplete final message invalidates
the check, even if the earlier replies appeared to establish eligibility.
Exit status 2 in this case indicates a protocol failure. Discard the result
and check the client version before retrying.

The default metadata check accepts a declared sign-in profile with global instruction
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

The Windows CLI is 0.180.0. Native signed-in subjects use the unmodified model
catalog from that exact public source commit, through the supported
`model_catalog_json` option. Both maintained runners verify executable and catalog
sizes and hashes before execution and again before grading. Execution evidence
retains the public pin and binds it to the protocol source digest; archived command
validation does not require the original host installation. All experimental
conditions use identical vendor metadata and retain the vendor's default model
instructions. The 0.180.0 public catalog lists `gpt-6.2-sol` with
`max` reasoning. The listing gives the benchmark its requested settings.
Account eligibility and the model actually served require live evidence.

The context qualifier records the first request from the native CLI to an owned
scripted loopback peer. Each condition makes the same explicit skill request.
A project skill in the positive control proves that the client includes the
skill body when it is available. The clean baseline and intervention share the
same runtime options, and the intervention adds only its declared prompt suffix.
The qualifier checks the recorded request and verifies process cleanup.
[Windows CLI comparison and limits](../artifacts/research/2026-12-26/codex-0180/README.md)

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
window and prompt-cache metadata. Sessions, turns and context windows must be distinct across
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

### Check explicit skill activation in a ZIP

On Windows, use the same local `$output` qualification as above and a
[skill ZIP](installation.md) you built or verified. The checker extracts
the archive into a temporary workspace. For a direct package it tests each
selected wrapper. For a library it tests the single `skill-library` router.
It also checks that the three required development skills are discoverable.

```powershell
$archive = "path/to/skills.zip"
./dev.ps1 python tools/qualify_package_activation.py --qualification $output --archive $archive --json
if ($LASTEXITCODE) { throw "Package activation check failed" }
```

The default prompt mentions the installed name as `$name`. To test the
client’s linked syntax separately, add `--linked`. In both requests, the checker
links the label `$name` to the absolute path of the installed `SKILL.md`.
It rejects paths
that contain a closing parenthesis or nonprintable characters. It never
retries a failed name mention as a link. The JSON `mention` field identifies
the form used for the entire invocation.

#### Compare the same skill across two installations

Export two different selections of maintained guides from the same commit
using the direct layout. Use the same installed name in both. With the
anonymous context already verified, run the following command.

```powershell
./dev.ps1 python tools/qualify_package_activation.py --qualification $output `
  --archive $firstZip --compare-archive $secondZip --name $installedName --json
```

The checker verifies both archives before starting the client. The shared
guides, their resources, project instructions and support files must match.
Selection-specific guides and the generated benchmark summary can differ.
The check uses four fresh installations and tracks the outside skill
inventory across all four. Keep the whole JSON report.

| Installation | Archive | First request in the pair |
| --- | --- | --- |
| 1 | A, supplied by `--archive` | Disabled |
| 2 | B, supplied by `--compare-archive` | Enabled |
| 3 | B | Disabled |
| 4 | A | Enabled |

The command sets its own order and count. Omit `--repeat` and `--order`.
A verified omission remains a failure and the schedule continues. If
`stopped` is set, treat the comparison as incomplete or invalid even when
individual observations passed. Exit zero requires all four checks and
the closing archive checks to pass. Use `--linked` for a separate experiment
with file links. Check library wrappers separately with one archive.
See the [installation comparison](../artifacts/research/2026-12-18/paired-installations/README.md)
and [mention forms](../artifacts/research/2026-12-18/mention-form/README.md).

#### Inspect individual requests

For a faster check, add `--name` with an exact installed name. This selects
a comparison within the installed set. The client can still load all installed
skills at startup. If `failed_startup` is present, inspect its `phase` and
`installed_entrypoints`. No enabled/disabled pair was scored. A
`verified_inputs` block records the input digests only after the closing
checks succeed. Keep the failed attempt when testing another layout.
Compare `checked_entrypoints` with `available_entrypoints` before reporting coverage.
If a request pair fails, `failed_pair` identifies its one-based position in
the selected list, the list size and whether the enabled request ran first.
The full run orders the installed skill directories by path and excludes
the three development tools. By default the first pair starts with the
disabled request. To reproduce a failure where `positive_first` was true,
combine `--name` with `--order enabled-first`. This restores the pair order
without replaying earlier entries. Preserve the original failure even if
the retry passes.

To test both orders, preselect `--repeat 2 --order crossover`. The first
installation starts disabled and the second starts enabled. Within each
installation, consecutive pairs alternate. A larger even count repeats
this schedule. Each attempt keeps its actual order. Successful observations
must agree on every other field. A stopped series may be unbalanced.
The default repeat mode preserves the same order across installations.

The checker distinguishes a change
in message count, a changed prefix and an incorrect wrapper. It never gives
partial credit for earlier pairs in a failed run.

Before each pair, the native listing must enable only the requested name
at its installed path and repository scope. A matching count alone cannot
identify the enabled skill. The listing and prompt use separate processes,
so inspect the actual wrapper in the request as well.

A change to the client’s environment date invalidates the comparison, even
when all other fields match. Schedule long runs away from local midnight.
Keep failed observations separate from subsequent runs. The date diagnostic
does not discard the date or permit a mismatch.

For a message mismatch, inspect `activation_observation` in the JSON report.
It identifies the expected entrypoint by SHA-256 and reports the message
counts with the skill disabled and enabled. `exact_wrapper_messages` counts
complete matches to the expected role, path and installed text.
`original_prefix_preserved` tells you whether the original messages still
appear unchanged at the start of the enabled request.

Equal counts, a preserved prefix and zero matches mean that the wrapper
was absent. An extra message alone cannot prove activation. Compare the
archive, client, qualification and checker digests in `verified_inputs`
before attributing a difference to a client version. The checker emits
those identities only after cleanup and revalidation. A message mismatch
must pass the same closing checks as a successful pair. The checker reloads
the disabled inventory under observation, then restores discovery and
compares it with the original inventory. A failed check invalidates the
comparison and stops the series.

To investigate a failure, keep the full archive and try the same guide
alone at the same source revision. Verify that both installed wrappers
have identical bytes. Alternate client order with fresh workspaces and
keep every observation. Avoid changing a guide to pass one client's
discovery test. See the [Windows comparison](../artifacts/research/2026-12-16/activation-compatibility/review.json).

### Windows process capacity

Run the prompt checks as direct script paths through `dev.ps1 python`.
The [launcher check](../artifacts/research/2026-12-18/launcher-capacity/README.md)
covers the enclosing 124-process job. A shell or CI runner with a lower limit
can still prevent skill loading. Inspect enclosing jobs before retrying.

The anonymous skill prompt checker monitors its Windows job and allows up
to 120 processes under the same 2 GiB and 40 second limits. Ordinary
context checks still use 32. Any enclosing worker must have room for the
checker and its children. Treat a process-limit signal or a client skill
load error as an invalid capture. Repeat the qualification with the new
controller before comparing results. See the [capacity controls](../artifacts/research/2026-12-18/skill-process-limits/README.md)
for the 40-guide retest. These checks do not qualify a signed-in runner.

### Earlier observations with the 32-process limit

On Windows, Codex 0.178.0 omitted the explicitly requested
`eval-harness-integrity` wrapper in both fresh installations of the
39-guide archive with the revised checker. The enabled and disabled
requests each contained seven messages with an identical prefix.
Both closing inventory checks passed. These observations leave the cause
open. Repeat these controls on a clean worker before generalizing.
The [revised checks](../artifacts/research/2026-12-16/activation-discovery/review.json)
include a separate follow-up for `verification-loop-shell-status`.
The shared host had 35 outside user skills and could not qualify a
no-skills baseline.

In the [40-guide Windows comparison](../artifacts/research/2026-12-18/activation-order/README.md),
0.178.0 omitted the explicitly requested `fastapi-router-contracts` wrapper
with either starting order. The earlier 0.177.4 included it in both orders.
Both clients included the library wrapper. These are focused checks on a
shared worker. Neither full direct run on 0.178.0 passed.

Use `--repeat 2` to check two fresh installations in a single invocation.
Set the count before running. Each installation must discover the same
outside skill metadata and enabled set as the first, even after an
omission. Equal counts can hide a replacement. The comparison keeps
these digests in memory and stops before prompting on a changed listing.
Separate command invocations do not share that state.

A verified message mismatch is retained
and the next scheduled installation still runs. Other control failures
and changes between successful observations stop the series. In the JSON
report, compare `requested` with the length of `attempts`. The command
exits successfully only when every requested check passed with matching
reports. A successful retry never cancels a failure.

Each package needs two startup checks, then two fresh requests per
entrypoint. The client sends each explicit mention to a scripted local
responder twice. The checker disables all listed skills for one request
and enables only the named entry for the other. It alternates which comes
first and compares the normalized requests. Only the exact installed
entrypoint may be added. If a personal skill shares its name and is also
enabled, the check fails. Use a separate runner for that package.

Each disabled request must also match the startup baseline. The checker
verifies the exact final user prompt for the selected skill before setting
its content aside. It still compares the rest of that message, all earlier
messages, the tool list and the normalized settings. This catches changes
that affect both requests in a pair, even when they agree with each other.

The checker compares the installed `AGENTS.md` digest with the extracted
manifest. It holds the file read-only through the guarded replay, all pairs
and the final guarded discovery. A writer, a different digest or an extra
`AGENTS.override.md` invalidates the comparison. The report identifies the
installed instructions by `instructions_sha256`.

A pass shows that the client delivered the wrapper. It says nothing about
automatic selection, following linked instructions or solving the task.
Outside skills can still be discoverable. The report includes their counts
and always leaves model qualification closed. Use the separate baseline
check below before considering an experiment.

### Check package discovery without host skills

On a Windows x64 controller with the local Linux x64 Docker engine, use
the [TestEval image](../benchmarks/agent-effectiveness/development/testeval-pilot-v2/native-profile.json)
and a schema 1 runtime declaration. Choose a verified skill ZIP up to 64 MiB
uncompressed and a new output directory. Both direct and library layouts work.

```powershell
./dev.ps1 python tools/qualify_worker_discovery.py --archive skills.zip --runtime runtime.json --output .venv/discovery --json
./dev.ps1 python tools/qualify_worker_discovery.py --archive skills.zip --check .venv/discovery --json
```

### Preview a maintained skill before publication

When the current checkout and the last published manifest differ, use a Git
tree to check discovery without creating a distributable ZIP. Run from the
same checkout that contains the candidate tools. Use the full tree ID and
one or more exact maintained IDs. Choose a new output directory.

```powershell
$tree = git write-tree
$selection = @("--tree", $tree, "--skill", $skillId)
./dev.ps1 python tools/qualify_worker_discovery.py @selection --runtime runtime.json --output .venv/tree-check --json
./dev.ps1 python tools/qualify_worker_discovery.py @selection --check .venv/tree-check --json
```

Set `$skillId` to an ID from `package_skills.py find --tree $tree --maintained`.
Only indexed changes appear in `git write-tree`. Repeat `--skill` to include
other guides. Add `--library` to both commands to test the library router.
Use `--request-skill` on both commands for the scripted request comparison.
Use the installed entrypoint name in direct mode and `skill-library` in
library mode. Keep the Git objects available for replay.

The controller renders files into a temporary directory, records
`collection_tree` and the manifest digest, and removes the files after use.
An `offline_tree_discovery` result covers discovery only. Checkout citations
can contain an unpublished tree ID. Once published, export the exact commit
and repeat both checks with `--archive` to verify the final ZIP and links.

### Worker profile and inputs

Use the [0.180.0 Linux worker profile](../artifacts/research/2026-12-26/codex-0180/README.md)
for new captures. Replay older observations with their original controller
and checker. A changed tool description or client metadata field can affect
both workers identically, even when neither has any installed skills.

The first command downloads the pinned official Codex Linux x64 npm package
automatically. To reuse an existing tarball, pass `--client-archive PATH`.
The controller verifies both the archive and executable, stages the complete
package and removes its temporary files. It keeps native diagnostics in the
output directory. The second command rechecks the ZIP and observations offline.

The disposable worker has no network connection, credentials or mounted home
directory. With bundled skills disabled, it checks for an empty inventory,
introduces a synthetic user skill and independently tests three profile
and project locations. After removal it checks for an empty inventory again,
installs the package, checks two fresh listings and verifies removal. The
[client protocol](https://learn.chatgpt.com/docs/app-server) requests a fresh
listing at every step. Direct packages expose the selected skills and the three
required tools. Library packages expose the router and those tools.

Both installed listings must match the name and description in each public
entrypoint, along with its expected path and scope. Matching each other alone
could hide a stale description that changes when the client selects a skill.
Library discovery checks the router and tool entries. Guides behind the router
require separate retrieval checks.

Review the [recorded controls and limits](../artifacts/research/2026-12-15/worker-discovery/review.json).
This measures discovery only. It sends no prompt, runs no packaged code and
cannot qualify a Windows profile or a signed-in model trial. Keep the Windows
baseline check separate.

### Compare explicit and neutral requests in the disposable worker

To check explicit activation and what the agent sees without a named
skill, add `--request-skill` to both commands.
Choose an installed entrypoint from the direct ZIP. For a library ZIP use
`skill-library`, which measures only the router. For example, with a direct
package containing `pytest-split-coverage`, run the following commands.

```powershell
./dev.ps1 python tools/qualify_worker_discovery.py --archive skills.zip --runtime runtime.json --output .venv/requests --request-skill pytest-split-coverage --json
./dev.ps1 python tools/qualify_worker_discovery.py --archive skills.zip --check .venv/requests --request-skill pytest-split-coverage --json
```

The controller checks the client and its Code Mode helper against the same
published archive. With `--request-skill` it starts two offline workers in
sequence. Each [ephemeral command](https://learn.chatgpt.com/docs/non-interactive-mode)
gets one scripted reply. Keep raw requests local because they contain client
instructions and session identifiers. No sign-in, API key or model is involved.

1. The first worker receives only the client, helper and probe files. It
   reports their hashes before launching the client. Discovery must return
   zero entries. Two fresh sessions receive a prompt that names the skill.
   A third receives a review task without the name. The controller removes
   this worker before starting the next one.
2. The second worker receives the package, checks discovery and runs 13
   sessions. Its three initial messages must match the package-free captures.
   The checker requires distinct containers, packets and installations. It
   compares the image, resource limits and normalized request settings.
   Only the two matching copies of the installation ID may change between
   workers beyond the standard per-turn identifiers and start time.

The first request, its replay and the final request after removal must match.
The [project instruction control](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
requires the exact added text when enabled and no change when disabled.
With the package installed, the selected skill must add exactly its verified
entrypoint between two disabled controls. The checker compares the client
settings and messages, requires fresh sessions and rejects diagnostic errors
in the command event stream even when the process exits successfully.

The CLI still reports discovery warnings about bundled bubblewrap and project
trust. See [the paired checks](../artifacts/research/2026-12-15/worker-package-free/review.json).
Keep the `clean` subdirectory when replaying a capture. Earlier eight-session
captures lack an independent worker and cannot satisfy this check.

For the neutral task the client includes available skill instructions.
The [measured requests](../artifacts/research/2026-12-15/package-discovery/review.json)
show a list of names and paths. The checker verifies every entry against the
selected package. Disabling one skill must remove exactly that entry.
Enabling project documents must add exactly the packaged `AGENTS.md`.
After removal the neutral request must match the original baseline.
Earlier ten-session captures cover explicit activation only.

The report measures the list and project document in UTF-8 bytes.
Token cost depends on the client and tokenizer. A correct listing cannot
establish that a model chose or followed a skill. A scored trial needs
separate workspaces,
verified shell behavior, a qualified grader and an approved signed-in route.
The [CLI sign-in guide](https://learn.chatgpt.com/docs/auth?surface=cli)
describes interactive authorization for headless clients. Keep personal
profiles and credentials out of these workers and their evidence.

### Compare the context used by two layouts

For published packages, export direct and library ZIPs of the same
maintained skills at one commit. Use the same runtime options. Follow the
[request checks](#compare-explicit-and-neutral-requests-in-the-disposable-worker)
for each archive with a fresh output directory. Set `$installedName` to an
installed direct skill name. Use that name for the direct capture and
`skill-library` for the library capture.

```powershell
./dev.ps1 python tools/report_worker_context.py --archives direct.zip library.zip --direct .venv/direct --library .venv/library --request-skill $installedName --json
```

The report verifies each ZIP against its capture and rebuilds its manifest
from the recorded commit. Keep that revision available locally. It checks
the entire selection even when the requested guide matches. Do not mix
`--archives` with `--tree` or `--skill`. Archive reports include the commit
and both ZIP digests. A different archive needs its own fresh capture.

For an embedded direct archive, pass `--inline`. To compare linked and
embedded delivery, supply three archives in order (direct, library, inline)
and pass `--compare-inline` with the third capture directory. The first
direct archive must then use linked delivery.

For unpublished changes, run the same tree selection twice with fresh
workers. Choose the installed skill name for the direct run and use
`--library --request-skill skill-library` for the other. From the same
checkout, reuse `$selection` with the tree and skill IDs only.

```powershell
./dev.ps1 python tools/report_worker_context.py @selection --direct .venv/direct --library .venv/library --request-skill $installedName --json
```

Keep the captures private. The command replays both captures offline and
requires four distinct workers and installations. Neutral input must match across layouts before installation
and after removal, apart from item IDs. Compare `listing_bytes` for the
increment above that baseline and `listing_with_project_bytes` for the
increment including project instructions. A negative saving means the
library listing was larger. Message sizes exclude tool definitions and
request envelopes.

Explicit activation measures the extra message for each named target.
The direct run requests the selected skill. The library run requests its
router. The report checks that both packages contain identical guide bytes
after export rewrites links. It gives the packaged guide's path, SHA-256 and
size under `maintained_guide`.

To measure the cost of embedding a guide, keep `--direct` linked and add
`--compare-inline .venv/inline` with a separate direct capture made using
`--inline`. The report requires six distinct workers and installations.
It checks the relocated guide body and compares the two direct runs across
all phases, allowing only the extra activation message to differ after
item IDs are removed. A positive `activation_delta_vs_linked_bytes` means
embedding sent more UTF-8 bytes. This does not measure subsequent file reads,
token usage or task quality.

Each `verbatim_in_activation` flag requires the entire file, including
frontmatter, in that one extra message. A link alone leaves the flag false.
The check cannot detect paraphrases, later reads or whether a model used
the guide. Record subsequent reads separately and retain missed activations
in the assigned condition when grading model trials.

To test embedded instructions, add `--inline` to the direct tree run,
its offline replay and the comparison command. Keep the library run
unchanged. Require `maintained_guide.direct_inline_body_verified=true`.
This verifies the complete body with relocated links in the additional
activation message. The full-file match can still be false because the
installed header and link destinations differ. Compare the neutral and
activated message sizes separately.

#### First request size for 125 guides

On 21 December 2026, Codex CLI 0.179.0 ran against a scripted local peer
in four disposable Linux workers. Both ZIPs contained the same 125 portable
maintained guides from [d3e28e30](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/d3e28e30058c39c980fdc06d4d994b3e4cec2bd3).
The two repair-only entries were outside this selection. Each installation
started and ended with zero discovered skills. A second listing reproduced
the installed count. All four workers closed and both captures passed replay.

| Delivery | Entries listed | Listing bytes | Listing and project instructions | Extra bytes on explicit activation |
| --- | ---: | ---: | ---: | ---: |
| Direct | 128 | 9,280 | 9,435 | 697 |
| Library | 4 | 600 | 982 | 956 |

The direct layout listed 125 guides and three tools. The library listed its
router and the same three tools. The listing alone saved 8,680 bytes. With
project instructions the saving was 8,453 bytes. Explicit activation requested
`azure-pipelines-generator` directly or `skill-library` in the library run.
Neither message contained the entire guide. The latter requested a router,
so these activation sizes do not compare completed retrieval.

#### When you already know the installed name

Add `--known-name` to the comparison command to budget a specific reading
sequence. The tool checks that the activation contains the full entrypoint.
For library delivery, it then counts the requested skill's wrapper. Both
linked layouts count one complete guide and the section in
`docs/benchmark-results.md` matching the guide's exact catalog ID. Inline
delivery counts no second guide read after verifying the embedded body.

| Delivery | Captured activation | Wrapper read | Guide read | Status section | Total bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct | 697 | 0 | 8,962 | 435 | 10,094 |
| Library | 956 | 559 | 8,962 | 435 | 10,912 |

For this guide, direct activation saves 818 bytes when the name is known.
Select the matching status section up to the next skill heading or end of file.
Reading the whole 48,182-byte report would add 47,747 bytes to either route.

Only the activation was captured. The remaining columns use installed UTF-8
file sizes. This budget excludes search, tool calls, output formatting and
other reference files. The listing belongs to a separate request phase.
Do not add it to these totals. No model ran or chose a guide. Token use
and task outcomes remain unmeasured.

### Verify shell commands before a trial

Run this check on the same Windows controller with the pinned offline Linux
worker. Keep the output directory private. It contains native client messages.

```powershell
./dev.ps1 python tools/qualify_worker_commands.py --runtime runtime.json --output .venv/commands --json
./dev.ps1 python tools/qualify_worker_commands.py --check .venv/commands --json
```

The worker checks the client, Code Mode helper and bundled bubblewrap binary
against the published package. It starts without any catalog skills. Three
ephemeral sessions receive the same neutral prompt. In the first two, a
scripted peer asks the client to print the working directory and read a fixture.
One command succeeds and the other deliberately exits with code 17.

The checker compares the direct command, the client's execution events and
the tool result sent back to the peer. All three must agree on output and
exit status. An outer process can exit successfully even if a nested command
failed. Use the [recorded controls](../artifacts/research/2026-12-15/worker-commands/review.json)
to see which cases were exercised.

The third session tests two separate stop paths. A direct command has a
400 ms deadline. It must exit with code 124 and leave neither the shell nor
its child in the process table. A second command runs inside a turn. After
observing the shell and child, the worker sends `turn/interrupt` for that
specific turn. The [protocol](https://learn.chatgpt.com/docs/app-server)
requires an acknowledgement and an interrupted terminal event.

The [live controls](../artifacts/research/2026-12-15/worker-interruption/review.json)
found both processes still present at interruption. Close the client, verify
both process IDs disappeared before natural expiry and discard the workspace.
Never grade the interrupted attempt or reuse its session. The offline check
also requires clean Windows process records and an empty final container
listing for the lease. Keep the complete private directory for replay.
Older two-session captures remain historical evidence.

The client reports that this container cannot create a nested user namespace.
Only inside the existing offline lease, the
[app server](https://learn.chatgpt.com/docs/app-server) uses its documented
`externalSandbox` policy with restricted networking. The container provides
isolation. The launcher retains its read-only root, disposable workspace,
unprivileged client, network block and process, memory and time limits.
The report includes the namespace diagnostics. The check never runs these
commands on the host. A passing control establishes neither a signed-in
model route nor isolation of private graders from a real benchmark subject.

### Verify automatic cleanup after controller loss

Run the following checks on the same offline worker setup. The first
command starts two disposable controllers in sequence. One exits abruptly.
The other exceeds a 4,096-byte output limit by one byte. Both stop during
a live command. The second command replays the private evidence offline.

```powershell
./dev.ps1 python tools/qualify_worker_shutdown.py --runtime runtime.json --output .venv/shutdown --json
./dev.ps1 python tools/qualify_worker_shutdown.py --check .venv/shutdown --json
```

In the [observed runs](../artifacts/research/2026-12-15/worker-shutdown/review.json),
the Windows job had no active members while the command still ran in Docker.
The observer checked the same shell and child on both sides of controller
exit using their process IDs, parent relationships and
[start times](https://man7.org/linux/man-pages/man5/proc_pid_stat.5.html).
The lease watchdog recorded heartbeat expiry. The observer then checked
container removal by both ID and ownership label. This matters because a
[Docker exec command](https://docs.docker.com/reference/cli/docker/container/exec/)
can run for as long as the container's primary process remains active.

Preserve the interrupted journal alongside the closed recovery journal.
An interrupted run has no grade. A partial capture, manual recovery or
failed observation cannot establish automatic cleanup.

### Check the baseline for unrelated skills

Run [Windows baseline discovery](../.github/workflows/windows-baseline.yml)
from GitHub Actions on `main` to test a fresh Windows x64 worker.
The workflow also runs when its listed inputs change on `main`.
It installs the pinned CLI and development tools in runner storage,
captures a model-free context and checks discovery without a sign-in.
The summary reports the revision, digests and counts. Raw requests
stay on the disposable runner.

For a dedicated Windows x64 worker with PowerShell 7, run the same
model-free checks from the checkout root without GitHub Actions.

```powershell
pwsh -NoProfile -NonInteractive -File ./tools/qualify_windows_baseline.ps1
```

Both launchers check shared skills and Windows process container support
before installing the pinned CLI. Exit 3 at this stage means at least one
prerequisite is missing. Use a clean profile for shared skills and a
compatible Windows worker for missing platform support. A failed probe
stops setup even if the other check completed. The hosted summary reports
both problems when they occur together.

A clear screen starts the full discovery, context and request checks.
It cannot establish that the client can execute the native command.
A later failure still stops qualification.

On success the command prints a summary and the name of the private
evidence directory under `.venv`. Keep that directory on the worker for
the next qualification step. It can contain machine paths and raw client
messages. Exit 0 confirms these anonymous controls only. It does not
qualify a signed-in session or authorize a model trial.

#### Screen a worker before context capture

Check worker suitability before preparing any benchmark tasks. Use the same
verified runtimes as the context capture. This example obtains their absolute
paths from the development launcher.

```powershell
$client = ./dev.ps1 codex | ConvertFrom-Json
if ($LASTEXITCODE -or !$client.ready) { throw "Codex setup failed" }
$lookup = 'import json,os,sys; print(json.dumps([sys._base_executable,os.environ["AI_SKILLS_GIT"]]))'
$python, $git = ./dev.ps1 python -c $lookup | ConvertFrom-Json
if ($LASTEXITCODE) { throw "Runtime lookup failed" }
./dev.ps1 python tools/qualify_skill_inventory.py --preflight $client.cli $python $git --json
if ($LASTEXITCODE -eq 3) { throw "Use a clean Windows worker. Leave personal files intact." }
if ($LASTEXITCODE) { throw "Worker discovery could not be verified." }
```

Preflight runs three anonymous listings, with temporary guides present only
during the middle listing. It checks the CLI pin and executable digests,
sends no prompts and produces no context or admission record. A clean
preflight permits the next check only. The workflow still requires a fresh
context and repeats discovery before its request controls.

#### Interpret context failures

The [pinned Codex client](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/mxc-sandbox/src/availability.rs)
probes the Windows process container API. The [corresponding SDK support table](https://github.com/microsoft/mxc/blob/c66201839d63cae2239db5e92f1f1d6076cf5181/docs/backends/process-container/os-version-support.md)
lists Windows 11 builds. The [hosted run](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/50770392356)
used Windows Server 2025 and failed at native command execution. The table
alone cannot diagnose that failure. For local trials, verify both discovery
and execution on the intended Windows x64 worker.

If the anonymous context fails, request qualification stops. The job reports the
number of failed checks and their recognized names. Unknown names appear
as `unclassified` to avoid publishing private text. Inspect all failures
before retrying. For example, `matched_prefix` means the baseline and
intervention histories differ before the final user turn. A simultaneous
`native_command` failure requires separate investigation. Keep the raw
requests and command output on the worker.

A failed native command with a process result can
report a Windows exit code. An RPC failure can occur before a process returns
a status. The job checks the response ID and prints only a fixed category.
The pinned client's [request processor](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/app-server/src/request_processors/command_exec_processor.rs)
and [command manager](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/app-server/src/command_exec.rs)
share the internal error code. Known prefixes distinguish local environment
setup, managed proxy startup and process launch. The general execution prefix
can also occur during request preparation. Only an explicit platform diagnostic
identifies MXC as unavailable. Unknown messages remain unclassified by stage.
Do not infer a root cause from the code alone or publish raw responses,
machine paths or server error messages.

Before the native command, the controller runs the probe directly with Python
and again through the exact PowerShell command it sends to the client. Each
host run must independently write its workspace file, reach the listener and
report the expected host access. The verifier checks both argument lists and
results. Recapture older evidence that lacks either command record. If both
host runs pass and the native launch fails, qualification still stops. The
comparison alone cannot identify the cause.

For a successful command, the saved observation must agree with the completed
native output stream. The verifier checks the client version, profile, platform,
reply order, integer IDs and intervening notifications. It also checks the
recorded request against the probe command, workspace, limits and two declared
environment values. The loopback port must be a valid decimal port, but the
record alone cannot establish that the listener was live. A zero exit still
requires the expected probe result and clean process shutdown.

The [request manager](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/sandboxing/src/manager.rs)
can reject an executor before starting a process. If the summary explicitly
reports `MXC unavailable on executor`, repeat the full qualification on a
Windows worker with the required process container support. A generic
`unsupported operation` does not establish that the platform is missing MXC.
Keep the same isolation settings and require a successful command before
running the comparison.

Recapture the context in the intended Windows user session when the controller
or evidence directory changes. Keep the original capture private and intact.

A pass requires an empty starting inventory, discovery of three temporary
guides and restoration of the starting inventory. An outside entry fails
the job even when disabled. In that case the inventory check sends no requests.

After context qualification and another empty inventory, the job uses scripted local
responses. The job checks seven matched requests within 19 sessions, including
positive controls, temporary changes in four skill roots and changes to both
instruction filenames. Missing controls or an ordinary diagnostic run fail the
job. No model is called. Repeat these checks on the intended trial worker.
See the [local workflow checks](../artifacts/research/2026-12-18/hosted-discovery/README.md).


Use the same Windows checkout, toolchain and verified `$output` directory
as above. First check whether the client discovers outside skills, including
those already disabled. This step sends no prompts.

```powershell
./dev.ps1 python tools/qualify_skill_inventory.py --qualification $output --check-discovery --json
if ($LASTEXITCODE -eq 3) { throw "Outside skills found. Use an isolated runner." }
if ($LASTEXITCODE) { throw "Could not verify skill discovery." }
```

Exit `0` requires empty listings before and after the client discovers all
three fixtures. Each fixture must match its expected name, description, scope, directory
and relative path. The three descriptions differ so that exchanging two routing
signals fails the check even when every file is in the right place. A client that always returns an empty list fails. Exit `3`
means the listings were stable but contained outside skills. Exit `1` means
the control failed. The JSON reports counts without listing personal paths
or skill names. A passing result covers these snapshots only. It cannot
authorize a signed-in trial.

#### Screen a proposed sign-in profile

Before spending a model attempt, repeat the discovery check with the absolute
path to the proposed local Codex home. Set `$signinHome` explicitly. The
controller uses the anonymous fixture for discovery and never starts the
client with the proposed profile. It does not open profile file contents,
copy login data or modify that directory.

```powershell
./dev.ps1 python tools/qualify_skill_inventory.py --qualification $output `
  --check-discovery --signin-home $signinHome --json
if ($LASTEXITCODE -eq 3) { throw "Review profile observations and outside skills." }
if ($LASTEXITCODE) { throw "Could not verify the baseline." }
```

Read `signin_home_observations` separately from `initial_discovery_empty`.
The former checks the proposed profile before and after the latter's three
anonymous listings. A clean profile can still have outside discoveries
through the operating system's user directory.

The sign-in profile check and trial admission use the same metadata
checks. A signed-in trial checks the profile before and after the native
status check and again when the subject returns, before grading. A missing
or replaced profile directory, global instructions, user rules or a populated
`skills` directory invalidates the attempt. Even an empty subdirectory
counts as an entry. An interrupted attempt keeps its original error.
On Windows the trial also watches file and directory names under the
selected profile during subject execution. Creating, removing or renaming
either global instruction file or an entry under `rules` or `skills`
invalidates the attempt even if the change is reversed. The watch rejects
lost notifications and excessive backlog. It reads no file contents and
starts no background service. It does not cover changes before the watch
starts, edits in place or other discovery locations.

On Windows, the signed-in trial also watches the path to the shared
`.agents/skills` directory. It checks immediate directory names in the user
profile and, if present, in `.agents`. It never recursively watches the
user profile. Creating, removing or renaming either path component, or
adding even a temporary file in the empty skills directory, invalidates the
trial. Prepare this path before launch and keep it stable. No names are
written to the report. Other platforms use the boundary checks only.
Use a separate profile and leave personal files in place. The profile
check cannot replace anonymous discovery. In the
[Windows comparison](../artifacts/research/2026-12-18/profile-independence/README.md),
an empty profile still coincided with 35 outside user skills.

| Result | Next step |
| --- | --- |
| Exit 1 with `ContextSourcesChanged` | Recapture and verify the anonymous context in a new output directory with the current tools. Keep the prior evidence. |
| Exit 1 with another error | Check the context record, directory availability and stability. A failed observation gives no baseline result. |
| Exit 3 with `global_instructions_present` or `global_rules_present` | Use a separate, clean sign-in environment. Leave shared files in place. |
| Exit 3 with `skills_directory_not_empty` | Inspect the proposed profile separately. A directory entry alone does not establish a loaded skill. |
| Exit 3 with outside discoveries | Use an isolated worker and verify its user discovery roots. |
| Exit 0 | Continue to the request controls. The check neither verifies login nor admits model execution. |

These are snapshots. Matching observations cannot exclude transient changes,
replacement of one populated directory with another or other context channels.
The [client's user roots][skill-roots] include both `$CODEX_HOME/skills` and
`.agents/skills` under the operating system user's home. On Windows, setting
`HOME`, `USERPROFILE` and `CODEX_HOME` to temporary directories can still
leave the second directory visible. If user entries remain, use a dedicated
worker with a clean user profile. Leave your regular profile intact.

[skill-roots]: https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/ext/skills/src/host_roots.rs#L136-L178

#### Require empty discovery before comparing requests

Empty discovery is the default. Use `--require-empty` to state that requirement
explicitly in automation. The check repeats discovery in the
temporary context that will run the scripted request checks. It adds and
removes three guides and checks that the original inventory returns.

```powershell
./dev.ps1 python tools/qualify_skill_inventory.py --qualification $output --require-empty --json
```

An outside skill, even a disabled one, stops the run before the first
request with exit 3. Failed or inconsistent observations exit 1. Require
exit 0, `mode=requests`, `empty_discovery_required=true` and
`initial_discovery_empty=true` together. This anonymous test does not
qualify a signed-in session or measure model performance.

#### Compare requests with the listed skills disabled

For a separate diagnostic, test whether disabling the discovered skills
keeps the requests comparable. This diagnostic can pass on a shared host.
It can send scripted requests even when outside skills are present. A pass
checks suppression only. Use `--require-empty` for baseline qualification.

```powershell
./dev.ps1 python tools/qualify_skill_inventory.py --qualification $output --diagnose-suppression --json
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
[client implementation][skill-roots]
also checks a project's configuration directory. A temporary skill in that
directory reached a request while the original before and after listings
agreed. See the [reproduction and results](../artifacts/research/2026-12-15/native-project-skill-isolation/review.json).

With all listed skills disabled, the same prompt must match the request made
before the fixtures existed. A paired prompt may add only its declared final
instruction. Comparison normalizes session identifiers, timestamps and the
private launcher directory. Tool declarations and model settings remain in
the comparison.

### What the comparison checks

For each positive control, the exact user prompt must be followed by one
complete message for each of the three expected skills. The checker verifies
each name, source path, description and body even when discovery order changes.
It repeats this check after replacing the user skill body. A marker in the
prompt, a partial skill, a duplicated message or a stale body fails the check.
These scripted responses test the client without measuring a model.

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
- For the inventory test, both the profile and workspace must start without
  `AGENTS.md` or `AGENTS.override.md`. Both roots have nonrecursive name
  watches. Each control adds one file and removes it before the second
  listing. The change must still invalidate the observation.

The client must start a fresh session, turn and context window for each of
the 19 requests, including positive controls and temporary changes. The
controller checks these identifiers before comparing normalized requests.
The report gives the count as `distinct_sessions` and omits the identifiers.
The seven requests in `matched_requests` must have identical normalized
content. After removing all four temporary guides, the controller requires the
original inventory and repeats the request with its original settings. This
last comparison catches residual instructions even if discovery looks clean.

A passing run reports four `transient_changes_rejected` and three
`protected_fixture_entrypoints` in the initial populated fixture.
Each field below must list both filenames. A missing signal, a signal
from another directory, incorrect prompt content or a failed setup,
wait or handle close invalidates the test.

| Report field | File location | Required observation |
| --- | --- | --- |
| `global_changes_rejected` | Profile | The temporary instruction reached the request. |
| `project_changes_rejected` | Workspace | The instruction reached the request with a 65,536-byte project document budget. |
| `suppressed_project_changes_rejected` | Workspace | With the normal zero-byte budget, the normalized request still matched the baseline. |

The positive project control changes only the [document budget](https://learn.chatgpt.com/docs/config-file/config-reference)
in the anonymous invocation. Never change a real profile for this check.

Inspect these fields together before interpreting a pass.

| Field | What it measures |
| --- | --- |
| `discovered_outside_watched_trees` | All entries outside the disposable trees, including disabled ones |
| `outside_by_scope` | External entries reported by the CLI under user or repository scope |
| `outside_enabled_before_controls` | External entries active in the original listing |
| `outside_enabled_with_controls` | External entries still active after disabling the listed skills. A passing control requires zero. |

When adding fixtures, the controller checks which external entries are enabled.
A matching total can conceal one skill replacing another. The report omits
names and paths. The pinned CLI's [user discovery rules][skill-roots]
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
