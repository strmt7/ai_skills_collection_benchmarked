# Connect, inspect and recover

These examples use Python 3.11+ syntax. The offline exercises used Python
3.14.10, azure-servicebus 7.15.0 and aiohttp 3.14.5. Use the project's
isolated environment and dependency lock. In a new environment, run
`python -m pip install azure-servicebus aiohttp`. The async administration
client needs the HTTP transport even for the offline import. Add
`azure-identity` if using Azure Identity. Run `python -m pip check`.

## Connect a handler

From the `examples` directory, import the helpers below. Supply an existing
namespace hostname and queue. This single-delivery example assumes a
non-session queue. A service can keep its receiver open across deliveries
while preserving the same per-message settlement boundary.

```python
from azure.identity.aio import DefaultAzureCredential
from azure.servicebus.aio import ServiceBusClient
from azure.servicebus.aio.management import ServiceBusAdministrationClient

from queue_ops import dead_letter_count, receive_one, sample_reasons


async def process(namespace, queue, handle):
    async with DefaultAzureCredential() as credential:
        async with ServiceBusClient(namespace, credential) as client:
            return await receive_one(client, queue, handle)


async def inspect_backlog(namespace, queue):
    async with DefaultAzureCredential() as credential:
        async with ServiceBusAdministrationClient(namespace, credential) as admin:
            count = await dead_letter_count(admin, queue)
        async with ServiceBusClient(namespace, credential) as client:
            reasons = await sample_reasons(client, queue)
    return count, reasons
```

The two inspection reads can observe different instants. Preserve a missing
count as unknown. Use separate credentials if the application has distinct
management and data access. For synchronous code use `azure.servicebus`,
`azure.servicebus.management` and `azure.identity` with ordinary context
managers and calls.

## Make the effect replayable

The example sink counts one scanned item per operation. The producer must
assign a stable ID for the business operation. A redelivery of the same
operation must describe the same item. Use a persistent database file
dedicated to this example. For a shared service, enforce uniqueness in the
shared system that commits the effect.

```python
import asyncio
from functools import partial

from delivery import record_scan


async def count_item(message, *, database, decode):
    operation_id, item = decode(message)
    return await asyncio.to_thread(record_scan, database, operation_id, item)


def scan_handler(database, decode):
    return partial(count_item, database=database, decode=decode)
```

Pass a file path and a synchronous decoder for the application's schema.
Validate size and type before decoding. A received AMQP DATA body can be an
iterable of byte sections. Collect those sections under a byte limit. Handle
VALUE and SEQUENCE bodies according to the agreed schema. Passing a generator
as a new `ServiceBusMessage` body can raise `TypeError`.

Decode the operation ID and item to text once, according to the agreed
wire format. Preserve leading zeros and case. A decoder returning bytes
violates the local sink contract. Stop before writing or settling and fix
the decoder. Do not silently stringify bytes or classify an implementation
error as a bad delivery.

When upgrading an existing exercise database, inspect the storage classes
of the keys and items. A new input check cannot repair earlier mixed rows.
Reconcile the affected operation IDs and totals before resuming.
[Settlement and duplicate handling](https://learn.microsoft.com/en-us/azure/service-bus-messaging/message-transfers-locks-settlement)

Use an ordinary text path on persistent storage. The drill rejects SQLite
URIs, temporary databases and binary filenames. Reopen the file after the
first delivery and verify that replay returns `DUPLICATE` without changing
the total.

In the local drill, `BEGIN IMMEDIATE` reserves the SQLite writer before
reading the operation marker and count. A competing writer may have to
wait. Keep the transaction short and perform broker calls outside it.
A replay with a matching marker needs an existing positive integer total.
For a new scan, the sink checks the integer capacity before adding one.
Then it reads the marker and total again before committing. This catches
ignored writes, triggers that undo a change and missing deduplication
records. A failed check leaves the message unsettled.

Try a trigger that restores the prior quantity after an update. Verify
that the count stays unchanged and the new operation ID is absent. Remove
the trigger, retry and confirm one increment even after redelivery.

These checks cover the current operation. A positive aggregate cannot
prove every earlier scan contributed to it. Reconcile existing markers
and totals before resuming after suspected data loss. Cancelling
an await does not stop a running worker thread. Treat its outcome as unknown
until reconciled. The example database cannot make an external API call
atomic. For a remote effect, use an idempotency key at the destination or
commit a durable outbox entry and arrange deduplicated delivery.

## Retry and dead-letter recovery

1. Inspect the reason and original destination without completing the
   message. Record the operation ID and check the effect store. Exclude
   unresolved conflicts from automatic replay.
2. Correct the cause and authorize the target, transformation and retry
   budget. Preserve required session and routing properties. Replaying a
   topic can fan out to other subscriptions.
3. Persist the replay intent before removing the original. Use a stable
   transport ID across retries of that intent. When duplicate detection
   is enabled, reusing the original ID within its window can silently drop
   an intentional replay even when the send succeeds. Keep the business
   operation ID stable across transport IDs.
4. Reconcile uncertain sends and completions against durable records.
   Confirm the replacement or durable handoff before completing the
   original. A send and a complete are separate operations. Never empty a
   dead-letter queue just to inspect it.

The five-second receive wait in the example bounds idle waiting. Set a
separate end-to-end deadline for the application. Exercise cancellation,
lost locks, concurrent redelivery, dead-letter handling and shutdown on an
authorized disposable entity before deployment.

See Microsoft's [async receiver](https://learn.microsoft.com/en-us/python/api/azure-servicebus/azure.servicebus.aio.servicebusreceiver?view=azure-python),
[async administration](https://learn.microsoft.com/en-us/python/api/azure-servicebus/azure.servicebus.aio.management.servicebusadministrationclient?view=azure-python),
[duplicate detection](https://learn.microsoft.com/en-us/azure/service-bus-messaging/duplicate-detection)
and [dead-letter queues](https://learn.microsoft.com/en-us/azure/service-bus-messaging/service-bus-dead-letter-queues).
