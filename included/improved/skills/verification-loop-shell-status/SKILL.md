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

Identify the intended base, changed behavior, affected callers and required
gates from the request, instructions, manifests and CI. Include generated
outputs, staged and unstaged edits and relevant untracked files. Preserve
unrelated work.

## Start with the claim

Reproduce the defect when practical. Name the outcome that distinguishes
a repair from a plausible wrong result. Use the project's runner and
configuration. Check the focused behavior, direct consumers and required
wider gates. Inspect uncovered paths and the assertions protecting them.
A syntax check or a coverage number cannot establish a runtime claim.

Check the reported example separately from the suite. If it still
fails, keep the repair open. If both pass, try a nearby case that
would disprove the proposed rule. Check any explicit constraints on
the change itself, such as a public signature that must stay intact.

Record the revision, environment, command, status and evidence before
showing excerpts. For pipelines or wrappers, [check arguments and exit
propagation](references/native-command-status.md). Verify the payload
and diagnostic callers receive. Keep raw logs private. Preserve failed
attempts and retry only for a stated reason.

## Check what actually ran

Compare case identities and outcomes. A new passing test can hide a lost
regression in the totals. Separate assertion failures from setup errors,
timeouts, skips and work never started.

Check three things independently. Did setup finish? Did the intended
cases pass? Did the test process and the whole command succeed?
A later cleanup step can return success after a failure. A passing
subset can omit a failing case. Reproduce unrelated failures on the
unchanged revision and report them separately.

For two single-suite pytest JUnit reports from the same scope, optionally
run [the report comparison](scripts/compare_pytest.py) from this skill's
directory. Use an isolated environment with Python 3.11+ and defusedxml,
or let uv resolve the inline dependency.

```sh
uv run --no-project --script scripts/compare_pytest.py before.xml after.xml --exit-codes "$before" "$after"
```

Use the two observed pytest exits. A failing baseline with matching
failures in its report can recover. A nonzero final exit needs review
even if all cases passed. Without `--exit-codes`, only the reports
are compared. Never fill in missing statuses.

For a repair, identify the failing test before the edit. Append
`--require-fix test_totals 'test_rounding[zero]'` using the exact
JUnit `classname` and `name`. Repeat for each required case. This needs
both exits and checks that every named case went from a reported
failure to a reported pass. Missing cases, setup errors, skips and
pytest's explicit strict unexpected passes do not demonstrate that
transition. Verify the original failure reason and unchanged assertion
yourself. A non-strict unexpected pass can look like a pass in XML.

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
