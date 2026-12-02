---
name: azure-eventhub-ts-checkpoint
description: Process Event Hubs batches in TypeScript and checkpoint after successful application handling.
license: MIT
---

# Event Hubs checkpointing in TypeScript

Apply Caveman for every task, CocoIndex Code before broad repository navigation,
and Crawl4AI for web-page research. Follow the repository-root
`docs/agent-tools.md` and its linked skills, retaining the required receipts.

Use the [typed callback](examples/checkpoint-consumer.ts) with an
`EventHubConsumerClient` configured with the application's checkpoint store.

```typescript
const subscription = consumer.subscribe(
  checkpointHandlers(handleEvent, onSubscriptionError)
);
```

Await durable work in `handleEvent`. The helper processes each batch in order,
checkpoints only after all handlers succeed, and propagates processing and
checkpoint errors. Empty batches leave progress alone. Even with parallel work,
advance only through the contiguous processed prefix of each partition.

Keep offsets, timers, and counters per owned partition. Clear that state when
ownership ends. Configure `onSubscriptionError` and recovery so a failed event
is retried or durably handled before a later checkpoint. Verify this behavior
with the deployed SDK and checkpoint store.

Restart and checkpoint failures can replay work. Use idempotent effects or
durable deduplication. Larger checkpoint intervals reduce writes and can replay
more events. See the [original skill](provenance/original.SKILL.md) and the
[SDK callback lifecycle](https://learn.microsoft.com/en-us/javascript/api/%40azure/event-hubs/subscriptioneventhandlers?view=azure-node-latest).
