# Ordered streams and bounded work

Start with a sequential measurement. Use a thread pool for independent
blocking operations when the added concurrency helps. In an asynchronous
API, bound producers as well as workers and propagate cancellation through
`finally` blocks. Account for serialization and startup before choosing
processes.

## Bound the backlog

Measure inputs pulled minus results delivered. A slow first call can hold
up every later result even when workers are free. The backlog limit counts
items. Measure retained bytes separately with representative payloads.

Python 3.14 added `buffersize` to `Executor.map`. Without it, the executor
may consume the entire input eagerly. For Python 3.11–3.14 the
[ordered window example](../scripts/ordered_window.py) uses a private
pool and bounds the backlog independently of its worker count. Run this
from the skill's `scripts` directory.

```python
from ordered_window import ordered_window

with ordered_window(int, iter(["4", "4", "0"]), workers=2, window=2) as values:
    assert list(values) == [4, 4, 0]
```

Consume the stream inside the context. Worker errors surface in input
order. A source error while filling the window aborts immediately.
A plain `break` leaves the stream open. Call `values.close()` if you
stop consuming but stay in the context. After failure or closure the
example cancels queued calls where possible. Context exit waits for
started work. Give each blocking operation a finite deadline.

## Test cancellation and lifetime

- Use events to hold one worker, queue another call and close the stream.
  Check cancellation before releasing the worker. A cancelled future can
  retain its queued arguments. The example uses
  `shutdown(wait=False, cancel_futures=True)` on its own pool to drain
  that queue, then waits at context exit. Leave a caller's shared pool
  running and account for queued inputs or pass small identifiers.
- Keep the source alive until started calls finish. Prefetch can exhaust
  a generator and close its file while workers still use views into it.
  Own the file outside the worker context or submit independent copies.
- A [suspended generator](https://docs.python.org/3.14/reference/expressions.html#yield-expressions)
  preserves local variables. Drop the producer's input reference after
  submission. While the consumer pauses, check what the source, running
  calls and results still retain.
- Keep an exception and its [traceback](https://docs.python.org/3.14/reference/compound_stmts.html#except-clause)
  for reporting. Use weak references to check that unrelated queued payloads
  and a bound method's client can be collected after shutdown. Release the
  queue, iterator reference and worker callable on exit. Leave a caller-owned
  iterator open. The failing call's own arguments may remain in its frames.

Cancellation cannot undo side effects or stop a running thread. Abandoned
results can hide later errors. If each outcome must be reconciled, record
it independently of whether a consumer continues reading.
