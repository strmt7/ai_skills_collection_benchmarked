---
name: property-testing-current
description: Design property-based tests from a public contract or reproduce a failing example. Separate choosing an oracle from running and shrinking cases.
compatibility: Design needs a contract and nearby tests. Replay and shrinking require the project's test runner and property-testing library.
license: CC-BY-SA-4.0
metadata:
  source: trailofbits/skills
  source-commit: e8cc5baf9329ccb491bfa200e82eacbac83b1ead
  revision-status: experimental-unbenchmarked
---

# Property-based testing

For `design-properties`, use the project's library and a nearby test.
Give the input domain, independent expectation and a counterexample to
a plausible bug. For `replay-counterexample`, start with the recorded
example and check that it still fails for the same reason before shrinking.

Establish the public contract and invalid-input behavior. Keep the
requested scope and production API. When allowed to run tests, exercise
one known case before expanding the domain. Report shrinking and replay
only when observed.

## Choose a check that can fail for the right reason

Start with a plausible defect. Work out the expected result independently
from a rule, known vector or simpler model. Try the check on that defect
when practical. A reference can share the implementation's assumptions
or differ in normalization, arithmetic or valid inputs.

- A matching encoder and decoder can share the same bug. Check both
  directions against an independent vector. In network byte order the
  unsigned two-byte encoding of 258 is `01 02`. Zero cannot expose a swap.
- A constant function can be idempotent. Verify the content too.
- Sorted output can lose duplicates. Check ordering and multiplicities.
  If stability matters, distinguish equal-key records by their original
  positions and verify their relative order.

## Generate the cases that matter

Construct valid inputs directly. Use filtering sparingly and keep health
checks enabled. Treat unsatisfiable generation as failure. Test invalid
cases separately. Match numeric limits, Unicode rules, size, depth and
container types to the contract. Require a full regex match when the
whole input must match.

Combine independent draws with deliberate ties, overlapping ranges,
shared prefixes and repeated operations. Check which combinations ran
before increasing the [search budget](references/controls.md#bounded-search).

Start fresh for each example. With pytest, a function-scoped fixture can
span multiple generated examples. Snapshot contract-relevant values
before calling code that may mutate them. A shallow copy can still share
nested objects. Preserve intended aliases within the input and retain
earlier results when checking snapshot guarantees.

For [stateful operations](references/controls.md#stateful-operations),
predict acceptance from the model before each call. Check the result or
error and observable state immediately. Reach a boundary, attempt the
rejected operation and continue. A later write can hide a bad rejection.

## Diagnose and replay

1. Trace the failing example through helpers and fixtures. Shrink while
   preserving the same failure and preconditions. Replay from fresh state.
   For suite-only failures, isolate preceding operations and shared state.
2. Check the generator, units, expectation and implementation against the
   contract. If ambiguous, show the smallest distinguishing example.
   Never narrow the domain to hide a failure.
3. Report the minimized input and failing assertion. Change the code or
   save a regression test only with the corresponding permission. After
   edits, rerun the example and full test file.
   When replacing tests, [compare fault identities](references/controls.md#compare-two-test-revisions)
   on identical inputs and builds. Retain a witness for each lost check.
4. Record versions, executed domain, budget, exclusions, flaky results
   and remaining uncertainty. Separate example stores between runs.
   A seed sets no example count. Replay can run zero examples. Bound
   total runtime independently of per-example deadlines. See
   [fixture and replay controls](references/controls.md#fixture-lifetime-and-replay).
