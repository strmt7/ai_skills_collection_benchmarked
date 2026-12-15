---
name: python-ordered-work
description: Use when designing Python data transformations, reviewing generators or introducing concurrency. Preserve duplicates, bound outstanding work and make failure and cleanup explicit.
license: MIT
metadata:
  source: ECC v1.10.0
  source-commit: b7c7cfa2a057f08eb872aadae49d89f521480114
  revision-status: experimental-unbenchmarked
---

# Python transformations and bounded work

Read the repository instructions and `docs/agent-tools.md`. Apply Caveman for
every task, CocoIndex Code before broad navigation, and Crawl4AI for web
research. Keep the required execution evidence.

## Define what must survive the transformation

Start with two equal inputs and one that fails. Decide whether the caller needs
one result per occurrence, input order, a partial result or an exception.
A dictionary keyed by input collapses repeats and requires hashable keys.
Use a sequence or yield indexed outcomes when positions matter. Keep error
values visible in the return type if partial success is part of the API.

Use separate per-instance containers, such as a dataclass field with
`field(default_factory=list)`. Test two instances by mutating just one.
A frozen record can still contain shared mutable objects. Prefer explicit
ownership to copying an entire object graph.

## Choose the simplest execution model

- Start with a loop. Use a generator for a single pass and materialize only
  if the consumer needs replay or random access. Document who closes the
  source when a consumer stops early.
- For independent blocking calls, measure sequential latency first. Limit
  workers against connection and service capacity. Bound outstanding results
  separately. A slow first result can delay all later ordered output.
- Python 3.14 adds `buffersize` to `Executor.map`. Without it, inputs can be
  collected eagerly. For Python 3.11–3.14 the
  [ordered window example](scripts/ordered_window.py) bounds the number
  submitted but not yet yielded. It cannot bound the byte size of a result.
- Stay asynchronous in an existing async API. Bound producers as well as
  workers. Propagate cancellation and close owned resources in `finally`.
  Measure serialization and startup before moving CPU work to processes.

From this skill's `scripts` directory, try a one-shot input with repeats.

```python
from ordered_window import ordered_window

with ordered_window(int, iter(["4", "4", "0"]), workers=2, window=2) as values:
    assert list(values) == [4, 4, 0]
```

Consume results inside the context. A worker error propagates when its
position is reached. A source error while filling the window aborts immediately.
Exit cancels queued calls where possible and waits for started calls.
Give each blocking operation a finite deadline. Already started side effects
can survive failure, and abandoned results can hide later errors. Use a
different design when every outcome must be reconciled.

## Check the tradeoff

Test empty input, repeats, out-of-order completion, a producer failure,
a worker failure and early exit. Count input pulls before the first result.
Compare elapsed time, memory and output equality under the same workload
before keeping the added concurrency.
