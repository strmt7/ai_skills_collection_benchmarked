---
name: python-ordered-work
description: Use for Python transformations where duplicates, input order, one-shot iterators or bounded concurrency affect correctness.
license: MIT
metadata:
  source: ECC v1.10.0
  source-commit: b7c7cfa2a057f08eb872aadae49d89f521480114
  revision-status: experimental-unbenchmarked
---

# Python transformations

Read the caller and one representative test. Identify what one output
represents, whether input order matters and who owns mutable values.

- **One result per occurrence.** Try equal values at different positions.
  A dictionary keyed by value collapses repeats and requires hashable keys.
  If grouping is intentional, check the order within each group.
- **Single pass.** Try a generator. A validation pass can exhaust it before
  processing begins. Validate as you go unless partial work is forbidden.
  If replay requires materializing, check the size bound first. Specify
  who closes the source on early exit.
- **Mutation and failure.** Check the input after the call. If results own
  their state, mutate one and inspect another. Use `field(default_factory=list)`
  for per-instance lists. Frozen dataclasses can still share mutable fields.
  Check whether a failed item stops the operation or occupies a position in
  the result.

Use the simplest implementation that preserves the contract. Check an empty
input and a case that separates the intended behavior from a plausible
mistake. Verify the exact return type as well as the values.

For concurrent work or early stream exit, read
[ordering, backpressure and cleanup](references/ordered-streams.md).
