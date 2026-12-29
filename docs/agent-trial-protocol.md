# Coding-agent experiments

The existing 673-entry catalog readiness results describe packaging. The new
`benchmarks/agent-effectiveness/` experiments run an agent on code and score
its submitted behavior outside the task workspace. No measured skill advantage
has been established yet.

The owner permits serial benchmark subjects and the prerequisite execution
qualification under the [benchmark-only exception](benchmark-subject-policy.md).
The development controller follows the single-session
rule. A baseline subject may omit collection instructions only as a frozen
experimental condition. No new model launch is permitted until the complete
runner, collection and grading boundary is qualified.

The gated `run()` entrypoint and model-free controller qualification share one
internal lifecycle implementation. That implementation revalidates the frozen
protocol and case manifest before reserving an attempt. Qualification uses only
an owned deterministic endpoint and generated canary credentials; it is not an
alternate way to launch real providers or models. The public entrypoint still
refuses model launches before entering that lifecycle. Trusted grading drivers
disable Python bytecode writes as well as the confined workers they start.
Native transcript and error captures use unbuffered Python file writes, so an
interrupted controller can retain bytes already received from the CLI. Partial
records never establish a completed result or permit an incomplete report.

The [expanded benchmark review](benchmark-expansion.md) defines additional
content, routing, context-cost and cross-model comparisons. Follow the
[redesign method](skill-improvement-method.md): infer general failure mechanisms
from development evidence, then verify improvements on independent tasks.
Benchmark answers, reference patches and verifier-specific shortcuts must not
enter candidate skills or tools. Record public-example exposure and keep it
outside untouched evaluation. Freeze practical thresholds and analysis before
outcomes; retain neutral, harmful and failed results.

## Verify the actual skill before sending a request

Select the [committed package](skill-improvement-method.md#preserve-the-original-file)
by catalog ID. A directory can outlive its selection in the manifest. For
the two-message chat protocol, save the exact first request for each arm
outside the checkout. Run this check before inference and repeat it on the
recorded requests during analysis.

```sh
python tools/verify_skill_intervention.py --check --json \
  --commit "$collection_commit" --skill "$catalog_id" \
  --baseline "$baseline_request" --guided "$guided_request"
```

Use a full commit ID. Each file must contain one compact UTF-8 JSON object
of at most 1 MiB, encoded with
`json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode()`.
Use a nonempty model name and exactly two text messages, system then user.
The only permitted change is two line feeds followed by the complete raw
`SKILL.md` at the end of the system message. Preserve the final newline,
key order, task, options and model. The checker rejects a copy already in
either baseline message. Reference files are outside this intervention.

Keep the resulting request digests with the study. On failure, stop and
resolve the mismatch. Preserve historical attempts under their original
identities. Test draft instructions as separate experimental conditions.
The check establishes what the request contains. It cannot establish
delivery, hidden context, natural selection, model compliance or efficacy.
Other harnesses need checks for their own instruction delivery format.

## Declared provider authentication

A version-4 plan may declare `provider` with exactly `base_url` and
`credential_env`. Freeze the endpoint and variable name in the protocol; never
put a credential value in that file. Remote endpoints require HTTPS. Explicit
numeric loopback HTTP endpoints support local qualification and local providers;
they do not establish TLS or remote-provider qualification.

For an owned local provider that requires no authentication, declare exactly
`base_url` and `authentication: "none"`. This form accepts only explicit numeric
loopback addresses, including IPv6; DNS names and remote endpoints are rejected
even with HTTPS. The CLI receives no credential variable or account-login
requirement, and the credential source is not consulted. Omission of a credential
field alone never selects this mode. Keep the private empty controller profile
and qualify the actual provider before model use; this declaration neither
starts a server nor opens the model-launch gate.

For `credential_env` declarations, the selected credential enters only the private CLI controller environment.
Subject commands keep their separate environment. Launch records retain the
provider declaration and variable name without copying the credential. Reporting
reconstructs the declared provider options and rejects an endpoint override.
Missing credentials remain setup errors, not coding-task failures.

Each attempt owns a scoped credential binding. The controller removes that
entry after CLI execution and on setup failure, execution failure or
cancellation. It does not change the caller's credential source. Context
representations omit the controller environment; this does not promise erasure
of immutable strings from process memory or revoke a provider's token.

The value may be a provider key or an OAuth access token obtained through the
provider's supported flow. The
[official ChatGPT-plan integration](https://developers.openai.com/siwc/token-sharing-open-source/codex-app-server)
uses the same Responses-provider settings and assigns renewal to the calling
application. This contract does not acquire or refresh tokens, copy a desktop
login cache or establish that a token is valid for a selected model.

Native official CLI sign-in uses exactly `authentication: "codex_signin"`,
`codex_home` and `credential_store`. Select an existing absolute local CLI home
explicitly; the store is `file`, `keyring` or `auto`. The adapter runs the official
bounded `login status`, admits only ChatGPT mode and discards its raw output.
It selects the built-in OpenAI provider without unsupported provider overrides,
copies no credentials and does not consult a credential variable. The owner's
current goal permits this official harness/app route only; generic key/token
contracts above do not authorize using them for that goal.

Authentication storage must be disjoint from controller, subject and runtime
grants. Subject permissions explicitly deny that home. The tool environment
remains private, and release restores the controller's original `CODEX_HOME`;
it neither revokes nor removes the existing sign-in. Native provider retry and
transport defaults remain active inside fixed process time and resource limits.

Codex loads global instructions and user execution rules separately from
`config.toml`. Use a dedicated, independently signed-in home for benchmark
subjects. The runner checks for `AGENTS.md`, `AGENTS.override.md` and native
`rules/*.rules` inputs before and after checking sign-in status. It checks entry
metadata and preserves normal execution-policy enforcement. Keep the dedicated
home exclusively assigned to the trial while it runs. The
[native sign-in controls](../artifacts/research/2026-11-11/native-signin-controller/review.json)
use synthetic credentials and owned endpoints. They do not qualify real account
refresh, every context channel or the complete model boundary; the launch guard
remains closed.

For signed-in subjects, both maintained runners also require the unmodified
vendor model catalog pinned with the CLI. The supported `model_catalog_json`
option prevents the observed fallback to profile-cached instructions during
catalog refresh failure. Executable and catalog digests are verified before
execution and at lease closure before grading. Archived context retains the
public pin, bound to the protocol source digest; replaying command validation
needs no original host files. Use the same vendor metadata in every condition.
This does not establish real model identity, entitlement or complete isolation.
The [current native review](../artifacts/research/2026-11-13/native-vendor-catalog/review.json)
includes deliberate option removal and a late global-instruction canary. The
discovered real sign-in home contains global instructions and remains ineligible;
do not modify user files, copy credentials or clear vendor base instructions.

When using the automatic development entrypoint, explicitly forward the selected
variable with `--credential-env NAME` before `python`. Other parent credentials
are omitted. The local authentication controls use generated canaries and a
deterministic endpoint; they make no real model requests and do not qualify live
credentials, the complete controller or an agent advantage. The model-launch
refusal remains in force.

The existing environment-variable provider contract does not cover importing
a user's cached ChatGPT authentication. The
[authentication review](research-codex-authentication.md) verified the official
CLI's read-only status command and documented file-cache fallback separately.
Its successful controls do not authorize passing the host profile to a subject,
converting cached tokens or weakening the frozen protocol. Integrate and qualify
that authentication lifecycle explicitly before using it for model trials.

## Frozen inputs

`development/protocol-v2.json` records the task commit, source hashes, grader
hash, harness hashes, conditions, prompt template and limits before the first
counted matched attempt. The first task fixes the actual artifact validator at
commit `4bd209752567f5c35074d4ee4a73600e1c45c283`. Its external grader checks
17 acceptance cases and passes/rejects known-good and trivial bad controls.

Conditions use GPT-6.1 Sol with high reasoning effort:

- **Default:** no additional skill instructions.
- **Karpathy:** pinned third-party `karpathy-guidelines` instructions, with
  their source URL and content hash recorded. The skill declares MIT licensing.
- **Improved:** the experimental `eval-harness` and `strategic-compact` bundle.

Each recorded attempt started a fresh ephemeral CLI session with user configuration,
memory, host-skill discovery, plugins, apps and delegation disabled. The task
used the workspace-write sandbox and disabled network access. The Windows
sandbox backend is explicitly configured; execution policies are retained.

All conditions receive identical source code and pre-created empty test/log
files. The latter avoids a reproduced Windows ACL collection failure. A separate
capability check verified both agent writing and host reading, without relaxing
permissions. The planned three repetitions rotate condition order. Runs are
serial; the owner may still be doing unrelated host work.

## Evidence and failure accounting

The frozen runner recorded the launch, full CLI transcript, returned
usage, stderr, source patch, submitted tests/log, external grader result and
artifact hashes. It refused existing attempt directories and rejected changed
frozen inputs. An unsuccessful launch, timeout, missing completed turn, changed
protected source or evidence collection problem cannot become a counted pass.
Submitted code was graded in a separate process with a finite time limit.

The first independent-agent development probe passed 17/17. A CLI launch failed
because commands were unavailable; a subsequent frozen CLI attempt passed
17/17 behavior cases but could not export a sandbox-created log. Both failures
remain recorded, with their actual usage where available. They are harness
errors, not evidence of inferior model coding ability. The exact first harness
is archived with its frozen hash for audit.

## Interpretation limits

This is one development task on a real repository subset. It has already reached
the default agent's ceiling. It cannot prove superiority, broad category
coverage, or utility across the collection. The improved condition tests an
injected bundle rather than natural skill selection or individual skills.
External checks score behavior; captured agent-written tests do not establish
coverage or mutation-testing quality. Host workload is uncontrolled, so elapsed
time is diagnostic and excluded from speed claims. The CLI does not expose a
provider-resolved model snapshot; requested identity and returned usage are
reported separately.

Harder tasks, real complete repository fixtures, repeat analysis, untouched
holdouts, skill selection tests and report graphs remain required. The public
[SWE-bench Verified compatibility check](research-swe-bench-verified.md)
qualifies dataset input construction only; it is not an agent benchmark result. Do not tune
against final holdouts or omit failures to produce a favorable chart.

A [second development-task candidate](../benchmarks/agent-effectiveness/development/simpo-verifier-v1/TASK.md)
uses the public SkillsBench verifier defect and has independently stated
acceptance controls. It is development-exposed and has not been integrated into
the confined grader or used in a model trial. Its calibration results do not
change the single-task trial count or establish an agent advantage.

A further [pytest issue-resolution candidate](../benchmarks/agent-effectiveness/development/pytest-unittest-pdb-skip-v1/README.md)
uses a complete pinned public checkout and separately calibrated lifecycle
controls. Its issue and controls are public development material. It has not
been integrated into the confined grader or used in a model trial, and its
calibration does not establish difficulty or a skill advantage.

## Completed first matched block

All nine planned protocol-v2 attempts completed. Default, third-party Karpathy
adaptation, and the improved two-skill bundle each passed all 17 independent
checks in all three attempts. This confirms the ceiling effect; no quality gain
was demonstrated. The improved bundle's input-token range was 248,768–402,912,
versus 297,738–353,213 for default. Smaller output counts in some runs do not
establish lower total cost or consistent efficiency.

The report retains every attempt with quality and token charts. The publisher
verifies the frozen protocol, evidence hashes, denominators, grading case list,
and transcript-derived completion, usage and command counts. The v2 grading
manifest came from the frozen grader's Git blob after execution. It catches
omissions during reporting. Grader execution and observation authenticity need
independent evidence. [Verified report](../artifacts/agent-trials/development-v2-report/README.md)

### Keep raw attempts private

Store new attempts outside the checkout. Prompts, transcripts, stderr, launch
records and submissions can disclose local paths, private instructions and
project data. Keep the original bytes in restricted storage for replay. Publish
only reviewed aggregates and synthetic controls. Do not copy raw output into
issues, workflow logs or uploaded artifacts.

Git ignores new repetition directories under `artifacts/agent-trials/`. This
guard cannot protect already tracked files or prevent forced adds. The failed
v1 attempt was withdrawn from the current tree. It never contributed to the
v2 comparison. Treat older revisions as sensitive.

The public v2 archive is a redacted replay. It retains event order, item kinds,
exit codes, command counts, token usage and grading outcomes. It omits thread
identifiers, event payloads and private diagnostics. Local paths use aliases,
including fixed-width replacements in cached bytecode. The bytecode is evidence
only and should never be executed. The [migration inventory](../artifacts/agent-trials/development-v2-redaction.json)
records original and published digests. Replay checks the published files. It
cannot authenticate the original session, recover omitted text or establish a
model advantage.

### Replay the archived report

Install the pinned reporting dependencies in an isolated environment, then
run the command from the checkout. [Report lock](../requirements-reports-lock.txt)

```bash
python tools/summarize_agent_trials.py \
  --protocol benchmarks/agent-effectiveness/development/protocol-v2.json \
  --trials artifacts/agent-trials/development-v2 \
  --output-dir artifacts/agent-trials/development-v2-report \
  --check --check-plots
```

| Mode | Checks or outputs |
| --- | --- |
| `--check` | Verify each declared attempt and compare `summary.json` and `README.md` with the archived report. |
| `--check --check-plots` | Also compare SVG content and PNG dimensions and pixels using temporary renderings. |
| Render | Write `summary.json` and `README.md`. Add `--plots` to stage the quality and token charts in SVG and PNG formats. |
| Render with `--package-bytecode` | Stage a `bytecode-evidence.zip` for declared grader cache bytes. Each transport allows up to 16 MiB of captured bytes and is published after all members are written. |

Use a fresh output directory to render independently. The CLI checks the
report destinations after rendering. If a directory occupies a generated file
path, it returns `1` before replacing any existing report files. The command
prints the result as JSON and returns `1` for validation or output errors.
Replay is offline and retains the declared case manifest, partition, order and
conditions. Development and holdout reports remain distinct.

For new attempts, commit the protocol and adjacent grading manifest before
execution and retain independent grading evidence. The runner requires
protocol v4 and verifies `execution_source_sha256` against
`run_agent_trial.execution_source_hashes()`. The map binds the controller,
collector, confined evaluator, helpers and runtime specifications.
Protocol v3 and later commit the unique case names through
`grading_cases_sha256` over sorted compact ASCII JSON encoded as UTF-8.
The adjacent `<protocol-stem>.grading.json` lists those cases and the protocol
and grader hashes. The protocol also pins `trial_manifest_sha256` and
`transcript_parser_sha256`. These hashes verify consistency. Commitment
timing and authentic execution need independent evidence.

A malformed event stream leaves usage null and records a harness failure with
the retained stream and parser error. The frozen results retain grader-created
cache bytes in nonexecuted `bytecode-evidence.zip` transports because Git ignores
loose Python caches. Raw trial text is exempt from Git newline conversion to
preserve evidence digests at checkout.

The trials used the frozen `strategic-compact` overlay. The later
`strategic-compact-current` revision awaits evaluation.
[Token-accounting review](research-context-token-accounting.md)

The v2 grading driver ran submitted Python in a separate host process. The
newer Windows AppContainer grader has passed component controls. The runner
requires the explicit fixture revision, runtime, dependency bundle and output,
with missing configuration reported as a harness error. Submission collection
rejects linked, oversized and concurrently writable files. The full boundary
still needs integration qualification. The changed tooling fails the frozen
v2 checks before launch. The runner blocks new launches before workspace or
process creation and rejects scored responses that disagree with the frozen
case set. Historical isolation and provider-resolved model identity remain
unverified.

The 9 November qualification work uses the official stable Codex CLI 0.167.0
in a private provider directory. Native MXC probes permit workspace operations
and ordinary children while denying the tested outside-file and loopback
operations. Delayed children are stopped at foreground exit. A matched host
control can create an owned WMI process; the MXC attempt produces no marker and
reports PowerShell constrained-language errors. This is limited prototype
evidence, not full controller, instruction-discovery, authentication or model
qualification. The [native observations](../artifacts/component-controls/trial-runner/2026-11-09-integration/observations.json)
retain the failed setup controls as well as the corrected observations. The
launcher remains disabled. The implementation follows the current official
[Windows sandbox](https://learn.chatgpt.com/docs/windows/windows-sandbox) and
[permission profile](https://learn.chatgpt.com/docs/permissions) documentation;
documented support does not replace host qualification.

The Windows job-process control limits output and cleans up job members. It is
not a complete sandbox: Microsoft documents that processes created through
`Win32_Process.Create` are not automatically assigned to the caller's job.
Before integrating it into trials, qualify the agent sandbox's service access
and the full collection and grading boundary. See [Windows job objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects).

## Private context controls

Autonomous trial subjects cannot request human input. The context disables
both synchronous and asynchronous question tools through Codex's
`tools.experimental_request_user_input.enabled` setting. This common constraint
applies to every condition, including the baseline. Native controls verify that
coding tools still work and that neither question tool is advertised. The
setting follows the pinned upstream
[tool admission rules](https://github.com/openai/codex/blob/086ccc833bc9cf01024ad2dd6af7dbd421b6bf9a/codex-rs/core/src/tools/spec_plan.rs#L1317-L1347).

The trial context disables both legacy delegation and v2 native agent tools.
In Codex 0.167.0, feature flags alone did not remove the model-visible
collaboration namespace in a local control. The explicit v2
`disable_native_tools` setting removed it while preserving command execution
and independent grading. This follows the pinned upstream
[native-tool admission check](https://github.com/openai/codex/blob/086ccc833bc9cf01024ad2dd6af7dbd421b6bf9a/codex-rs/core/src/tools/spec_plan.rs#L735-L748).
Removing advertised tools is a component check; it does not qualify the full
controller or authorize model launches.

Native command controls exercise the Windows PowerShell-to-Python route used
by the coding tool. The shell is discovered from the native Windows directory;
its executable, the admitted Python, the exact probe and command are bound to
the retained evidence. Bytecode writes are disabled in controlled Python
processes. File-access, network, environment and child-process expectations
remain unchanged.

Disposable workspaces and controller profiles use OS-derived temporary
locations independently of the report directory. The source binding records
their actual paths. The checker verifies the declared working directory and
probe bytes retained before and after execution, without reopening disposable
fixture paths during artifact validation.

Direct standalone Python launches through the 0.167.0 RPC endpoint failed
with Windows error 3 in local controls; system-command and shell-route controls
succeeded under the same sandbox permissions. Those failures remain recorded.
Passing shell-route controls does not qualify direct non-system image launches
or the complete model execution boundary.

### Verify the scored submission

For SWE-Skills, compare the collected manifest with the grader's recorded
submission, baseline and task digests. The runner checks the returned verdict
against the saved report, the native test counts and the frozen pass threshold.
It checks the publisher result and admission files again after workspace
cleanup. Missing or changed evidence leaves the attempt unscored. Retain the
original attempt when diagnosing a mismatch. A matching digest confirms
which bytes were used and cannot establish the quality of the task itself.

### Check workspace disposal

The [SWE-Skills runner](../tools/run_swe_skills_trial.py) prints only the
status, stage, score and available disposal decision. Keep detailed attempt
files private. They can include local paths, command arguments and provider
metadata.

After reserving a workspace, expect `workspace_disposal` to move from
`pending` to `verified` when the disposable root is absent on inspection.
A retained entry, a failed inspection or a cleanup error withholds the score.
Stop before the next condition if disposal is unconfirmed. An interrupt
during subject execution preserves the phase and cleanup outcome in
`attempt.json` without creating a completed result. Forced termination can
leave a pending record. Check the owned workspace before resuming.
This check covers the temporary directory entry. Verify process shutdown
and the benchmark's isolation requirements separately.

### Attempt lifecycle

After qualification and protocol validation, the runner reserves each attempt
directory before preparing its workspace. `attempt.json` records the controller
phase. The subject workspace and the temporary controller profile share a
disposable root. Normal completion releases that root before the runner
records a finished result. An independent sign-in profile and retained
attempt artifacts live outside that disposable root.

A pre-launch setup exception produces an unscored `harness_error` with
unavailable usage and process exit status, plus structured error type, `errno`
and Windows error code. A rejected official CLI sign-in can also retain its
classified profile rejection or bounded native status-process metadata.
Reports validate this evidence and retain missing prompt observations as
unavailable, including across task summaries.
Ordinary controller exceptions after setup produce a separate `controller_failed`
record and an unscored `harness_error`. This includes agent execution, transcript
reading, collection, grading, evidence selection, scratch release and final
result storage when the error record can still be saved. The error records
its stage and OS error
domains, without copying exception messages or local variables. A fixed inventory
retains available controller and native observations; it never traverses grader
scratch or controller profiles.

The failure path preserves usage, completed-command observations and exit status
when retained native records support them. Missing or invalid measurements stay
unavailable. Partial streams contribute only complete observed events; a malformed
stream cannot invent counts. Reporting recomputes these measurements and verifies
the error metadata, lifecycle state and evidence hashes. These consistency checks
do not attest model execution, process cleanup or the authenticity of observations.
No controller failure becomes a task pass or an ordinary coding failure.

Cancellation or persistent terminal-storage failure remains unresolved; the
reporter refuses a complete report. Lifecycle records do not prove process
liveness or authorize replay, and existing attempt directories are never overwritten.

New trial plans require protocol version 4. Before creating a workspace, the
runner validates pinned input declarations, portable file identities, allowed
changes, explicit model settings and positive time limits. Each repetition must
schedule every declared condition once, and the default condition must contain
no collection skills. The protocol binds the complete declared execution-source
closure; missing, extra or changed source entries invalidate the freeze.
Allowed changes may name exact files, including new files, or directory prefixes
ending in `/`. A directory scope includes its descendants, with Windows case
matching and a path boundary: `src/` does not authorize `src-extra/`. An exact
file scope permits its necessary parent directories, but not sibling files.
Scaffold text is materialized as its declared UTF-8 bytes. Protected input and
scaffold edits or deletions remain scope violations.

Every new protocol declares `collection_policy`: file and directory counts,
depth, per-file bytes, total bytes, path metadata bytes, collection timeout and
explicit cache-directory exclusions. The default limits are 2,048 files, 2,048
directories, depth 32, 8 MiB per file, 64 MiB total content, 4 MiB of path text
and 60 seconds. Only the declared cache directories and fixed root `.git` and
`.trial-profile` omissions are allowed. Cache exclusions apply to directories;
a regular file named `__pycache__` remains source. Tasks targeting caches must
remove the relevant exclusion before freezing their protocol.

Collection uses a separate process with isolated Python imports, an explicit
system environment, a 1 GiB job memory limit and a four-process limit. It walks
held directory handles, opens every admitted file before copying, rejects linked
objects and rechecks the complete namespace. Captures retain new files, binary
bytes and empty directories. A failed or interrupted capture is unscored; partial
output is never admitted for grading. All subject execution must have stopped
before capture. Namespace rechecks do not establish an atomic snapshot.

`workspace-changes.json` records additions, modifications and deletions of files
and directories. Captured bytes and this record are authoritative; `patch.diff`
is a bounded diagnostic view with explicit omissions for binary, large or
budgeted files. It is not an external benchmark's patch adapter. Native component
controls cover directory enumeration, links, long paths, bounded collection and
handle cleanup. Full model execution remains unqualified and disabled.

Version-4 reporting also reconstructs the declared CLI command and checks its
model, reasoning effort, permission profile, shell environment and runtime read
grants. Native process records must agree with output byte counts, time/output
limits, memory/process bounds and cleanup. Only selected controller, submission
and grading files may appear in the evidence inventory; scratch paths are
rejected before reading their contents. The collection manifest, native worker
response, file sizes and digests, process limits and declared collection command
must agree. Collected input digests must support the reported source changes,
deletions and scope violations. Rehashing altered records does not make
contradictory evidence valid. These are consistency checks, not authenticated
execution evidence. They do not qualify complete runtime graphs or the model
transport. Provider-resolved model identity remains unavailable and elapsed time
remains diagnostic. Historical version-2 reports retain their original method
and limitations.

The current integration reserves a fresh controller directory through the
operating system's temporary-directory API, separate from the task workspace and
publishable trial outputs. Controller paths do not inherit checkout depth. Keep
these private profiles outside published evidence and retain their locations
in the launch record. A local deterministic-endpoint comparison completed with
the temporary controller location while the deeper profile stalled in PowerShell
and reached its execution timeout. This does not establish a universal path-length
limit or qualify arbitrary temporary-directory configurations.
The integration supplies an explicit system/tool environment,
disables automatic skill instructions and memory, and uses the native MXC
permission profile. Read grants must identify the declared CLI and Python
runtime directories without exposing the controller home or other workspaces.

Provision the pinned Codex CLI on Windows with `./dev.ps1 codex`. Setup installs
missing release files and licenses into an owned cache and returns `cli` and
`readable_root` paths as JSON. `./dev.ps1 doctor` provides the isolated Python
runtime. Run the model-free context controls with these paths and explicitly
declare the Python runtime read roots, including the base runtime for a virtual
environment. Replace the bracketed paths with their locations:

```powershell
python tools/qualify_trial_context.py --cli <codex.exe> --python <python.exe> --git <git.exe> --readable-root <CLI-package-root> --readable-root <Python-runtime-root> --output .venv/context-controls --json
python tools/qualify_trial_context.py --output .venv/context-controls --check --json
```

Use a new output directory for each run. The native checks include visible
instruction canaries under an ordinary positive-control profile, their absence
from the isolated context, the declared instruction intervention, and a bounded
command through the native `command/exec` protocol. A normal-process
countercontrol verifies that the owned file and loopback probes are available;
the isolated command must deny outside reads, outside writes and loopback
connections while allowing workspace writes and ordinary children. Parent-only
environment variables and the controller home must stay out of the command's
environment. No thread, turn or model-inference request is sent.

Prompt comparison retains raw inputs. It normalizes only message IDs, message
creation timestamps and the native randomized arg0 shim path under the private
controller home. Semantic equality does not mean byte-identical requests or
identical tokenization of runtime paths. The checker verifies the complete
evidence inventory and recomputes the controls; it cannot authenticate execution.

The positive visibility control uses the ordinary `:workspace` profile; the
tested injection context uses the restrictive `trial` profile. During development,
the prompt inspector intermittently timed out after emitting its input when
automatic skill instructions were enabled under the restrictive profile. Those
failed controls remain retained. This recipe does not qualify automatic skill
discovery or natural skill routing under that combination.

The runner preserves raw grading-driver streams and hashes explicitly selected
controller outputs, collected submission files and native grading streams.
It does not recursively traverse grader scratch or include controller profiles.
Launch failures, missing evidence and output-limit failures remain unscored
infrastructure failures. Context controls do not qualify the complete model
execution, authentication, collection and grading path; the model-launch refusal
remains in force until that complete boundary is independently qualified.

## Planning an independent-task comparison

Before attempting a held-out evaluation, compare the frozen development and
holdout protocols in a partition manifest:

```bash
python tools/audit_trial_partitions.py --manifest benchmarks/agent-effectiveness/development/partition-manifest.json
```

The checked-in manifest contains one historically attempted development
protocol, three public development candidates and no holdout; its status is
`incomplete`. Candidates are separately counted and do not represent agent
trials. Their pinned source records supply one declared source-file digest each;
the audit checks the source-record bytes but does not independently retrieve
the source file or inventory its full repository. A candidate cannot be entered
as a holdout. Include other exposed work when identified: this manifest alone
does not prove a complete exposure inventory.

Before future trials, include every relevant frozen protocol with its exact
SHA-256 and reviewed source groups that identify shared issue, dataset or other
task lineage. Compare all exposed development work, not merely successful
attempts. Commit the manifest and
protocols before collecting trial outcomes, using access-controlled storage
for material that must remain hidden. A public digest can record a commitment
without publishing a private holdout; a digest alone does not prove when the
material was created or who had access to it.

### Bind a private holdout to its scoring plan

Before collecting results, prepare the multi-task plan with the intended
trial directories. They do not need to exist for this check. Run locally in
the private study directory, substituting absolute paths to the repository tools.

```bash
python tools/audit_trial_partitions.py --manifest partitions.json --holdout-plan plan.json
```

The plan must contain every holdout exactly once and no development tasks.
The audit matches task IDs and protocol SHA-256 values, verifies the bytes
at both sets of paths and leaves trial directories unopened. Row order can
differ. A changed path, order or formatting still changes the plan digest.
Review the partition status separately. Matching membership cannot resolve
overlap, incomplete development records or prior exposure.

Retain the returned `manifest_sha256` and `plan_sha256` in the study record
before running any subject. Recheck both against that record at scoring time.
Use the original plan digest in the analysis plan's `trial_plan_sha256` and
replace PLAN_DIGEST below with that same value.

```bash
python tools/summarize_multi_task_trials.py --plan plan.json --expect-plan-sha256 PLAN_DIGEST --verify-only
```

Use `--verify-only` on the multi-task summary or paired analysis when
checking private evidence in an environment that retains console output.
Both run the requested checks. Successful output contains `ok` and
`plan_sha256`. Paired analysis also returns `analysis_plan_sha256`.
Review digests before sharing them. Omit the option for full results in a
private environment. The `--compact` option changes whitespace only.

The single-task command writes reports by default. Use `--check` with
existing reports to verify them without writing new ones. These three
commands use fixed diagnostics for expected input and reporting failures.
Run them privately with neutral filenames. Shell history, job configuration,
external tooling and unexpected crashes can still reveal details.

Both the pinned summary and paired analysis reject changed plan bytes
before opening any protocol or results. Keep full summaries, diagnostics,
plans and task records private. The digest check cannot prove the study was
registered before outcomes were known.

### Interpret the partition audit

The command reports counts without task IDs or paths. Each overlap group
contains `matching_pairs`, `reason_counts` and `examples`. A pair counts
once but can have multiple reasons. Add `--example-limit 5` for the first
five matches per group. `manifest_rows` gives one-based positions in the
manifest's `tasks` array, with development first for cross-partition pairs.
The limit accepts 0 to 100 and never changes the counts or status.

The audit indexes holdout rows by task ID, source group, declared task,
effective prompt, workspace and input digest. It checks each pair sharing
one or more of these values once, in manifest order. A shared input digest
also catches subsets because every task must declare at least one input.
All referenced records still undergo validation. Large groups with a
common input can still require a quadratic number of comparisons. Keep
shared inputs and source groups in the manifest even when they slow the
audit. Omitting them can conceal dependence between tasks.

Keep row examples and detailed diagnostics private. If you need every pair,
the Python function `audit(path)` retains the full lists of task IDs and may
raise exceptions containing local paths. For the compact command format
use `audit(path, example_limit=0)`. Review the manifest digest and counts
before sharing them, especially for small or confidential studies.

Read `potential_overlaps` for development exposure and `within_holdout_overlaps`
for pairs of holdout tasks that may share evidence. Review both before counting
tasks as independent. Either list can trigger `overlap` when both partitions
exist. A missing partition still yields `incomplete`.

The audit checks task IDs, declared groups, workspaces and rendered prompts.
It compares prompts after substituting the brief and treating CRLF as LF,
even when the workspaces differ. File comparisons use declared input digests
regardless of filename. `shared_input_content` means the tasks share some
content but each also has distinct inputs. `input_content_subset` includes
equal sets. Shared dependencies and generic prompts can produce matches.
Inspect the original records privately and document the sampling decision
before running any trials.

`review_required` means only that the automatic comparisons found no match;
it does not establish independence. Group declarations may be incomplete, and
semantic overlap, prior model exposure and whether a holdout stayed private
require separate evidence. The command's success exit status means the audit
ran successfully, not that a holdout is valid. Grouping dependent examples when
splitting evaluation data is also discussed in the
[scikit-learn cross-validation documentation](https://scikit-learn.org/stable/modules/cross_validation.html#cross-validation-iterators-for-grouped-data).

Before collecting a new experiment, consider how many independent tasks are
needed under several plausible outcome distributions. The prospective planner
enumerates the rejection probability of an exact conditional McNemar test, with
a Bonferroni adjustment for a prespecified number of comparisons.
The planner and paired analyzer support up to 5,000 tasks per comparison
and up to 1,000 comparisons. See the [large-study calculations](../artifacts/research/2026-12-29/paired-study-size/README.md)
for independent numerical checks. The default alternative is two-sided.

```bash
python tools/plan_paired_task_power.py --tasks 100 --candidate-only 0.15 --baseline-only 0.05 --comparisons 2
```

Here `candidate-only` is the assumed probability that the candidate passes and
the baseline fails on a task; `baseline-only` is the opposite. The example
assumes a ten-percentage-point difference, a 5% family significance level and
two prespecified comparisons. It produces approximately 43% power under its
assumptions. Keeping the difference at ten points but setting the probabilities
to 0.25 and 0.15 gives approximately 21% power: the difference alone does not
specify the required design. These are illustrations, not estimated task
probabilities or measured results.

### Planning a comparison with two baselines

Use the first pair of probabilities for the default agent and the second
pair for the pinned Karpathy guidelines. Each pair gives the share of all
tasks solved only by the collection, followed by the share solved only by
that baseline. Both comparisons use the same collection outcome per task.

```bash
python tools/plan_paired_task_power.py --tasks 400 --comparisons 2 --candidate-only 0.20 --baseline-only 0.10 --second-baseline 0.30 0.20 --minimum-observed-gain 0.05
```

In this hypothetical design, each comparison has an assumed ten-point
advantage. The two-sided test can reject in either direction. Read
`favorable_probability` for the chance of rejection with a positive observed
gain that meets the chosen threshold. Five percentage points here requires
at least 20 more passes than the baseline across 400 tasks, including ties
in the denominator. The test still evaluates zero difference. A claim that
the population gain exceeds five points needs a separate margin analysis.

The favorable probabilities are about 91.59% and 70.12%. Since the tasks
and collection outcomes are shared, multiplying the probabilities could
mislead. For probabilities p and q, `both_favorable_bounds` reports a lower
bound of max(0, p + q − 1) and an upper bound of min(p, q). Here that gives
61.71% to 70.12%. These are bounds under the supplied assumptions. They
are neither measured performance nor a confidence interval. Without an
explicit second pair, the planner reports only the first comparison.

### Planning for a minimum population gain

If the planned decision requires the lower confidence bound to clear a
margin, include that criterion when choosing the sample size. For example,
repeat the 400-task design with both thresholds set to five percentage points.

```bash
python tools/plan_paired_task_power.py --tasks 400 --comparisons 2 --candidate-only 0.20 --baseline-only 0.10 --second-baseline 0.30 0.20 --minimum-observed-gain 0.05 --minimum-population-gain 0.05
```

Under these assumptions the first lower bound clears the margin about
6.57% of the time and the second about 4.33%. The probability that both
clear it lies between 0% and 4.33%. This design offers little chance of
establishing the specified gain against both controls, despite the larger
probabilities for the observed-gain criterion above.

The planner uses the same outward-rounded binomial endpoints as the
version 2 analysis. For each possible win count it finds the largest
loss count that still clears the margin, then sums the probability of
these outcomes under the assumed win, loss and tie rates. The output
`both_margin_probability_bounds` allows dependence between controls.
The interval criterion is separate from the conditional test and does
not depend on the test direction or the observed-gain filter.

If your decision requires both criteria, use
`favorable_and_margin_probability` for each control. It counts outcomes
where the candidate wins the statistical test, meets the observed gain
threshold and clears the population margin on the same tasks. Multiplying
the separate probabilities or taking their minimum can give the wrong
answer. For both controls together, use `both_favorable_and_margin_bounds`.
For example, changing only `--minimum-observed-gain` to `0.15` above gives
a joint probability between 0% and 3.52%. Choose the decision rule, task
count and assumptions before looking at outcomes.

### Can the study demonstrate the planned gain?

Before committing to a sample size, use `--decision-table` to check the
best possible outcome against each baseline. For example, consider 12
independent tasks, two prespecified comparisons, a two-sided family
significance level of 0.05 and a five-percentage-point requirement for
both the observed gain and the population margin.

```bash
python tools/plan_paired_task_power.py --tasks 12 --comparisons 2 --candidate-only 0.20 --baseline-only 0.10 --second-baseline 0.30 0.20 --minimum-observed-gain 0.05 --minimum-population-gain 0.05 --decision-table
```

Read `decision_table.minimum_candidate_only_by_baseline_only` by index,
starting at zero. A win means only the candidate passes a task. A loss
means only the baseline passes. Both kinds of ties count toward the 12 tasks.

| Losses against one baseline | Minimum wins needed against it |
| --- | --- |
| 0 | 10 |
| 1 | 11 |
| 2 or more | Impossible (`null`) |

Here `maximum_baseline_passes` is 2. If either baseline passes three tasks,
even a perfect candidate can win at most nine against that baseline. A
`null` maximum means no outcome can meet all selected criteria. These limits
depend on the design, independently of the hypothetical probabilities
used to calculate power. Apply the same table separately to both controls.

Use the table to plan a new study. Preserve frozen task sets, thresholds
and stopping rules. Never remove observed ties, losses or easy tasks to
make the target attainable.

### When the same candidate run is scored against both controls

If you can justify a hypothetical candidate pass rate, add
`--candidate-pass-rate` to a two-control design. Keep the original bounds
for comparison. In the 400-task example, a 60% candidate pass rate implies
50% for each control. At that rate the chance of favorable results against
both controls is about 63.14% to 70.12%. Requiring both population margins
as well reduces the range to about 0.09% to 4.12%.

```bash
python tools/plan_paired_task_power.py --tasks 400 --comparisons 2 --candidate-only 0.20 --baseline-only 0.10 --second-baseline 0.30 0.20 --minimum-observed-gain 0.05 --minimum-population-gain 0.05 --candidate-pass-rate 0.60
```

Read the additional bounds under `shared_candidate`. The pass rate must be
at least the larger candidate-only rate and at most one minus the larger
baseline-only rate. Try several plausible rates before fixing the design.
Do not fit them to holdout outcomes or reuse these bounds for two separate
candidate runs.

The planner conditions on each possible number of candidate passes. Wins
against a control can occur only among passes, losses only among failures.
Within each subset, divide the corresponding discordance rate by the subset
probability. Empty subsets contribute zero wins or losses. For each pass
count the planner bounds the intersection of the two decisions using their
conditional probabilities, then weights the bounds by the binomial probability
of that count. This assumes independent tasks with the same joint outcome
distribution. It allows dependence between controls. The bounds can still
be conservative.

### Choosing the test direction

To plan the one-sided improvement test used by an analysis plan with
`"alternative": "greater"`, add `--alternative greater` to the command. Choose
the direction and comparison family before observing holdout outcomes, and use
the same alternative in both the power and analysis plans. The directional
calculation counts rejection in the candidate-favoring tail only; it can also
give a nonzero rejection probability when the assumed effect favors the
baseline. For the first illustrative scenario above it gives approximately
54% power under the same assumptions. Neither alternative is a probability
that the candidate is superior. SciPy documents the corresponding
[one-sided exact binomial alternative](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.binomtest.html).

The calculation assumes independent, identically distributed task pairs and
one scored observation per condition per task. Repeated attempts on the same
task are not independent task pairs. Task selection, shared repositories,
unscored attempts, model changes and other dependencies can invalidate the
assumptions; the tool does not model them. A two-sided rejection detects a
difference in either direction, not necessarily an improvement. The exact
conditional test can be conservative, and numerical probabilities are summed
using floating point. A plan and appropriate analysis must be specified before
collecting untouched holdout results; this tool is not a preregistration or an
analysis of existing trials. See the [R Exact package's paired power documentation](https://search.r-project.org/CRAN/refmans/Exact/html/power.paired.test.html)
for the underlying paired-outcome setup and alternative test methods.

## Exact paired-outcome analysis

`tools/analyze_paired_task_outcomes.py` can calculate an exact conditional
paired binary test for **one scored matched pair per task**. It first revalidates
the multi-task plan and all underlying reports, then rejects missing outcomes,
repeated comparisons within a task, mismatched conditions and analysis-plan
hashes. It never treats repeated attempts as independent tasks. The input is the
same multi-task `--plan` used by the descriptive reporter plus a separate
`--analysis-plan` JSON file, for example:

```json
{
  "schema_version": 1,
  "trial_plan_sha256": "<sha256 of the exact multi-task plan>",
  "partition": "holdout",
  "baseline": "default",
  "candidate": "collection",
  "alternative": "greater",
  "family_comparisons": 2,
  "family_alpha": "0.05"
}
```

Set the partition and condition names to those in the frozen trial plan. Record
the comparison, direction, complete family size, significance level, task
selection and stopping rule **before** inspecting the holdout outcomes; a file
hash alone cannot prove that this happened. Run
`python tools/analyze_paired_task_outcomes.py --plan PLAN.json --analysis-plan ANALYSIS.json`.
Append `--compact` for one-line JSON with the same validation, evidence
identifiers, uncertainty and limitations.

To evaluate a practical gain, set `"schema_version": 2` and add
`"minimum_population_gain": "0.05"` to the example before collecting
outcomes. Choose a defensible threshold for the application. Here five
percentage points is illustrative. Version 1 retains the original analysis
without a margin decision.

For each baseline, `familywise_lower_bound_exceeds_margin` is true only
when the lower endpoint of the simultaneous interval is strictly above
the recorded threshold. Equality fails this criterion. A large observed
gain or a small p-value alone cannot satisfy it. For a claim against both
controls, also add `"second_baseline": "karpathy"` using the exact
condition name from the trial plan. Keep `family_comparisons` at 2.
This verifies the trial report once, uses every task for both comparisons
and reports the two results under `comparisons`. A missing or unscored
control invalidates the analysis. Check `both_lower_bounds_exceed_margin`
for the joint criterion. Exit zero means the analysis ran successfully,
including when the criterion is false.

Use `joint_outcomes` to see where the two comparisons overlap. Each task
appears once in one of eight rows. The `passed` list names every condition
that succeeded. An empty list means all three failed. A candidate alone
means it solved a task both controls missed. Both controls without the
candidate identify a regression against both. Two controls can each miss
half the tasks yet miss completely different halves, so read these counts
directly instead of adding the two pairwise win counts.

Within each row, `reported_snapshots` counts tasks with three matching
identifiers (`same`), three present identifiers with at least one difference (`different`),
or any missing identifier (`incomplete`). These descriptive counts preserve
the entire roster. They neither authenticate model identity nor add
statistical tests or change the decision thresholds.

To require the combined rule from the power planner, set
`"schema_version": 3`, keep `minimum_population_gain` and add
`"minimum_observed_gain": "0.15"` before collecting results. Use the same
thresholds in planning and analysis. The observed threshold accepts decimal
strings from zero through one. Each control's `favorable_rejection` requires
an adjusted p-value at or below the family alpha and a positive observed
gain at least as large as the threshold. Ties count toward the task total.
`favorable_and_margin` also requires the lower confidence bound to exceed
the population margin strictly. With two controls, check
`both_favorable_and_margin`. These decisions depend on the sampling and
grading assumptions above.

For version 3, read `minimum_task_replacements_to_fail` alongside each
decision. Zero means the combined decision already fails. One means that
replacing the outcomes of a single task could overturn the result. With two
controls, `minimum_task_replacements_to_fail_either` is the smaller count.
A single shared task can affect both comparisons, so do not add the counts.

This sensitivity check holds the roster, sample size and analysis plan fixed.
It allows both outcomes on a task to change. Replacing a candidate-only pass
with a baseline-only pass has the largest adverse effect on the gain, the
lower confidence bound and the favorable test decision. The analyzer searches
for the first number of such replacements that breaks any required condition.
For example, with 40 wins in 40 tasks and an observed gain threshold of 0.75,
five replacements leave a gain of 0.75. Six drop it to 0.70. The other
conditions may fail sooner. The count measures sensitivity to outcome changes.
It estimates neither the number of grading errors nor their probability.

The one-sided `greater` alternative tests candidate-only passes against
baseline-only passes; `two-sided` tests either direction. The output preserves
the four paired outcomes, observed pass-rate difference, exact p-value and
Bonferroni-adjusted p-value as rational numbers. Zero discordant pairs yield
p = 1. Missing or differing provider-reported snapshots remain visible.

Check `snapshot_sensitivity` for each control before attributing a gain to a
skill. It splits candidate wins minus losses by whether the two reported
model identifiers agree, differ or are incomplete. The range keeps each
matching pair as observed. Every other pair can contribute a loss at the
lower end or a win at the upper end, even if it originally tied. Divide by
the full task count. For example, four net wins among eight matching pairs
and two uncertain pairs across ten tasks give a range of 20% to 60%.

If the lower end reaches zero or below, the observed advantage could vanish
under these replacements. The range describes the recorded tasks only.
It neither estimates the effect of model changes nor adjusts the confidence
interval or test decisions. Different tasks can still use different models
even when both runs of each task report the same identifier. Check
`distinct_reported_snapshot_identifiers` separately. With two controls the
ranges apply to individual comparisons. Do not treat their endpoints as a
joint confidence statement.

For a version 3 plan, read `snapshot_sensitivity.combined_decision_stability`
alongside the observed decision. It reports whether the candidate meets
all three requirements (adjusted test, positive gain at least as large as
the observed threshold, and lower endpoint strictly above the population
margin) after replacing uncertain pairs.

| Value | Interpretation for this baseline |
| --- | --- |
| `always` | The decision holds even if every uncertain pair becomes a loss. |
| `sometimes` | At least one replacement passes and another fails. |
| `never` | Even treating every uncertain pair as a win falls short. |

The full task count and family adjustment stay fixed. With no uncertain
pairs the observed result determines `always` or `never`. These labels give
no probabilities. A `sometimes` result against each baseline does not show
that a single assignment of shared candidate outcomes passes both.

For two controls under version 3, use
`joint_snapshot_sensitivity.combined_decision_stability` to check the
decision against both at once. Each task has one candidate outcome. Keep
both outcomes of every pair with matching reported identifiers. If the
candidate matches only the default run, for example, only the Karpathy
outcome can change. If neither pair matches, all three outcomes can change.
`variable_candidate_tasks` counts those fully variable tasks.

Each comparison's `snapshot_sensitivity` reports how many uncertain pairs
retain a candidate pass or failure because of the other comparison
(`fixed_candidate_passes` and `fixed_candidate_failures`). A fixed pass
can become a tie or win, never a loss. A fixed failure permits a tie or
loss. Read `shared_candidate_stability` for the resulting decision against
that control. Both comparisons can reach their best cases together by
passing every variable candidate and failing every variable control.
Reversing those choices gives both worst cases. The joint label is
`always` if both worst cases pass, `never` if either best case fails,
and `sometimes` otherwise. This checks sensitivity under the stated
replacement rules. Matching identifiers alone cannot prove model identity.

The exact conditional calculation follows the binomial form of
[McNemar's test](https://www.statsmodels.org/stable/generated/statsmodels.stats.contingency_tables.mcnemar.html).
It assumes independent task pairs, appropriate sampling and equal discordant
probabilities under the null; the tool cannot verify those assumptions. The
family adjustment covers only the complete prespecified comparison family, not
unrecorded tests or repeated looks. A two-sided rejection has no direction.

The report also gives a two-sided familywise confidence interval for the
candidate-minus-baseline pass-rate difference in the task population. It
constructs four one-sided exact binomial bounds for the candidate-only and
baseline-only probabilities, combines their endpoints, and applies a
[Bonferroni union bound](https://www.itl.nist.gov/div898/handbook/prc/section4/prc473.htm)
across the complete declared comparison family. The
[binomial bounds](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm)
are inverted using integer arithmetic and rounded outward on a 2^32 grid. This
is conservative and may be wide, particularly with few tasks. Coverage assumes
independent, identically distributed task pairs sampled from the population of
interest; repeated attempts, adaptive task selection, unscored outcomes and
model changes can invalidate that interpretation. The interval is two-sided
even when the paired test uses a one-sided alternative, so their decisions need
not match.

Neither an interval, p-value, matching hashes, reported model snapshots nor a
nominal rejection establishes causal skill superiority, representative task
coverage, grading authenticity or commercial readiness.

## Comparing multiple task reports

Run the multi-task reporter with an exact plan of task IDs, protocol paths
and hashes, and the corresponding trial directories. Relative paths resolve
against the plan's directory. The command prints a JSON report, including
its verified plan SHA-256, or an error result with exit status `1`.

```bash
python tools/summarize_multi_task_trials.py \
  --plan benchmarks/agent-effectiveness/development/multi-task-historical-example.json
```

The reporter revalidates every single-task result and rejects missing attempts,
duplicate tasks, changed protocol bytes and inconsistent model, partition or
condition definitions. It preserves result hashes, status counts, matched-block
comparisons, grading provenance, limitations and model-snapshot availability.
Pass-rate differences use exact fractions with equal weight per task. If either
condition has an unscored attempt on any planned task, the report retains that
attempt and leaves the aggregate difference unavailable.

### Compare retries with consistency

Choose a retry budget before seeing results. Add `--attempt-subset-size 2`
to the command above to inspect every possible pair of recorded attempts
through exact counts. The optional `attempt_subsets` section reports two
different outcomes for each task and condition.

- `any_pass` measures how often at least one attempt passes. Using the
  successful answer in practice also requires a way to identify it.
- `all_pass` measures how often every attempt passes. For two successes
  and one failure, all three pairs contain a success, but only one pair
  contains two successes.

Each subset of the chosen size has equal weight, without replacement.
For unscored attempts the lower bound counts them as failures and the
upper bound counts them as successes. A missing record still fails
verification. If any task has too few attempts, `insufficient_tasks` names
it and `equal_task_bounds` is null. Otherwise each task counts equally,
even when some have more attempts. These bounds describe the recorded
sample. They cannot forecast adaptive retries or establish superiority.

For three conditions, `attempt_subsets.joint_outcomes` compares the same
repetition IDs across all three. Each condition has four measures.

| Measure | What must happen on the selected attempts |
| --- | --- |
| `any_pass_only_success` | This condition passes at least once. Neither rival ever passes. |
| `any_pass_only_failure` | This condition never passes. Both rivals pass at least once. |
| `all_pass_only_success` | This condition passes every time. Each rival fails at least once. |
| `all_pass_only_failure` | This condition fails at least once. Both rivals pass every time. |

For example, suppose both baselines pass only on repetition 1 and the skill
passes only on repetition 2 of three. Each succeeds on two of the three
possible pairs under the any-pass rule. Only the skill succeeds on the pair
{2, 3}, and only the skill fails on {1, 3}. Reporting both directions
distinguishes this pattern from agreement on every attempt.

Each bound treats unscored slots in the most favorable or unfavorable way
for that particular event. Different events can require conflicting
assignments. Do not add their upper bounds. At size one the figures match
the single-block exclusive results. Larger subsets share observations and
do not increase the number of independent tasks.

### Work through the first pass

`attempt_subsets.stop_after_pass` estimates the work consumed if you could
recognize a pass immediately. It considers every ordering of up to K distinct
recorded attempts with equal probability. Count each attempt through the
first pass, or all K if none passes. Compare `attempts`, `input_tokens` and
`output_tokens` alongside the any-pass bounds at the same K. A lower token
count alone says nothing about answer quality.

For example, one pass using 100 input tokens and one failure using 300 give
two equally likely orders at K = 2. Passing first uses 100. Failing first
uses 400. The average is 250 input tokens and 1.5 attempts. The calculation
keeps each attempt's usage attached to its outcome.

Treating every unscored slot as a pass gives the lower work bound. Treating
each as a failure gives the upper bound. Any missing usage makes the token
estimate null for that task and condition and its equal-task mean. Attempt
counts remain available. This replay assumes fixed attempts, no feedback
between retries and a free, immediate grader. It excludes selection costs,
pricing and any prediction of live retry behavior.

### Describing subsets of attempts

To inspect subsets of recorded attempts, run for example:

```bash
python tools/summarize_best_of_k.py --plan benchmarks/agent-effectiveness/development/multi-task-historical-example.json --k 3 --baseline karpathy
python tools/summarize_best_of_k.py --plan benchmarks/agent-effectiveness/development/multi-task-historical-example.json --k 3 --baseline karpathy --rule all
```

The tool revalidates the plan and underlying results, then reports the exact
fraction of uniformly chosen `k`-attempt subsets containing at least one pass.
For `n` scored attempts and `c` passes this is `1 - C(n-c,k)/C(n,k)`, the
estimator used by [HumanEval](https://github.com/openai/human-eval/blob/b9453e8f1865df0a0057a1383767caa400acfbcf/human_eval/evaluation.py).
Each task has equal weight regardless of its number of attempts. The reference
condition defaults to `default`; use `--baseline` for another planned condition.
The default `--rule any` asks whether at least one selected attempt passed.
`--rule all` instead reports the fraction of subsets where every attempt passed,
`C(c,k)/C(n,k)`. These complementary measures describe different aspects of
repeated outcomes, as discussed in [On Randomness in Agentic Evals](https://arxiv.org/html/2602.07150v3).
Neither measure is a worst-case guarantee or establishes independent sampling.

If any attempts are unscored, the tool reports a range obtained by assigning
all of them failures or passes and withholds the point estimate, even if those
endpoints coincide. A task with fewer than `k` attempts makes the affected
aggregate unavailable. These bounds are not confidence intervals. The fraction
describes recorded subsets; interpreting it as a probability for future runs
requires suitable independent sampling. The `any` rule additionally requires a
way to select a passing attempt.
Adaptive retries, model changes and selection costs require separate analysis.
The recorded example contains one development task with three passes in each
condition, so its k=3 comparison is a tie and does not demonstrate an advantage.

Each plan entry must declare its task brief, prompt template, pinned input-file
hashes and any workspace scaffold. The reporter hashes the declared prompt
after inserting the brief and the declared workspace, rejects identical
prompt-and-workspace declarations under different IDs, and lists exact shared
workspace declarations even when the prompts differ. This prevents exact
duplicates from being counted as separate tasks. The hashes reflect protocol
declarations, not independent verification of the runtime environment; different
hashes do not establish that tasks, fixtures or outcomes are independent. The
reporter checks each retained prompt against its evidence hash, the declared task
template and the frozen hashes of its ordered skill instructions. It permits
the runtime-path substitution and the runner's newline conversion; it checks
that the recorded runtime path is absolute, but does not establish which runtime
was actually used or what the provider received. These are consistency checks,
not proof that the evidence is authentic.

`prompt_runtime_evidence` compares the runtime-path text recorded in matched
prompts within each task. It counts equal, different and unavailable pairs,
and distinguishes attempts without a runtime placeholder from ambiguous
newline interpretations. Reports do not publish the extracted path text or
its hash. Text equality does not prove that the same runtime was used, and
different paths can identify the same runtime. These counts do not change task
scores or establish a performance advantage.

The `paired_outcomes` section also separates blocks where both conditions
passed, only the candidate passed, only the default passed, neither passed, or
at least one attempt was unscored. It reports both pooled block counts and the
average of each task's outcome fractions, giving every task equal weight even
when repetition counts differ. Fully scored tasks are counted as candidate
ahead, default ahead or equal according to their observed pass-rate difference;
any task with an unscored block is counted separately. Equal net differences
can therefore be distinguished from agreement on individual blocks.

The `planned_order_outcomes` section groups paired outcomes by whether the
protocol placed the default or the candidate first in each repetition. It
retains both pooled counts and the counts for each task, including unscored
blocks. With more than two conditions, first means earlier relative to the
other member of that pair; another condition may be scheduled before or between
them. These are planned positions, not independently verified launch times.
Unequal group counts and different outcomes can flag an imbalance worth
investigating, but do not establish an order effect or a causal advantage.
Pooled blocks are not necessarily independent and tasks may have different
numbers of repetitions.

Use `equal_task_and_order_weight` to check how much the result depends on
the mix of planned orders. For each task, calculate the candidate pass
rate minus the baseline pass rate separately for each relative order.
Average those two differences, then average the tasks equally. For example,
if the second condition always wins and the candidate runs second in
three of four blocks, the ordinary difference is +0.50. Giving each
order equal weight produces 0.

The report leaves `mean_difference` null if either order is absent on
any task or any attempt is unscored. The `lower` and `upper` bounds retain
known results and allow each unknown attempt to pass or fail. An absent
order contributes the full range from −1 to +1 for that half of the task.
A different task cannot fill that gap. For a single attempt per condition,
use the original paired analysis and expect this diagnostic to be incomplete.
These bounds do not correct for carryover or verify the actual launch order.

These are descriptive summaries, not confidence intervals or significance
tests. Pooled repetitions need not be independent, task identity alone does
not establish independence, and unscored results remain unknown. Research on
[paired evaluation](https://aclanthology.org/2021.acl-long.179/) motivates
retaining paired outcomes; it does not validate a superiority claim for this
experiment.

`non_default_comparisons` compares every ordered pair of non-default
conditions directly, using their matched repetitions rather than subtracting
two summaries against default. For example, `karpathy` then `improved` reports
improved minus Karpathy. Each pair includes per-task differences, equally
weighted means, paired outcomes, missing-outcome bounds, reported snapshot
identifiers, successful-pair token differences, and planned relative order.
Unscored attempts in one member prevent that pair's complete mean; an unscored
default attempt does not make an otherwise complete non-default pair unscored.
These are the same observed attempts viewed in another comparison, not extra
replications, a confidence interval, or evidence of a model or skill advantage.
Prompt runtime-path evidence remains available only for comparisons with default.
The machine-readable report includes the direct pairs. To render the improved
condition against Karpathy, pass `--baseline karpathy` to
`tools/render_multi_task_chart.py`; it recomputes the selected view from the
recorded attempts and checks it against the direct comparison. The default
chart remains available without that option. Non-default baseline charts show
other non-default conditions; use the default chart for comparisons with default.

For each comparison, `missing_outcome_sensitivity` reports exact lower and
upper bounds from hypothetical pass/fail assignments for all unscored attempts.
For each task, the lower bound assigns unscored baseline attempts passes and
unscored candidate attempts failures; the upper bound assigns the opposite.
The planned attempt count remains the denominator, and the task bounds are
averaged with equal task weight. The report retains per-task bounds and missing
counts. When every attempt is scored, both bounds equal the observed mean.
These assignments do not turn an unscored attempt into an observed outcome:
for an invalid-scope attempt there may be no meaningful binary outcome without
correcting the experiment. The range is not a confidence interval, a rerun
prediction or a superiority test and does not cover other sources of bias.

To see whether a lead depends on one task or one starting workspace, inspect
`paired_influence[baseline][candidate]`. Positive differences favor the candidate.
`omitting_task` and `omitting_workspace` show the equal-task average after each
possible single omission. Match workspace hashes to `declared_task_signatures`.
An empty remainder gives `null`. If any retained pair is unscored,
`mean_difference` is `null` and `lower` and `upper` retain the bounds above.

To check dependence on several tasks, add `--omission-margin-bps 500` for a
five percentage point margin, or use `0` for any positive lead. Choose the
margin before examining outcomes. Under each pair's `minimum_omissions`,
`lower` and `upper` refer to the missing-outcome endpoints above. Each gives
the smallest count of tasks or whole workspaces whose omission would bring
the retained equal-task mean down to or below the margin. A zero means the
endpoint already falls at or below it. A null means no nonempty remainder
can reach it. Each comparison and endpoint is considered separately.

For example, four task differences of +1 and one of −1 average +0.6.
At a margin of 0.25, removing two wins leaves +1/3. Removing three leaves
zero. If three wins share a workspace and the other tasks each have their
own workspace, a single workspace omission suffices. The calculation sums
each task's difference minus the margin within a workspace before ranking
those sums. It retains equal task weights even for unequal workspace sizes.
Keep the full plan as the primary result. These counts measure sensitivity
to the task mix and cannot justify excluding cases or establish significance.

`equal_workspace_weight` averages the task differences within each workspace,
then gives each workspace one vote. For example, three wins in one workspace
and one loss in each of two others give +1/5 per task but −1/3 per workspace
with one attempt per condition. Report both views alongside the original
result. A reversal warrants investigation. These [omission diagnostics](https://journal.r-project.org/articles/RJ-2012-011/index.html)
do not establish independence or justify excluding tasks after scoring.

For each comparison, `model_snapshot_evidence` counts matched pairs with equal,
different or incomplete provider-reported snapshot identifiers. It also lists
the identifiers observed across all planned tasks. The status is
`inconsistent_reported_identifiers` when more than one identifier appears,
even if the identifiers happen to match within every pair; otherwise it is
`incomplete` when any pair lacks an identifier, or
`single_reported_identifier` when all pairs report the same one. Different
identifiers may reflect aliases or changed models; matching identifiers are
not independent proof that the underlying model was unchanged. The descriptive
outcomes remain visible, but inconsistent or missing metadata limits causal
interpretation of the comparison.

The report also summarizes matched input and output token differences. A block
is comparable only when both attempts passed and both recorded usage. It first
averages the paired deltas within each task, then weights tasks equally. A
task mean is unavailable if any of its planned blocks is not comparable; the
across-task mean is unavailable if any task mean is missing. Counts and
individual blocks remain visible. Input includes cached input and output
already includes reported reasoning output. These counts are not priced cost,
statistical significance or proof of greater efficiency.

The separate `all_attempt_usage` section accounts for reported input and output
tokens across every attempt status, including failed and unscored runs. It shows
observed subtotals and usage availability by status and task. Per-task means,
equal-task means and condition-minus-default differences are available only
when all required usage records are present; missing usage is never treated as
zero. This view describes all recorded attempts, so its differences may combine
different outcome mixes. It is not a success-matched comparison, a priced-cost
calculation, or proof of efficiency. Cached input is already included in input;
reported reasoning output is already included in output.

### Compare passes within a token allowance

Choose the allowance before reviewing results. For example, append
`--pass-within-tokens 10000` to the multi-task report command to count
attempts that passed using at most 10,000 input plus output tokens.
Cached input and reasoning output are already included in their respective
totals. Use comparable token accounting across all conditions.

Read `pass_within_tokens.counts` as a breakdown of every planned attempt.
A scored failure counts as `failed` regardless of usage. Among the rest,
known usage above the allowance counts as `over_limit`. A scored pass
with known usage within the allowance counts as `passed`. Remaining
attempts are `unknown`, including a pass without a token report.

`equal_task_rates` gives each task equal weight, even when repetition
counts differ. In `comparisons`, select the baseline and then the candidate.
`difference` subtracts the baseline rate from the candidate rate.
`candidate_only` and `baseline_only` show how often exactly one side met
both requirements in the same repetition. These can reveal offsetting gains
and losses behind a small average difference. Each interval spans the
possible assignments of unknown outcomes. Its endpoints describe missing
data, not sampling uncertainty.

Always check the original pass rates alongside this measure. A faster
failure can never earn credit. The report evaluates recorded attempts.
It cannot predict how an agent would adapt to an enforced stopping limit
or establish monetary savings.

### Separate cached and uncached input

Run `python tools/summarize_multi_task_trials.py --plan <plan.json> --cache-breakdown`.
The optional `cache_breakdown` section covers every recorded attempt, even
when you also request a retry analysis. It uses observed cache counts in the
original execution order. Reordering attempts could change cache reuse.

- `coverage` counts attempts with a reported cache count (including zero),
  missing cache counts and missing usage separately.
- `tasks` reports means per attempt. `equal_task_mean_per_attempt` gives each
  task equal weight. Read `differences.improved.default` as improved minus
  default. A negative uncached difference means fewer uncached input tokens.
- When a record reports 100 input tokens and 80 cached, 20 are uncached.
  If the cache count is absent, either component could range from 0 to 100.
  The two still sum to 100. Missing usage makes the affected task mean,
  condition mean and associated comparisons null.

Compare these figures alongside task success and output usage. A warm cache
can change the split without changing the instructions or the answer. These
counts alone cannot establish lower cost, less latency or better quality.

### Checking recorded results

Run `python tools/check_benchmark_artifact.py --validate-all artifacts/benchmark-runs`
before regenerating the report. An empty validation batch fails. The static
report can still describe a catalog without runtime data. When records are
present, it reports every invalid record and stops before writing any tables.
A complete record of a failed run stays in the results.

Keep the primary result, transcript and supporting files alongside the
record. For scored independent runs, set `outputs.path` to the JSON result
and `outputs.result_sha256` to its SHA-256 after converting CRLF to LF.
The result must identify the skill and scenario in `inputs` and contain the
same `metrics` as the record. The deterministic readiness runner also needs
all ten checks. The validator recomputes pass counts, failures, verdict and
score. Other evaluators retain their own scoring rules.

The source-proof producer hashes sorted JSON instead. These records establish
provenance only. Matching a digest verifies consistency with the recorded
bytes and cannot establish that the experiment took place.

### Token efficiency

For records under `artifacts/benchmark-runs`, reserve
`scenario_requirements.token_efficiency_claim` for an independent benchmark
with strictly fewer tokens and no measured quality loss. Record positive
integer `token_usage_before` and `token_usage_after` in
`evidence.context_memory` alongside numeric `quality_delta` (after minus
before, on a scale where higher is better). In the same object, record
`quality_deltas_by_check` keyed by every unique `objective_checks` ID.
Include every check from the assigned scenario under its exact name.
Additional checks are welcome and must also have measured deltas.
For historical evidence, use the archived scenario definition. If it is
unavailable, report the measurements with the savings claim disabled.
For example, `{"build": 0, "tests": -0.02}` rules out a savings claim even
if another score lifts the average. Both the aggregate and every individual
delta must be nonnegative. Use the same tasks, scoring rule and token
accounting on both sides. A recall benchmark also needs
`delayed_recall_probes`. Keep regressions in the record with the claim
disabled. The validator checks consistency, not measurement authenticity
or statistical significance.

### Replaying the historical plan

Run the read-only tool with `--plan <plan.json>`. The
[historical example plan](../benchmarks/agent-effectiveness/development/multi-task-historical-example.json)
reads the already recorded v2 trials. It was created after those trials and is
not preregistration or a new experiment. It contains one task and therefore
reports the existing zero difference without establishing an advantage. A plan
hash alone cannot prove when a plan was committed, whether tasks are independent,
or whether a grader actually ran. These descriptive figures are not a
significance test, collection-wide conclusion, priced-cost comparison or evidence
of a provider-resolved model identity.

The offline-validation workflow uploads the historical plan's machine-readable
multi-task summary alongside its charts, including the declared task signatures
and shared-workspace groups.

For Python 3.11–3.14, install the `reports` extra from the repository root with
`python -m pip install '.[reports]'`. The maintainer's
`requirements-reports-lock.txt` is generated for the hosted Python 3.14 report
job; it is not a lock for every supported Python version. The compatibility
matrix uses uv-managed CPython builds for Windows 3.11 and 3.12, because the
GitHub-hosted Python catalog does not provide those current patch releases for
Windows; the other matrix jobs use GitHub's Python setup action.

With the `reports` extra installed, render the same verified plan with
`python tools/render_multi_task_chart.py --plan <plan.json> --output <chart.svg>`.
Add `--check` to compare an existing chart without writing it. Dots show scored
individual tasks and the square shows the equal-task mean only when every
planned task in that comparison is scored. Unscored tasks remain counted, and
points may overlap. When outcomes are unscored, a separate line shows their
hypothetical sensitivity bounds; it is not a confidence interval. The chart
recomputes those bounds and status counts from the recorded attempts before
rendering. Recorded counts and rational score components use JSON integers.
The charts compare recorded summaries with recomputed values, including their
JSON types. For a non-default baseline, the combined report reuses each
verified pair for both outcomes and planned order. Each chart stages the
complete SVG before replacing a file. Offline validation tests and uploads a
chart for the historical example, which shows no demonstrated advantage. Rendering
checks require the reports dependencies and run in that workflow's report job.
The chart also counts attempts without snapshot metadata and distinct reported
snapshot identifiers. These are reported metadata, not independently verified
provider identities; distinct identifiers can make comparisons harder to interpret.
Each candidate row also shows its identifier status and the number of matched
pairs with different or incomplete identifiers. `IDs: vary` includes identifiers
that differ between tasks even when each individual pair matches.

Use `--view paired` with the same command to render the paired-outcome chart.
Its stacked bars show the equally task-weighted fractions for both passes,
candidate-only passes, default-only passes, neither passing and unscored blocks.
Task-direction counts and pooled block counts are annotations, not the bar's
denominator. Percentages are rounded; small segments are left unlabeled and
unscored segments are hatched. The renderer checks the paired summary against
the recorded attempts; displayed snapshot IDs are provider-reported and are not
independently verified. The workflow also uploads this view for the historical
plan; it is descriptive and does not establish significance or superiority.

### Does a condition lead on the same tasks against both alternatives?

For three conditions, add `--view joint` to the chart command. The first
section counts matched repetitions. The last section counts each task once,
even when tasks have different numbers of repetitions. It shows where each
condition had the highest pass rate alone, tied for highest or fell below
at least one alternative. A three-way tie can mean all three failed every
attempt. Check the matched outcomes above the counts.

For example, suppose the default passes only task A and Karpathy passes only
task B. A candidate passing both beats either fixed baseline on average,
yet ties for best on both tasks. It never leads alone.

In the JSON report, `joint_outcomes.task_pass_rates` also gives
`mean_gap_to_best_other`. For each task, subtract the higher of the other
two pass rates, then average the differences with equal task weight.
Choosing the better alternative after seeing outcomes favors the comparison
group. Use this diagnostic alongside the planned pairwise comparisons.

For unscored attempts, each range covers all hypothetical pass or fail
assignments. A count's lower limit includes tasks in that category under
every assignment. Its upper limit includes tasks that could fall there.
Upper limits can overlap, so do not sum them. These ranges describe missing
data and cannot establish statistical significance.

### Comparing token usage

For paired token differences, use
`python tools/render_token_chart.py --plan <plan.json> --output <chart.svg>`.
The two panels show input and output counts separately, with complete task means,
the equal-task mean when all tasks are complete, comparable block counts, and
the same per-candidate snapshot evidence.
The workflow also uploads this chart. It describes observed usage; it does not
establish priced cost, efficiency, statistical significance or agent superiority.
