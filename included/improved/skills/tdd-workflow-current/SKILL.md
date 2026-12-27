---
name: tdd-workflow-current
description: Write regression tests or drive a code change from a failing test. Use when you can supply tests. Use the full cycle when you can run them.
compatibility: Test design needs the caller and nearby tests. Changing behavior through a failing test needs a working test runner and permission to change code.
license: MIT
metadata:
  source: affaan-m/everything-claude-code
  source-commit: c05b2d6614f62f6db0047669aa4eefb223d478f9
  revision-status: experimental-unbenchmarked
---

# Test-driven development

First check the deliverable. For a test-only request, keep production
code intact. If the task excludes test changes and you cannot run an
existing check, skip this workflow. Follow the requested edit contract.
A proposed test is not a recorded failure.

Find the public entry point and one nearby test. Identify the input, the
observable result and a plausible wrong result. Derive the expectation
from the contract or an independent example.

## Writing tests only

Trace one input from the test body through
the public call to the assertion. Verify the import, fixture and instance
actually used. A helper can construct the right object yet return an
answer from a stub. A call during setup can leave the test body exercising
nothing. Replace only dependencies outside the behavior being tested.

Check how the runner collects and invokes the test. Start with one
complete case. Assert the returned value, error or visible state change
that distinguishes the wrong behavior. For an in-place operation, inspect
the caller's object after the call. For a rejected operation, also check
what must remain unchanged.

Run the case against the unchanged component when possible. A passing
test can be correct here. Check sensitivity in a disposable copy when
practical. Keep the test fixed and change one relevant behavior.
Confirm the intended assertion fails, then rerun the original.

If the test stays green, distinguish three causes before adding cases.

- **Call missed.** Check the selected test, fixture binding and early
  returns. Use a temporary trace when needed.
- **Result unchanged.** Find an input that distinguishes the competing
  behaviors. Check whether a transformation masks the difference.
- **Result changed.** Follow the actual value into the assertion. Check
  the observable effect or returned data. Assert call counts only when
  the interaction itself is required.

Report conflicts between implementation and contract.

Deliver exactly the requested format. With no runner, trace the call by
hand, including how a wrong result reaches the assertion. Leave execution
unclaimed. If an observed failure is required, report the missing check.

## Changing behavior

1. Reproduce the defect or missing behavior before editing. Check the
   failing assertion or diagnostic at the intended call. Resolve unrelated
   setup, collection and teardown errors separately. If the API is missing,
   demonstrate the behavioral failure once the call is possible.
2. Locate where behavior first diverges. Check a neighboring input that
   must keep working. Fix the cause and repeat the same command, inputs
   and assertions. If the test was wrong, correct it and reestablish
   the baseline where possible.
3. Refactor with passing checks. Exercise affected callers, run required
   gates and report failures, skips and gaps in coverage.

Before submitting, compare the final change with the version you tested.
If a later edit changes it, repeat the affected checks. A successful run
on an earlier version does not verify its replacement.

## Unexpected results

- **No change after a fix.** Check the loaded file or build in a fresh
  process with an empty cache. Keep both observations.
- **Fails only in the suite.** Replay alone and after the suspected
  predecessor, then reverse the order. Isolate leaked state. If order is
  contractual, test the sequence explicitly.
- **Intermittent failure.** Control inputs and clocks. Wait for an
  observable event with a deadline. Register cleanup as resources are
  acquired and join owned workers even on failure.
