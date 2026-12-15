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
