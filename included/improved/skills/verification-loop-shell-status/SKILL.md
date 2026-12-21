---
name: verification-loop-shell-status
description: Review a change before merge or delivery. Choose verification checks for affected callers, run the project’s required commands and confirm CI results, shell exit status and the installed artifact.
license: MIT
metadata:
  source: affaan-m/everything-claude-code
  source-commit: c05b2d6614f62f6db0047669aa4eefb223d478f9
  revision-status: experimental-unbenchmarked
---

# Verify a change

Read the repository instructions, manifests and relevant CI. Identify the
requested behavior, affected callers, supported environments and required checks.
Resolve the intended base from live source control. Preserve unrelated changes.

## Choose checks that expose the defect

- Define observable outcomes, boundaries and plausible wrong results. For a
  bug, reproduce the failure when practical and keep the focused case after
  the repair.
- Use the project's declared runner, dependencies, commands and configuration.
  Start with the affected behavior, then cover direct consumers and required
  broader gates. For runtime claims, verify the built or installed artifact
  those consumers use. Separate syntax checks, focused behavior and full-scope
  verification.
- Follow the project's coverage policy and inspect unexercised behavior.
  Qualify tests through their real assertions and case reports. A reported
  coverage percentage alone leaves assertion correctness unresolved.

## Preserve actual results

Run the required executable with the intended arguments. Capture its complete
bounded output and exit status before showing excerpts. For a shell pipeline
or output wrapper, [verify argument and exit propagation](references/native-command-status.md).
Check that callers receive the return status, structured payload and failure
diagnostic they depend on.

Record the command, tool/runtime, input revision, intended case IDs, outcome and
retained evidence. Confirm the failure phase and actual diagnostic. Distinguish
assertion failures from setup, timeouts, aborts, skips and unavailable checks.
Retain the first failure when a corrected invocation later passes. Retry when
evidence identifies a transient failure or an input to correct.

## Verify cleanup when a command starts other work

For a job that starts a service, container, or remote task, record its
owned identifier before testing cancellation. In a disposable environment,
confirm the work is active, then interrupt the caller. Check the caller and
the actual worker separately. A wrapper can exit while the worker keeps
writing. Query the owning runtime until the agreed deadline. Match process
IDs with start times when IDs can be reused.

For example, interrupt an export after the first chunk. Verify the writer
stopped, partial output stayed unpublished, and an unrelated export kept
running. Record automatic cleanup separately from any recovery you had to
perform. Keep the interruption visible even if a fresh export succeeds.

## Check and report the delivered scope

Review staged and unstaged changes, generated outputs and relevant untracked
files. Validate source identities and rerun affected checks after input changes.
Keep required gates visible, honor authorized scope, and verify hosted results
against the delivered commit. Keep credential-bearing logs private.

When a reported failure occurs only after installation, repeat one
discriminating case from outside the checkout. Record the path and version
actually loaded, compare them with the intended build and check the same
observable result. A clean rebuild can mask a stale package. Preserve the
original observation before replacing it.

For a Python rerun after an in-place replacement, a matching path alone
is weak evidence. Compare the loaded behavior in a fresh process with
a new, empty bytecode cache. `-B` prevents writes but permits reads. If
the two runs differ, record both outcomes and preserve the original cache
until the discrepancy is explained.

For reference comparisons, run each build in a separate process with its
own copy of the input. Verify the reference digest before and after the
run. Compare results, raised errors and changes to inputs independently.
If a wrapper can fall back to another implementation, demonstrate which
backend executed before claiming native parity.

When acceptance depends on a deployed environment, check the intended
version there within the authorized scope. Record the target, observed
version, behavior and evidence separately from build and CI results.
If the target was unavailable or ran an older version, identify the
missing check. A successful response from an earlier deployment leaves
the proposed change unverified.

Lead with the resulting behavior, the checks that ran and any unmet
acceptance criteria. Keep local-only tasks local.
