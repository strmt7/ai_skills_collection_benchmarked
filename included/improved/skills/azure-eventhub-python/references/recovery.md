# Connect a sink and test recovery

Use a project environment and its dependency lock. These examples use
Python 3.11+ syntax. The offline checks used Python 3.14.10, azure-eventhub
5.15.1, azure-identity 1.27.1 and Blob extensions 1.2.0. Choose one stack.
Install only missing dependencies in the project environment.

| Client | Install with `python -m pip install` | BlobCheckpointStore module |
| --- | --- | --- |
| Sync | `azure-eventhub azure-identity azure-eventhub-checkpointstoreblob` | `azure.eventhub.extensions.checkpointstoreblob` |
| Async | `azure-eventhub azure-identity azure-eventhub-checkpointstoreblob-aio aiohttp` | `azure.eventhub.extensions.checkpointstoreblobaio` |

Run `python -m pip check`. The async extension has a separate import path.
Use the matching `DefaultAzureCredential` from `azure.identity` or
`azure.identity.aio` if appropriate for the application. The caller owns
the credential and closes it after clients and stores. Supply the namespace
hostname, hub, group, full Blob account URL and existing container from
application configuration.

Run the following examples from the package directory. Pass a sink function
that takes the partition context and event and returns exactly `True` only
after durable completion. Raise on failure. Pass an error observer accepting
a possibly absent partition context and the exception. Both functions must
be async for the second example. Signal a supervisor on unrecoverable errors.
A callback exception can close an individual partition consumer without
ending the entire receive operation.

## Verify the checkpoint boundary

The event example uses the synchronous `PartitionContext`. The batch
example requires the `async def update_checkpoint` method on the async
SDK context. These examples reject the opposite context before calling
the sink. The synchronous example also rejects an awaitable returned by
a wrapper. An operation that already started can still have side effects.
Reconcile the stored position and the durable effect before retrying.

Supply a checkpoint store explicitly. In the tested SDK, a context
without a store can log a warning and return without saving anything.
Verify the record in the intended store using the namespace, hub, group
and partition. Compare the offset as text and the sequence number as an
integer. The offline checks use SDK contexts and simulated stores. Use a
fresh client and the same store for a live restart drill.

## One checkpoint per event

```python
from functools import partial

from azure.eventhub import EventHubConsumerClient
from azure.eventhub.extensions.checkpointstoreblob import BlobCheckpointStore
from examples.consume import on_event


def receive(namespace, hub, group, url, container, credential, commit, observe):
    with BlobCheckpointStore(url, container, credential=credential) as store:
        with EventHubConsumerClient(namespace, hub, group, credential, checkpoint_store=store) as client:
            client.receive(
                on_event=partial(on_event, commit=commit),
                starting_position="-1",
                on_error=observe,
            )
```

## One checkpoint per completed batch

```python
from functools import partial

from azure.eventhub.aio import EventHubConsumerClient
from azure.eventhub.extensions.checkpointstoreblobaio import BlobCheckpointStore
from examples.consume import on_event_batch


async def receive_batches(namespace, hub, group, url, container, credential, commit, observe):
    async with BlobCheckpointStore(url, container, credential=credential) as store:
        async with EventHubConsumerClient(namespace, hub, group, credential, checkpoint_store=store) as client:
            await client.receive_batch(
                on_event_batch=partial(on_event_batch, commit=commit),
                max_batch_size=50,
                max_wait_time=5,
                starting_position="-1",
                on_error=observe,
            )
```

Both receive calls are long-running. A receive wait limit can deliver an
empty callback. It does not bound the lifetime of the client. Arrange an
external deadline and orderly close for a finite run. Await shutdown and
check for unfinished work. Never raise `StopIteration` from a coroutine
to enforce a delivery limit.

## Trace a failed batch

The callback takes a shallow snapshot of the batch before the first sink
write. Reuse of the input list during a write cannot move the checkpoint
past an unprocessed event. The snapshot holds references to the original
events, so keep their contents unchanged. Bound the batch size and serialize
callbacks for each partition. A snapshot cannot order overlapping callbacks.

Suppose the last stored position is 40. A batch contains 41, 42 and 43.
Event 41 commits. Event 42 times out with an unknown outcome. Stop before
43 and leave the checkpoint at 40. On replay, confirm the stored effect for
41, reconcile 42 by business ID and expected effect, then process 43.
Only now may this batch advance to 43. If the checkpoint write itself times
out, inspect the stored position and tolerate replay of the entire batch.

Do not infer a gap from sequence numbers alone. The key question is whether
a delivered event is still unresolved. Keep that decision local to its
partition and ownership interval. [Checkpoint guidance](https://learn.microsoft.com/en-us/azure/event-hubs/event-processor-balance-partition-load)

## Recovery drill

Use a disposable stream, group and store only with authorization. Record
partition, sequence number, durable outcome and last checkpoint for each
test event. Avoid logging payloads.

1. Inject failure before the first effect. Restart with an empty store.
   Confirm that the retained event is offered again with `"-1"`.
2. Commit one effect and interrupt the checkpoint. Replay the event and
   verify one durable effect after deduplication.
3. Reject the middle of a batch. Verify the checkpoint remains before the
   batch and that retry processes its tail only after resolving the failure.
4. Move partition ownership during processing. Verify the old owner makes
   no late checkpoint and the new owner resumes from persisted progress.
5. Stop an idle receiver and confirm the process exits. Report replay count,
   lag per partition, duplicate effects and any unconfirmed sends.

See the SDK references for [receiving](https://learn.microsoft.com/en-us/python/api/azure-eventhub/azure.eventhub.eventhubconsumerclient?view=azure-python),
[sending](https://learn.microsoft.com/en-us/python/api/azure-eventhub/azure.eventhub.eventhubproducerclient?view=azure-python)
and [encoded batch limits](https://learn.microsoft.com/en-us/python/api/azure-eventhub/azure.eventhub.eventdatabatch?view=azure-python).
