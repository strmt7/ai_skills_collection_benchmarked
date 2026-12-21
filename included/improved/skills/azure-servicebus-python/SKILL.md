---
name: azure-servicebus-python
description: Build or debug Python Azure Service Bus queue and subscription consumers with azure-servicebus. Use for duplicate effects, lock loss, message settlement, dead-letter inspection and controlled replay. Excludes Event Hubs streams, Storage Queues and broker provisioning.
license: MIT
---

# Process Azure Service Bus messages in Python

Trace one delivery from the producer's business operation ID through its
durable effect and final broker action. Identify the queue or topic and
subscription, session policy, lock duration, delivery limit, and sync or
async SDK. Confirm whether the goal is inspection, processing or replay
before touching a queue.

## Choose a receive path

- For inspection, read the runtime counter or use `peek_messages`. A peek
  neither locks nor removes messages. A sample is not a backlog count.
- For processing, use `PEEK_LOCK`. Start with one delivery and no prefetch.
  Budget for processing, local queueing and settlement before increasing
  concurrency. Bound lock renewal for slow work. Session-enabled entities
  require a session receiver and renewal of the session lock.
- `RECEIVE_AND_DELETE` removes messages on receipt. Use only if loss is
  acceptable. Never attempt to settle a peeked or already removed message.

## Decide once per locked delivery

Keep handler errors separate from settlement errors. Give one component
exclusive responsibility for settlement.

| Handler result | Receiver action |
| --- | --- |
| Effect committed or identical operation already committed | Complete |
| Known transient failure before any effect | Abandon under a bounded retry policy |
| Invalid payload with an approved rejection policy | Dead-letter with a stable reason |
| Unknown outcome, cancellation or unexpected exception | Propagate and reconcile by business ID |

A completion timeout can follow a successful write. Never respond by
abandoning or dead-lettering the same delivery. On redelivery, check the
operation ID **and** the intended effect. Reusing an ID for different work
is a conflict. Use one representation across retries. A binary key and
its decoded text can create separate records for the same operation.
Broker duplicate detection has a finite window. Before completing a delivery,
verify the expected write took effect. A statement can report a changed
row even when a trigger reverses the effect. In the same transaction, check
the stored operation ID and item together with the expected change in the
total. Roll back on a mismatch and leave the delivery unsettled.

Use [delivery.py](examples/delivery.py) for the decision boundary and a
file-backed replay exercise. [queue_ops.py](examples/queue_ops.py) shows
async queue and dead-letter reads. For topics, send to a topic and consume
a named subscription. Scope deduplication to the intended subscriber.

## Verify recovery

Follow the [setup and replay guide](references/recovery.md). Run
`python -B examples/check_offline.py` from this package directory. Check
that a failed completion followed by redelivery produces one effect, an
idle receive closes cleanly and inspection leaves messages untouched.
Report SDK version, checks run, unresolved deliveries and any live behavior
that remains unverified.
