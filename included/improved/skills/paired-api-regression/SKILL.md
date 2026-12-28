---
name: paired-api-regression
description: Test a feature served by multiple routes, backends, adapters or feature flags. Use when two implementations should agree on a public contract or one path appears to bypass a dependency.
license: MIT
metadata:
  source: ECC v1.10.0
  source-commit: b7c7cfa2a057f08eb872aadae49d89f521480114
  revision-status: experimental-unbenchmarked
---

# Test a feature with multiple implementations

Use the [procedure list](references/actions.json) to choose steps within
your permissions. A single implementation usually needs a simpler test.

## Map the contract

With `trace-dispatch`, follow the public entry point to each implementation.
Inspect the caller, selection rule and existing assertions. Record the input,
the boundary you can observe, the expected result and intentional differences
per path. Use a published contract or a separately checked fixture. Two
implementations can agree on the same error. Stop at a proposed check if
you cannot write or run tests.

## Make the paths distinguishable

With `test-dispatch`, supply a small regression test through that entry point.

1. Choose a populated case with recognizable values in two partitions.
   Include zero or null when their meanings differ from absence. Require
   exact expected rows. Test a genuine empty response separately.
2. Hold the request fixed and switch paths. Check the dependency arguments
   and call count, including zero where it must stay unused. Then change
   only the dependency's reply. Require the dependent path to reflect it.
   A call can occur even if its answer is discarded.
3. Check status and the public projection, including forbidden fields. For
   extensible schemas check only guaranteed fields and explicit exclusions.
   Preserve duplicates and ignore order only if the contract allows it.
4. Force a dependency failure. Verify the promised error or fallback.
   For writes, check for partial state in a disposable store with cleanup
   registered before mutation. Keep live services out of unit tests.

Report unexecuted tests as drafts. Do not invent a fallback for an
unsupported mode. Check what the public contract requires.

## Demonstrate the difference

With `verify-dispatch`, run the existing named cases and check which ran.
Record observed calls and outcomes per path. Stop here unless you also
have an authorized mutation runner.

With `challenge-dispatch`, use that runner on an isolated copy. Deliberately
misroute a request or drop a required field. Confirm the intended assertion
fails, restore the copy and repeat. Keep the original workspace unchanged.

The [Node.js 24 example](examples/paired.test.mjs) runs with
`node --test examples/paired.test.mjs` from this guide's directory.
It verifies an in-memory selector, including a changed reply. Replace the
selector with the project's actual public boundary. The example alone
cannot establish deployed routing, persistence or permissions.
