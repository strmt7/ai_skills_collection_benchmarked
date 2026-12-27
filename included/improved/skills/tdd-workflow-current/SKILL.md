---
name: tdd-workflow-current
description: Write a regression test or repair code against a failing test. Use an existing failing case when tests must stay unchanged.
compatibility: Read the caller and nearby tests. Test design needs permission to supply tests. A repair needs a working runner, permission to edit code and an existing failing case or permission to write one.
license: MIT
metadata:
  source: affaan-m/everything-claude-code
  source-commit: c05b2d6614f62f6db0047669aa4eefb223d478f9
  revision-status: experimental-unbenchmarked
---

# Test-driven development

Choose the path that fits the request.

- **Tests only.** Keep production code intact. A proposed test is not
  a recorded failure.
- **Repair with fixed tests.** Identify an existing case that exercises
  the reported behavior. Run it unchanged. If it passes or cannot run,
  stop this cycle and report the gap. Leave the tests intact.
- **New failing test and repair.** Write the smallest case that exposes
  the defect. Confirm the failure before changing production code.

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
   and assertions. If the test contradicts the contract, explain why.
   Correct it only when permitted and establish a new baseline.
3. Check both the reported example and existing behavior. If the example
   passes but a previously passing case fails, compare their inputs at
   the changed decision. If only the example fails, trace the path the
   suite missed. If both pass, check a different boundary from the
   contract. With fixed tests, trace it by hand if no case covers it.
4. Refactor with passing checks. Exercise affected callers, run required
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
