---
name: azure-eventgrid-python
description: Publish Python CloudEvents to Azure Event Grid custom topics or namespace topics. Diagnose CloudEvent imports, namespace routing and duplicate deliveries. Excludes Event Hubs streaming and subscription administration.
license: MIT
---

# Publish a Python Event Grid batch

Check the installed SDK and destination before constructing a client. Use the
application's configured endpoint and credential. The original guide is
preserved in `provenance/`. Agent effectiveness remains unmeasured.

## Choose the publishing path

With `azure-eventgrid==4.22.1` and `azure-core==1.41.0`, import `CloudEvent`
from `azure.core.messaging` and `EventGridPublisherClient` from `azure.eventgrid`.

- For a custom topic, use its configured publishing URL including the events
  path. Verify that the topic accepts the CloudEvents schema. If the deployed
  contract uses Event Grid schema, use `azure.eventgrid.EventGridEvent` with
  the required subject, event type, data and data version in a separate batch.
- For a namespace, use its base endpoint and pass `namespace_topic` to the
  publisher constructor. Send CloudEvents. Passing the topic to `send` leaves
  the publisher configured for the wrong route.

Use a synchronous client with a synchronous credential. For asynchronous
code use the publisher from `azure.eventgrid.aio`, an async credential,
`async with` and `await client.send(events)`. Close owned clients and
credentials separately. An injected credential stays with its owner.

## Preserve identity across retries

See [publish.py](examples/publish.py) for a synchronous batch. Persist the
source, event ID, event type, occurrence time and JSON payload together with
the business change. Read one bounded batch from that outbox. Check the
serialized size against the destination's current limits before calling the
example. Keep the records stable while the publisher takes its snapshot.

## Check the JSON contract before sending

Use plain dictionaries with string keys, lists, UTF-8 text, finite numbers,
booleans and null. Convert application types such as timestamps to the
agreed wire format when writing the outbox. The example copies nested
containers and rejects a bad record before sending any part of the batch.

Check the actual request body on each route. In the pinned SDK, a nested map
with keys `1` and `"1"` lost a value on the custom topic route and produced
duplicate JSON names on the namespace route. A tuple became a string on one
route and an array on the other. When reading raw JSON, detect repeated
names during decoding. Once a dictionary has discarded a value, validation
cannot recover it.

## Reconcile a send

Acknowledge the batch in the outbox only after a successful return. A timeout
or crash can leave publication uncertain. Reconcile or retry with the original
source and ID. Never reuse that identity for a different event. Make downstream
processing idempotent on the pair. Publisher success cannot confirm a consumer
committed its work.

## Verify the request

In an isolated Python 3.11+ environment with the SDK versions above, run
`python -I -B -m unittest discover -s examples -p test_publish.py` from this
skill directory. The offline checks intercept HTTP requests and verify both
routes, event identity, invalid batches and rejection handling. They do not
exercise Azure permissions, service limits, delivery or async transport.
