---
name: azure-eventhub-python
description: Implement or debug Python Azure Event Hubs producers and consumers with azure-eventhub. Use for batch size errors, partition routing, Blob checkpoints, missing events after restart or duplicate processing. Excludes Kafka clients, Service Bus queues and resource provisioning.
license: MIT
---

# Send and resume Azure Event Hubs streams in Python

Identify the installed SDK, sync or async client, event format, ordering key
and recovery policy. Trace a single event through the producer, partition,
durable effect and checkpoint. Locate the first point where the observed
behavior differs from the intended one.

## Sending

- Leave routing unset for distribution. Use a partition key for related events
  or a specific ID for deliberate placement. Never supply both. Keep the route
  across every batch rollover. Preserve text IDs such as `"0"`. Validate
  configuration before reading input. Preserve order within a key and bound the
  number of open batches. Do not promise global ordering.
- Use `producer.create_batch()` and let `add` measure the encoded event.
  A `ValueError` on an empty batch needs investigation. Check properties,
  conflicting keys and encoded size. Never send an empty batch or keep
  retrying the same oversized event.
- [send_bodies](examples/send.py) handles a finite iterable of text or bytes
  with one route and a synchronous unbuffered producer without an error
  callback. It checks the next body fits alone before flushing. On failure,
  pending events can remain unsent and earlier sends may have succeeded.
  Reconcile by application event ID before retrying. For buffered clients,
  enqueue success alone cannot establish delivery.

## Receiving

- Match the client, partition context, checkpoint store and sink. A sync
  callback can return normally after dropping an unawaited checkpoint.
  Awaiting a sync checkpoint can fail after the store has already changed.
  Test the persisted partition, sequence number and offset after a restart.
  Callback completion alone cannot prove the checkpoint was saved.

- Choose a group per independent reader application. Share its durable store
  among cooperating instances. An existing partition checkpoint takes
  precedence. Without one, `"-1"` starts at the earliest retained event and
  `"@latest"` only sees new arrivals. A crash before the first checkpoint
  makes that choice matter again.
- [Bind a durable sink](examples/consume.py) that confirms success or a verified
  duplicate. Commit the effect and its deduplication record together. Use a
  stable business ID for duplicate publications. A partition and sequence
  number scoped to one stream identify a replay of the same stored event.
- Process each partition in order. Keep the batch membership and order fixed
  across awaits. Checkpoint only the contiguous completed prefix. Never mutate
  events in flight. Propagate failures and observe the client's error callback. Returning
  normally after logging a failure can let the next checkpoint skip it.
  For a persistent bad event, require an approved, durable quarantine record
  before advancing. On ownership loss discard stale partition state.
- Expect replay between the effect and the checkpoint. Tune checkpoint
  frequency to a measured replay budget. Checkpointing a batch reduces writes
  but can replay the completed part of a failed batch.

## Verify the change

Use the [setup and recovery guide](references/recovery.md) for imports,
client lifetime and failure drills. Run `python -B examples/check_offline.py`
from this directory with the SDK installed. Report the verified routing,
restart behavior and remaining unknowns separately. No live service or
coding-agent performance result is implied.
