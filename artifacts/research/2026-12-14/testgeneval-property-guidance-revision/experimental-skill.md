---
name: property-testing-current
description: Design, review, or debug property-based tests for parsers, codecs, normalization, numeric algorithms, collections, or controlled stateful workflows. Use when generated inputs and independent behavioral contracts can expose meaningful defects; preserve the project's existing library and runner.
license: CC-BY-SA-4.0
metadata:
  source: trailofbits/skills
  revision-status: experimental-unbenchmarked
---

# Property-based tests

Read the contract and nearby tests. Decide whether generated cases can reveal a
defect missed by ordinary regressions. Use a focused example when it captures
the requested behavior. Add generation when variation or interaction matters.

- Pick a plausible defect and an observable result. Derive the oracle from a
  specification, a simple independent model, or known expected values. Check
  that it rejects a representative wrong outcome before expanding the sample.
- Strengthen weak checks with a discriminator. Use known encodings alongside
  roundtrips, content preservation alongside idempotence, and duplicate counts
  alongside collection equality.
- Generate through public interfaces. Construct valid cases directly using
  supported types, ranges and limits. Exercise errors in a separate invalid
  domain. Include exact boundaries and known regressions. Treat exhausted
  generation as an incomplete test.
- For sequences, start the implementation and model afresh per example.
  Compare return values and observable state after each operation. Check
  previous state when the contract requires rejected operations to preserve it.

Finish a small, runnable test before adding scope. Match the repository's test
style and reuse its runner. When execution is available, run the focused test,
read the result, and complete the required verification within the task's
budget. Resolve invocation failures before changing assertions. Collect running
results before starting overlapping checks. Without execution access, deliver
the test with its verification status.

Retain minimized failing inputs or sequences as regression cases. Record the
library version and replay settings. Assert observable outcomes and structured
result fields. Use diagnostic text when the message itself is the contract.
Isolate replay state and confirm that replay exercised a case. In Hypothesis,
allocate mutable state inside each example and preserve the fixture health check.

Report what ran, the verified domain and sample budget, and any failures or
unexecuted checks. See [Independent controls and replay](references/controls.md)
for worked cases and library-specific guidance.
