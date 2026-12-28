---
name: python-ordered-work
description: Use for Python sequence transformations where duplicates, input order, one-shot iterators or bounded concurrency affect correctness. Covers itertools.groupby, stable sorting, shared state and stream lifetime.
compatibility: Reason from the supplied contract alone or inspect Python callers. The optional checks use only the standard library. Run tests only with permission.
license: MIT
metadata:
  source: ECC v1.10.0
  source-commit: b7c7cfa2a057f08eb872aadae49d89f521480114
  revision-status: experimental-unbenchmarked
---

# Python transformations

## Work from supplied text (`reason-from-spec`)

When the request gives a signature and examples, identify what one output
represents. Trace a small input by hand. Change one value or its position
and predict which outputs must change and which must stay fixed. Compare
that prediction with your implementation, including its return type.
Use the stated rule to settle ambiguities. If two interpretations still
fit and lead to different answers, ask for the deciding case when possible.
Return the requested format. A manual trace cannot establish that tests ran.

## Trace the contract (`trace-transformation`)

Trace a caller and the closest test before editing. Pick the smallest
input that distinguishes plausible interpretations. For
`[a, a, b, a]`, one result per occurrence gives four results, consecutive
runs give three and global groups give two. Check what happens to order,
multiplicity and the input itself. Follow the stated rule even if the
examples never distinguish these cases.

- **Identity.** Equal values can occupy different positions. A set or a dictionary keyed by value requires hashable keys and can lose occurrences. For tied sort keys, check which occurrence should come first.
- **Grouping.** `itertools.groupby` combines consecutive matches. Each group shares the source iterator. Consume it before advancing the outer loop, or copy it if the group must survive. Sorting first can change the intended order.
- **Consumption.** If the caller may pass an iterator, trace it once. A preliminary check can exhaust it. Materialize only with an acceptable size bound. Identify who closes it after early exit.
- **Ownership.** If results must be independent, mutate one and inspect the others and the input. A frozen dataclass can share mutable members. Use `field(default_factory=list)` for a fresh list per instance.
- **Failure.** Decide whether a failed item stops processing, occupies an output position or must prevent any output. Validate before publishing if partial work would violate the contract.

For inspection alone, report the first divergence with its input and expected output.

## Design a discriminating check (`test-transformation`)

Derive an expected result by hand or with a simple independent implementation.
Check an empty input, a single item, and a change to one boundary or repeated
value where the contract permits them. Preserve the exact type and shape.
Avoid extending the contract to unsupported inputs.

Choose one rule the result must satisfy and one plausible mistake that
would slip past it. For run lengths, expanding the output should restore
the input. Returning a run of length one for every item also passes that
check. Require positive lengths and distinct neighboring runs as well.
See [a complete check](examples/run_lengths.py). Stop after writing tests
unless you can execute them.

## Verify the change (`verify-transformation`)

Run the relevant existing tests and compare the edge cases with the
independent expectations. Report the first failing input and what differed.
Clearly separate a hand trace from executed checks.

For concurrent work or early stream exit, read
[ordering, backpressure and cleanup](references/ordered-streams.md).
Measure how many items the producer can pull while the first result is blocked.
