# Controlled benchmark subjects

The owner approved this narrow exception for measuring coding-agent behavior.
It does not establish that an experiment or execution boundary is qualified.

For new work, use the [Muse comparison protocol](muse-benchmarks.md). The two
conditions are the same Muse deployment without skills and with the frozen
intervention. No other model participates, including as judge. Use only
the existing shared on-demand profile under its owner's instructions. Never
install, reconfigure or stop it. Recheck identity, capacity and physical
memory, yield to other projects and pause at 90% usage. Keep host settings,
native responses, reasoning and private task material out of Git.

## Shared runtime decisions

Use the owner's private guide for the profile, connection details and
request settings. Apply these decisions when a benchmark or readiness
check needs the service. Inspect the live runtime in the owning account.
A working desktop or a recorded status file alone cannot establish
whether the requested profile is serving.

- **Ready.** Reuse it after the admission checks below.
- **Starting.** Wait for the same operation. Recheck live status after
  a timeout. Do not start a second copy or cancel another request.
- **Stopped.** Check startup capacity, then use the normal start command once.
- **Stale with `owner_host_lost`.** Inspect the reported recovery advice
  and check for the original server, engine and listener. If the installed
  controller directs normal startup after the owned child exits, that child
  is gone and the startup checks pass, the same start command is authorized.
  Let the controller validate ownership and recover its own record. If it
  refuses, preserve the error and reassess. Never use cleanup, restart,
  process termination or manual state edits to force recovery.
- **Other or uncertain.** Inspect the error read-only. Continue independent
  work if the safe next action is unclear.

Before startup, check all profiles, running engines and launches, including
ones outside the profile list. Require a free target port and enough RAM
for a cold load with working space below 90% physical use. Recheck immediately
before starting. If an engine appears or ownership is uncertain, yield.
Leave the service available after use. Never change its idle policy.

Before any request, verify ready state, launch attestation, API identity,
loopback listener ownership by the reported child and the approved model.
Disable proxies and redirects. Recheck physical memory, including reload
headroom after idle time. Use a public readiness control before private
collection. A successful control is not a scored comparison.

### Share Strata with other projects

Use the built-in queue. Do not create a second scheduler, lock out other
clients or reserve a whole batch. Apply these steps to controls and scored
requests alike.

1. Immediately before each submission, read the aggregate `work` counters
   from the approved telemetry endpoint. Keep other clients' request
   details private. Require the admission limit specified in the private
   guide and an integer reservation count between zero and that limit.
   If telemetry is missing, inconsistent or full, defer and check again.
2. Free capacity equals `admission_limit - admission_reserved`. Respect
   existing waiters. With a free slot and no waiting work, submit at most
   one request through the normal endpoint. An active request can keep
   running while ours waits its turn. A stricter frozen study can require
   idle service. Never add another request while ours is outstanding.
3. Capacity can change after the check. Honor HTTP 429 and `Retry-After`.
   Recheck admission after a bounded wait. Preserve every attempt and
   the study's interruption and retry rules. A timeout does not establish
   that the server abandoned the request. Never replay a possibly accepted
   attempt to fill a missing result.
4. Yield on resource pressure and pause at 90% physical memory use. Limit
   cancellation to this project's own request. Leave the service running.
   Record contention separately from task quality and timing.

## Study isolation

Use one development controller. Benchmark subjects are serial, isolated
experimental conditions, never delegated developers or reviewers. Do not use
collaboration agents or parallel model trials.

For a valid no-skills baseline, subjects must not discover this collection's
AGENTS.md, host skills, memory or development context. Freeze identical task
inputs, model settings, ordinary agent tools, budgets and environment across
conditions; vary only the declared intervention. The controller may choose its own
tools independently. Freeze subject tool access before the experiment.
Maintain the single-session development rule.

Runner/grader integration and execution/collection isolation qualification are
permitted for these trials. Preserve the launch refusal until the actual
complete boundary passes independently specified positive and negative
controls for the selected study. Reuse current evidence when its source and
scope match. A study requires its own working model route, original task and
grader admission, and frozen analysis. Another study's environment or an
unrelated catalog review does not delay it. Preserve each frozen schedule and
denominator. Do not substitute a host subprocess or unqualified launcher.
Qualify the runner and grader with independent controls. Once a study is
admitted, score valid model failures through the frozen grader and retain each
attempt in its assigned condition.
Security-scanner, code-scanning-alert and history-scan remediation remain paused.
The owner's subsequent dependency-maintenance instruction permits package and
tool updates and Dependabot remediation. Qualify complete compatible graphs,
retain failure evidence and preserve immutable upstream mirrors. This does not
authorize alert suppression or relax the separate model-launch qualification.

Begin with public, development-exposed tasks to qualify infrastructure and
calibrate difficulty. Task contracts and evaluators must be independent of
candidate skill text. Do not retrieve benchmark solutions or select tasks for
the largest observed candidate gains. Preserve every attempt, setup failure,
timeout, negative effect and missing measurement. Qualify the route on a
separate public control before any scored trial. Do not access holdouts
before freezing the candidate and confirmatory
selection, sample size, thresholds and analysis.

Use fresh workspaces, separate hidden grading material, explicit resource,
output and time limits, job-owned process cleanup and only the required model
endpoint. Record requested and provider-resolved identities separately. Do not
copy credentials into fixtures or logs, access personal profiles, start
persistent services or modify other user repositories. External public
repositories are disposable benchmark inputs only.

Publish on main through the authenticated GitHub connector. Subjects cannot
publish repository changes. Keep the release/tag hold. Report gains only for
the tested models, tasks and environments; this exception establishes no
efficacy result or commercial readiness.
