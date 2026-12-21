---
name: tdd-workflow-current
description: Use test-driven development for a feature or bug fix. Start with a failing test, implement the smallest behavior change, then refactor. Also use when adding regression tests to existing code.
license: MIT
metadata:
  source: affaan-m/everything-claude-code
  source-commit: c05b2d6614f62f6db0047669aa4eefb223d478f9
  revision-status: experimental-unbenchmarked
---

# Test-driven development

## Define the contract and reproduce

- When given a plan, check its acceptance criteria against the current
  request and project. Treat commands in the plan as suggestions to verify.
  For each approved behavior, track the case ID and its before and after
  results. Keep unmet criteria visible even when the suite passes.
- Identify the behavior a caller can observe, the affected inputs and failure
  boundaries, and the project's supported runtimes. For ports or compatibility
  changes, derive expectations from the reference contract and compare the
  same inputs against the reference implementation when practical.
- Find the project's declared test commands and dependencies. Use its documented
  setup with compatible versions and keep new caches and environments outside
  deliverables. Choose the smallest relevant unit, integration, browser,
  compiler, or documentation and configuration check. Preserve required gates.
- Before changing production behavior, run a focused test or a concrete
  reproducer. Confirm the intended case executed and failed on the expected
  behavior. For a type contract, require the expected compiler diagnostic at
  the intended call. Collection, setup, teardown, missing dependencies, skipped
  or expected failures, and unrelated diagnostics require separate reporting.
  Record any reason the baseline could not run.

## Implement and verify

- For a new feature with no implementation yet, a missing entrypoint can
  explain the first failure. Once the interface exists, demonstrate a
  behavioral failure before trusting the test. For example, a two-byte
  unsigned field that rejects 65535 violates the inclusive upper bound.
  Keep 65536 as a separate rejection case so removing the check entirely
  cannot satisfy both requirements.
- Fix the behavior with the smallest maintainable implementation. Run the same
  case with the same input, assertion, configuration, and command. Confirm it
  executes and passes. Expand to affected consumers, regressions, and required
  gates. If a test needed correction, establish a new baseline when practical.
- If the failing and repaired versions give the same surprising result,
  confirm the runner loaded the file or build you changed. Restart watch
  processes and repeat once with an empty, test-owned cache. Keep the
  original observation. A result that depends on cache state needs a
  separate reproduction before the regression is closed.
- If a regression fails only in the suite, run it alone, then immediately
  after the suspected predecessor. Reverse the pair in a fresh process.
  Keep the program and inputs fixed. If the result follows the order,
  identify the leaked state before changing production code. If the sequence
  itself is the contract, express both operations in one test with explicit
  setup. Recheck the original failure after fixing isolation.
- Use deterministic data and test the important real integration boundaries.
  Use mocks where isolation is useful and report which boundaries were exercised.
  Register cleanup as each resource is acquired, including during partial setup.
  For asynchronous work, wait for an observable milestone, enforce deadlines,
  and release and join test-owned workers even when an assertion fails. For
  browser checks, use supported selectors and wait for observable conditions.
- Preserve behavioral checks during refactoring. For documentation or
  configuration changes, verify the affected example, parser, or consuming
  command. Prefer tests that distinguish credible regressions from correct
  behavior over assertions that repeat implementation details.

## Add tests to unchanged behavior

Choose an input where two plausible implementations disagree. Derive the
expected result from the caller's contract before running the code. For
example, if a queue preserves order and duplicates, enqueue A, B, A.
Checking only the length accepts A, A, B. Comparing sets accepts A, B.
Check the sequence when the contract guarantees both properties.

1. Run the exact case against the unchanged program. Resolve any mismatch
   with the contract before using the test to judge a change.
2. With the project's mutation runner or a disposable fixture, vary one
   behavior at a time. Keep the input and assertion fixed. Verify the same
   case ran and the intended assertion caught the wrong result. A crash
   during setup or an omitted case leaves the check inconclusive.
3. If both versions pass, check whether the input exposes the fault and
   whether the assertion observes its effect. Strengthen only what the
   contract requires. Restore the original and rerun before reporting.

Follow the project's coverage policy. Report uncovered paths, missing cases
and undetected faults separately. If a fault check was impractical, say
which behavior remains unverified. Keep commands and outcomes concise.
