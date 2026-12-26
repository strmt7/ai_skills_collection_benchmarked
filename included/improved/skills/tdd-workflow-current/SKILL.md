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

Start with observable behavior, input limits and the supported runtime.
Check proposed steps against the request and project. Track each approved
case and its before and after results, including any unmet criteria.

## Write a test that can distinguish a regression

Use the public interface and the project's test conventions. Work out the
expected result independently. For a port, compare the same inputs with
the reference implementation when available. Choose a case where plausible
implementations disagree. If a queue promises order and duplicates, enqueue
A, B, A and compare the sequence. A length check accepts A, A, B and a set
comparison accepts A, B.

**Tests only.** Leave production behavior intact. Use the supplied component
directly. A local substitute can pass even when the real component breaks.
Verify how the runner calls your test and where each dependency comes from.
Respect the requested output format. If execution is unavailable, trace the
call and expected value by hand and leave execution unclaimed.

When running tests against unchanged behavior, resolve any discrepancy
between contract and implementation first. Use a disposable fixture or
mutation runner to vary one behavior at a time. Keep the case fixed and
confirm the intended assertion fails. If it still passes, check whether the
input exposes the difference and the assertion observes it. Restore and
rerun the original. Report untested behavior and surviving faults separately.

## Change behavior

1. Use the project's documented setup and compatible dependencies. Keep
   caches and environments outside deliverables. Run a focused reproducer
   before editing. Confirm the intended case failed for the expected reason.
   For a type contract, verify the diagnostic at the intended call. Separate
   collection, setup, teardown, skipped cases, expected failures and unrelated
   diagnostics from behavioral failures. Record any barrier to a baseline.
2. A missing entrypoint can explain the initial failure. Once it exists,
   demonstrate a behavioral failure. For example, an unsigned two-byte
   field must accept 65535 and reject 65536. Testing both catches a repair
   that simply drops the limit.
3. Make the smallest maintainable change. Rerun the same input, assertion,
   configuration and command. If the test needed correction, reestablish
   the baseline where practical. Refactor with passing checks, then verify
   affected consumers and required gates. Follow the project's coverage
   policy and identify gaps even when the suite passes.

## Diagnose unexpected results

- Same surprise before and after a fix? Confirm the runner loaded the
  changed file or build. Restart test-owned watchers and retry once with
  an empty test cache. Preserve both observations and reproduce any cache
  dependency separately.
- Suite-only failure? Run alone, after the suspected predecessor and in
  reverse order in fresh processes. Hold inputs constant. Locate leaked
  state before changing production code. If order is contractual, exercise
  the sequence in one test. Recheck the failing order after repair.
- Use deterministic data, exercise real integration boundaries where they
  matter and identify mocked boundaries. Register cleanup on acquisition
  so partial setup is covered. For async work, wait for an observable event
  with a deadline. Release and join owned workers even on assertion failure.
- Use supported browser selectors and observable conditions. For docs or
  configuration, verify the example, parser or consuming command. Report
  commands and outcomes concisely when the output format allows.
