---
name: python-ordered-work
description: Use for Python data transformations, generators and ordered concurrency. Preserve duplicates. Bound input pulls minus delivered results separately from worker count. Test early exit and failures.
license: MIT
metadata:
  source: ECC v1.10.0
  source-commit: b7c7cfa2a057f08eb872aadae49d89f521480114
  revision-status: experimental-unbenchmarked
---

# Python transformations and bounded work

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

If inputs are large, check what stays alive while the consumer pauses.
A [suspended generator](https://docs.python.org/3.14/reference/expressions.html#yield-expressions)
keeps its local variables. Drop the producer's reference after submission.
A source iterator, running call or result can still hold the input, so
measure memory with representative payloads as well as counting tasks.

Also test the failure path while keeping the exception for reporting.
A [traceback](https://docs.python.org/3.14/reference/compound_stmts.html#except-clause)
can keep frame locals alive. In an ordered pipeline a failed first call can
therefore retain every later result in the window. Release the queue and
the iterator reference on exit, without closing a caller-owned source.
Use weak references to check that unrelated payloads can be collected
after shutdown while the original error and traceback are still available.
Drop the worker callable too. A bound method can otherwise retain its client
through a saved producer traceback. The failing call's own arguments may
remain reachable through its frames.

Check cancellation while a worker is still busy. Hold one call at a
barrier, queue an input behind it and close the stream. A cancelled future
can leave its input in the executor queue until a worker becomes free.
The example owns its pool, so it requests shutdown with
`wait=False, cancel_futures=True` when abandoning pending work. It waits
for started calls at context exit. Never shut down a caller's shared pool
to discard one stream. For a shared pool, budget for queued arguments or
submit small identifiers and load large inputs inside the worker.

Consume results inside the context. A worker error propagates when its
position is reached. A source error while filling the window aborts immediately.
If you catch either error inside the context, queued calls are already
cancelled where possible. A plain `break` leaves the stream open. Call
`values.close()` if you stop consuming but stay inside the context.
Context exit closes the stream and waits for started calls. Cancellation
cannot undo side effects or stop a running thread. Test with one blocked
worker and a queued call, checking cancellation before releasing the worker.
On early exit, keep the input iterator alive until those calls finish.
If a generator yields views into a file or connection, it can also close
the resource on exhaustion during prefetch. Own that resource outside
the entire worker context or submit independent copies of the data.
Test cancellation with one running call and one queued call. Use events
to coordinate them so the result does not depend on scheduler timing.
Give each blocking operation a finite deadline. Already started side effects
can survive failure, and abandoned results can hide later errors. Use a
different design when every outcome must be reconciled.

## Check a strict read-ahead limit

A worker limit caps running calls. It does not cap queued inputs or completed
results waiting behind a slow first call. For a one-to-one transformation,
count successful input pulls **inside the source**, before each yield.
Count deliveries when the caller receives a result. Check the difference
at every pull. Checking only after each delivery can miss a transient extra
read. Count bytes separately when input sizes vary.

When the source advances a cursor or acknowledges a message, specify how far
it may advance even if the caller stops after one result. Exercise that case
with more inputs than the limit. On CPython 3.14.10, thread-pool map with
`buffersize=2` pulled a third item before delivering the first. Treat this
as an observation about that runtime. Verify the behavior where you deploy.
Use an explicit window when an extra read would violate the contract.

## Check the tradeoff

Test empty input, repeats, out-of-order completion, a producer failure,
a worker failure and early exit. Count input pulls before the first result.
Compare elapsed time, memory and output equality under the same workload
before keeping the added concurrency.
