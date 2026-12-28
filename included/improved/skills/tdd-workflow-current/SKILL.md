---
name: tdd-workflow-current
description: Write a regression test or repair code against a failing test. Use an existing failing case when tests must stay unchanged.
compatibility: Read the caller and nearby tests. Test design needs permission to supply tests. A repair needs a working runner, permission to edit code and a reproducible failure or permission to write a failing test.
license: MIT
metadata:
  source: affaan-m/everything-claude-code
  source-commit: c05b2d6614f62f6db0047669aa4eefb223d478f9
  revision-status: experimental-unbenchmarked
---

# Test-driven development

Choose the path that fits the request.

- **Tests only** (`write-regression-tests`). Supply a test and explain
  which wrong result it rejects. Leave production code unchanged.
  Report an observed failure only if you ran the test.
- **Fixed tests** (`repair-existing-failure`). Run the relevant cases
  unchanged. If they pass, try the reported input through the public entry
  point when permitted. A reproducible mismatch can guide a repair
  even if the suite misses it. If neither check exposes the defect,
  report that gap and keep any diagnosis provisional.
- **New test and repair** (`red-green-refactor`). Write the smallest
  case that exposes the defect. Confirm the failure before changing
  production code. Keep the assertion fixed through the repair.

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
3. Compare the same failing case and the working neighbor before and
   after the change. Confirm the original assertion now passes, with
   the same inputs and expectations. Look for a skipped test, changed
   fixture or early return that could explain an apparent recovery.

## Decide whether to keep the change

- **The reported behavior still fails.** Reject this candidate as a fix,
  even with a green suite. Trace the first wrong intermediate value
  through its last write. Check which implementation the caller loads.
- **A working case broke.** Compare the paths where the two inputs
  diverge. Narrow the change and rerun both.
- **Both pass.** Try an input that distinguishes the intended rule from
  a special case. For example, a retry that succeeds on the second
  attempt says nothing about when retries stop. With fixed tests, use
  an allowed direct call or label a manual trace as unverified.
- **A check never reached the assertion.** Resolve the setup or runner
  problem before drawing a conclusion about the behavior.

Refactor only with passing checks. Review the final diff against the
request, including constraints the tests cannot enforce. Exercise affected
callers and required gates on the delivered version. A later edit requires
repeating the checks it could affect.

## Unexpected results

- **No change after a fix.** Check the loaded file or build in a fresh
  process with an empty cache. Keep both observations.
- **Fails only in the suite.** Replay alone and after the suspected
  predecessor, then reverse the order. Isolate leaked state. If order is
  contractual, test the sequence explicitly.
- **Intermittent failure.** Control inputs and clocks. Wait for an
  observable event with a deadline. Register cleanup as resources are
  acquired and join owned workers even on failure.
