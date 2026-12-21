---
name: property-testing-current
description: Design or debug property-based tests with generated inputs. Use for invariants, round trips, stateful models, shrinking counterexamples and checking whether an oracle detects incorrect results. Keep the project's library and runner.
license: CC-BY-SA-4.0
metadata:
  source: trailofbits/skills
  revision-status: experimental-unbenchmarked
---

# Properties that distinguish correct behavior

Start with the public contract and a nearby working test. State the valid
domain and expected behavior for invalid inputs separately. Choose a property
from an external rule, a known answer or a simpler independent model. Keep
regression examples and exact format vectors alongside generated cases.

## If a test already fails

1. Reproduce the same failing case in isolation. Follow the reported test
   through helpers and fixtures to the first incorrect value. Check the
   actual inputs, units, result shape and side effects. An identical assertion
   elsewhere may belong to a passing case.
2. Shrink the input or operation sequence while preserving the original
   failure and its preconditions. Replay it from fresh state. If it fails
   only in a suite, isolate the preceding operations or shared state.
3. Derive the expected result independently. If the implementation violates
   the contract, keep the failing example and fix the implementation when
   in scope. If the generator, fixture or expectation is wrong, correct that
   cause. Never copy the observed value into the expectation to make it pass.
   If the contract is ambiguous, show the competing interpretations and the
   smallest example that distinguishes them.
4. Rerun the example and the complete test file. Compare the cases that
   actually ran, including earlier passes. Check that the revised assertions
   still reject a known wrong outcome. When replacing a test, replay the
   same inputs against the correct implementation and the same seeded
   defects before and after the edit. Compare [which defects each version
   detects](references/controls.md#compare-two-test-revisions). Equal totals
   can hide a lost regression case. Keep a witness for each distinct failure.

## Establish a useful property

For new tests, collect and run one complete known case before expanding the
domain. Verify the installed API and argument types. Avoid adding dependencies,
inverse APIs or production changes solely to fit a template.

Ask which plausible defect each assertion rejects. Try a representative
incorrect result or controlled mutation when useful. A simple independent
expression can resemble the implementation. Comparing a result to itself
proves nothing. Check whether a reference shares the same algorithm or
differs in overflow, normalization or supported inputs.

- Round trips can hide a shared error in serialization and parsing. For
  a two-byte unsigned integer in network byte order, 258 must encode as
  `01 02`. A little-endian encoder and decoder agree on every value but
  emit `02 01` here. Check both directions against an independent vector.
  Examples like 0 and 65535 have identical bytes in either order. Include
  values with different bytes as well as range boundaries.
- Constant output can be idempotent. Check content or semantics too.
- Sorting needs both ordering and preservation of each value's multiplicity.

## Generate the relevant domain

Construct valid inputs directly. Reserve filtering for constraints difficult
to express by construction. Generate invalid cases separately. Keep health
checks enabled and report exhausted or unsatisfiable generation as failure.
Never narrow the domain to exclude a real defect.

Match numeric bounds, Unicode and surrogate rules, collection types, duplicate
semantics and size or depth limits to the contract. Use full-match generation
when a regex must match the entire value. Include boundary cases.

Draw related values deliberately to exercise ties, shared prefixes, overlap
and repeated operations. Keep independent draws too. Check which combinations
ran before raising the budget. See the [bounded search example](references/controls.md#bounded-search).

For stateful tests, start fresh per sequence. Decide whether an operation
should succeed from the model's state **before** calling it. Compare the
return value or error and observable state after every step. A later write
can hide a bad rejection. Keep a short sequence that reaches the boundary,
tries the rejected operation and continues. See the [bounded queue
example](references/controls.md#stateful-operations).

Snapshot inputs before in-place operations. Retain earlier results when
checking snapshot guarantees. Isolate network, filesystem and database
effects in owned fixtures.

Check whether the expected value can change when the implementation runs.
A shallow copy of a record can still share nested lists. For a rejected
reservation, save the ordered hold amounts as immutable numbers before
calling the operation. Read them again afterward. This catches an incorrect
append even if the operation returns the expected rejection. Include every
field covered by the preservation guarantee. Keep aliases inside the input
when sharing is part of the behavior under test.

With Hypothesis and pytest a function-scoped fixture is shared by the generated
examples of one test. Create mutable state inside each example or state machine
and keep fixture-lifetime health checks enabled.

## Reproduce and report

Choose example counts, sequence lengths and external resource bounds for the
workload. A seed controls generation. It cannot request more examples. Removing
an example deadline leaves process-level timeouts as a separate responsibility.

Save minimized examples as explicit regressions. Keep replay data with the
original test, runtime and library versions. Use independent example stores
for comparisons. A replay-only run without matching cases exercises zero
generated examples. Control randomness, clocks and shared state.

Report the executed domain, budget, versions, failures, exclusions and
unexecuted work. Investigate flaky outcomes on supported platforms. If
execution is unavailable, state what needs verification. Limit conclusions
to observed behavior. See [qualified controls and replay guidance](references/controls.md).
