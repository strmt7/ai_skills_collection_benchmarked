---
name: azure-queue-processing
description: Process Azure Queue Storage messages with the Python QueueClient. Diagnose stale pop receipts, visibility renewal, duplicate work and failed acknowledgements. Excludes Service Bus settlement.
license: MIT
---

# Complete one Azure Queue Storage message

Identify the queue, the business operation and what counts as durable success. A visibility timeout delays redelivery. It does not guarantee exclusive or exactly-once processing. A peek is for inspection and cannot substitute for receiving a message.

## Preserve the current receipt

In azure-storage-queue 12.18.2, `update_message` returns a new message. Keep the return value even if you changed only visibility. The original object retains the old pop receipt. Use the latest returned message for every subsequent update or delete.

[The synchronous handler](examples/process.py) accepts an already received message. Use it for bounded work that fits within one renewal. The callback must finish the durable write before returning `None` and raise on failure. The handler rejects other results, including booleans and coroutines, before deletion. It cannot detect a callback that starts background work and returns `None` too early.

Keep renewal and deletion in the handler. Before calling application code, check that the renewed message has an ID and a pop receipt. Save both values for deletion because the callback can modify the message object. If either value is missing, stop before doing the work.

Use positive whole seconds for both handlers. In a request recorded with
the pinned SDK, a visibility timeout of 0.5 became 0. Reject fractions and
booleans before renewal. Check the service limits and remaining lifetime
separately. For longer work, coordinate renewal and deletion so a late
renewal cannot invalidate the receipt.

## Use the async client consistently

Use [the asynchronous handler](examples/process_async.py) with
`azure.storage.queue.aio.QueueClient` and an async transport such as
`aiohttp`. Manage the client and any async credential with their own
`async with` blocks. Iterate over `client.receive_messages()` with
`async for`. Await `process_received(client, message, commit, visibility_seconds=60)`
for each received message.

The callback must await its durable work and return `None`. Do not launch
background work or swallow cancellation. A cancellation during the write
propagates without starting deletion. Cancellation during deletion can leave
the outcome unknown. Reconcile the business operation on redelivery.
Keep blocking SQLite work out of the event loop.

## Plan for redelivery

- Deduplicate using a stable business key and the application's durable state. An acknowledgement can fail after a successful write.
- If renewal fails, avoid starting new work under uncertain ownership. If processing fails, preserve the exception and leave the message unacknowledged. Bound retries and follow the application's poison-message policy.
- If a delete fails, reconcile completed work on the next delivery. Do not undo a successful business operation solely because the acknowledgement failed.

Test a changed receipt, a failed renewal, a raised exception, an unawaited callback, a failed delete and redelivery after success. Verify which receipt was sent without logging its value or message content.

## Make a local write safe to repeat

For a single inventory database, use [the SQLite callback](examples/restock.py)
with the synchronous handler. Initialize a new database once with `SCHEMA`
and insert the stock rows. Pass `functools.partial(commit_restock, database)`
as the callback, where `database` is a path to the existing file.

A delivery of `{"operation":"order-1","sku":"tea","quantity":3}` should
increase four units to seven. Record the business operation and update the
stock in the same transaction. If deletion fails, a repeat with a new
message ID and the same operation must still leave seven units. A different
operation for three more units should leave ten.

Use a unique operation ID within this database. The example compares the SKU
and quantity on replay. A reused ID with different details raises before
deletion. An unknown SKU rolls back the operation record so a corrected
inventory can accept the retry. Keep completed IDs for the entire replay
window. All workers must share the same durable state.

This transaction covers only the database write. For a remote side effect,
use an idempotency key at the destination or persist an outgoing event in the
same transaction and deduplicate its delivery at the receiver.
