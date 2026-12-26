---
name: tdd-workflow-current
description: Write regression tests for existing code or drive a change from a failing test. Use for tests-only requests, bug reproduction and the red, green, refactor cycle.
license: MIT
metadata:
  source: affaan-m/everything-claude-code
  source-commit: c05b2d6614f62f6db0047669aa4eefb223d478f9
  revision-status: experimental-unbenchmarked
---

# Test-driven development

Find the public entry point and one nearby test. Identify the input, the
observable result and a plausible wrong result. Derive the expectation
from the contract or an independent example.

## Writing tests only

Call the supplied implementation through its real import or fixture.
Keep production code intact. A replacement hidden in the test can pass
even when the component is broken. Mock only dependencies outside the
behavior being tested.

Check how the runner collects and invokes the test. Start with one
complete case. Assert the returned value, error or visible state change
that distinguishes the wrong behavior. For an in-place operation, inspect
the caller's object after the call. For a rejected operation, also check
what must remain unchanged.

Run the case against the unchanged component when possible. A passing
regression test can be correct here. If practical, keep the test fixed
and perturb one behavior in a disposable copy. Confirm the intended
assertion fails, then rerun the original. If the test still passes, check
which implementation ran, whether the input exposes the fault and what
the assertion observes. Report any conflict between code and contract.

Deliver exactly the requested format. With no runner, trace the call by
hand and leave execution unclaimed.

## Changing behavior

1. Reproduce the defect or missing behavior before editing. Check the
   failing assertion or diagnostic at the intended call. Resolve unrelated
   setup, collection and teardown errors separately. If the API is missing,
   demonstrate the behavioral failure once the call is possible.
2. Make the smallest change that satisfies the case. Repeat the same
   command, inputs and assertions. If the test was wrong, correct it and
   reestablish the baseline where possible.
3. Refactor with passing checks. Exercise affected callers, run required
   gates and report failures, skips and gaps in coverage.

## Unexpected results

- **No change after a fix.** Check the loaded file or build in a fresh
  process with an empty cache. Keep both observations.
- **Fails only in the suite.** Replay alone and after the suspected
  predecessor, then reverse the order. Isolate leaked state. If order is
  contractual, test the sequence explicitly.
- **Intermittent failure.** Control inputs and clocks. Wait for an
  observable event with a deadline. Register cleanup as resources are
  acquired and join owned workers even on failure.
