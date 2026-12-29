---
name: verification-loop-shell-status
description: Verify a change before delivery. Check affected callers, actual test outcomes, shell and CI status, installed artifacts and the revision that reached users.
license: MIT
metadata:
  source: affaan-m/everything-claude-code
  source-commit: c05b2d6614f62f6db0047669aa4eefb223d478f9
  revision-status: experimental-unbenchmarked
---

# Verify a change

## Review a supplied run (`review-reported-outcome`)

Use only the supplied evidence. Identify the requested outcome, selected
cases, setup status and command exit. A green report may cover a smaller
selection than the request. Name a missing check or contradicting result
before accepting the claim. If all you have is a summary, say what it
reports and what remains unknown. Stop here without project access.

## Choose cases before running (`plan-verification`)

Identify the intended base, changed behavior, affected callers and required
gates from the request, instructions, manifests and CI. Include generated
outputs, staged and unstaged edits and relevant untracked files. Preserve
unrelated work.

Inspect the caller and the assertions guarding it. Select the reproducer
and a nearby behavior that must survive the fix. Record their identities
from the required scope before looking at passing reports. The same filter
can silently omit a case twice. Stop with the proposed cases and expected
outcomes if you cannot execute them.

## Run the project checks (`verify-change`)

Use the project's configured runner. Reproduce the defect when practical
and verify the predicted failure. Check the focused behavior, direct
consumers and required wider gates. A syntax check or coverage number
alone cannot establish a runtime claim.

Check the reported example separately from the suite. If it still
fails, keep the repair open. If both pass, try a nearby case that
would disprove the proposed rule. Check any explicit constraints on
the change itself, such as a public signature that must stay intact.

Record the revision, environment, command, status and evidence before
showing excerpts. For pipelines or wrappers, [check arguments and exit
propagation](references/native-command-status.md). Verify the payload
and diagnostic callers receive. Keep raw logs private. Preserve failed
attempts and retry only for a stated reason.

### Check what actually ran

Compare case identities and outcomes. A new passing test can hide a lost
regression in the totals. Separate assertion failures from setup errors,
timeouts, skips and work never started.

Check three things independently. Did setup finish? Did the intended
cases pass? Did the test process and the whole command succeed?
A later cleanup step can return success after a failure. A passing
subset can omit a failing case. Reproduce unrelated failures on the
unchanged revision and report them separately.

## Compare pytest outcomes (`verify-pytest-cases`)

Run the selected pytest scope on the two revisions. Keep both exits and
fresh single-suite JUnit reports. Use the [report comparison](scripts/compare_pytest.py)
in this skill's directory with isolated Python 3.11+ and defusedxml, or use
uv with the inline dependency. Choose case names from the test contract.

```sh
uv run --no-project --script scripts/compare_pytest.py before.xml after.xml \
  --exit-codes "$before" "$after" \
  --require-fix test_totals 'test_rounding[zero]' \
  --require-pass test_totals 'test_rounding[negative]'
```

Use the two observed pytest exits. A failing baseline with matching
failures in its report can recover. A nonzero final exit needs review
even if all cases passed. Without `--exit-codes`, only the reports
are compared. Never fill in missing statuses.

Both flags take exact JUnit `classname` and `name` values and require
both exits. Repeat a flag for additional distinct cases.

- Use `--require-fix` for a reported failure that must become a pass.
  Setup errors, skips and strict unexpected passes cannot establish
  the initial failure.
- Use `--require-pass` for a case that must pass in the final run,
  even if absent from the baseline. A skip in both runs still fails
  this requirement.

Inspect the actual failure, assertion, inputs and expected-failure
markers. A non-strict unexpected pass can look like a pass in XML.
The comparator cannot infer unnamed requirements or prove assertions ran.

Exit 0 means the requested comparisons passed. Exit 1 requests review
of missing cases, failures, errors, changed skips, unmet targets or
process issues. Exit 2 means invalid input, including duplicate case
identities or reports over 16 MiB. Keep sensitive case names out of
command histories and shared logs. Use `--show-cases` only locally.

## Match the environment to the claim

- **Installed behavior.** Reproduce from outside the checkout. Check the
  path, version and backend loaded before rebuilding. For Python, retry
  with a fresh process and empty bytecode cache. `-B` still permits reads.
- **Parity.** Run each build in its own process with independent inputs.
  Verify the reference digest before and after. Compare results, errors
  and input mutation. Check for fallback implementations.
- **Cancellation.** Identify the owned worker by runtime ID or PID and
  start time. Interrupt an active disposable job. Verify the caller and
  worker both stopped by the deadline, partial output stayed unpublished
  and unrelated work continued. Record manual recovery separately.
- **Delivery.** Rerun affected checks after edits. Match CI to the final
  commit. For an authorized deployment check, verify the live version
  and behavior independently. Keep local-only tasks local.

Lead with the behavior verified, failures and remaining acceptance gaps.
