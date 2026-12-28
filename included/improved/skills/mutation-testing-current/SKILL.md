---
name: mutation-testing-current
description: Use mutation testing to find missing checks. Establish a passing baseline, apply one isolated fault and investigate why the suite misses it.
compatibility: Needs a working baseline, an isolated copy and a compatible mutation runner. Changing tests is a separate step.
license: CC-BY-SA-4.0
metadata:
  source: trailofbits/skills
  source-commit: e8cc5baf9329ccb491bfa200e82eacbac83b1ead
  revision-status: experimental-unbenchmarked
---

# Mutation testing

Use `assess-mutants` to distinguish a gap in the tests from a fault
that makes no observable difference. Preserve the suite for this
comparison. Propose a witness before changing any tests.

Start with the unmodified suite. Record the source revision, command,
configuration and observed cases. Resolve a failing baseline before
attributing any failure to a mutant.

If you have only a report, distinguish observed statuses from hypotheses
about survivors. Check the source revision, target and covered tests
before proposing a new assertion. A survivor alone cannot tell you
whether the changed behavior was reachable or observable.

## Calibrate the run

- Check the language, runner and platform. Pin a compatible tool and
  inspect its effective target list. Exclude tests, generated code and
  dependencies. See [provider checks](references/providers.md) for
  Mewt, Muton and StrykerJS. The StrykerJS 10.1.1 control covered only
  the Node.js command runner on Windows x64. Verify other environments.
- Work in a disposable copy. Bound time, output, storage and processes.
  Sample representative changes, including compilation and setup, before
  estimating wider costs.
- Confirm an assertion detects a known wrong result. Check that the tool
  can also report a survivor using a deliberately weak test in the copy.
  Keep native results and timeouts.

## Explain one result

Follow the first point where the original and changed behavior diverge.

1. Did the selected test load the changed build and reach the expression?
2. Did its inputs make the change matter? Replacing `x <= 8` with `x < 8`
   changes acceptance at 8. On an integer domain, `x < 9` can be equivalent.
   Establish the supported domain before declaring equivalence.
3. Did the difference reach an observable return value, error or side
   effect? Snapshot expected state before in-place changes.
4. Would the assertion reject that difference? If test changes are
   permitted, add the smallest witness in a separate run. Check the
   same case on both builds and explain why it failed.

For subset selection or order-sensitive failures, reproduce the exact
cases, order, seed and worker settings on unchanged code. A failure there
leaves detection unresolved. Preserve the tool's classification separately.

## Compare campaigns

Match source, operators, filters and denominator. Compare detected faults
by location and change. Equal scores can hide a lost regression. Keep the
original score and counts for detected, surviving, uncovered, equivalent,
timed out, invalid, skipped and unexecuted changes as applicable. Explain
how the provider counts each status. Decide how to handle unresolved
cases before a wider run.

Save configuration, identities, native reports, elapsed time and open
questions before clearing state. Verify original bytes and worker cleanup.
