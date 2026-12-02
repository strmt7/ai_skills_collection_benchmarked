import assert from "node:assert/strict";
import { test } from "node:test";
import type { ReceivedEventData, SubscriptionEventHandlers } from "@azure/event-hubs";
import { getEventPositionFilter } from "./node_modules/@azure/event-hubs/dist/commonjs/eventPosition.js";
import { InMemoryCheckpointStore } from "./node_modules/@azure/event-hubs/dist/commonjs/inMemoryCheckpointStore.js";
import { PartitionProcessor } from "./node_modules/@azure/event-hubs/dist/commonjs/partitionProcessor.js";
import { checkpointHandlers } from "./checkpoint-consumer.js";
import { checkpointEvenWithFailures, checkpointOnTimer, checkpointOnlyOnSuccess } from "./references.js";

const scope = {
  fullyQualifiedNamespace: "fixture.invalid",
  eventHubName: "events",
  consumerGroup: "controls",
};
const ownerId = "offline-control";
const batch = [event(10), event(20), event(30)];

function event(sequenceNumber: number): ReceivedEventData {
  return {
    body: sequenceNumber,
    enqueuedTimeUtc: new Date(0),
    partitionKey: null,
    offset: String(sequenceNumber * 10),
    sequenceNumber,
    getRawAmqpMessage() {
      throw new Error("This control has no AMQP message");
    },
  };
}

async function partition(store: InMemoryCheckpointStore, partitionId: string, handlers: SubscriptionEventHandlers) {
  const identity = { ...scope, partitionId };
  assert.equal((await store.claimOwnership([{ ...identity, ownerId }])).length, 1);
  return new PartitionProcessor(handlers, store, { ...identity, eventProcessorId: ownerId });
}

function read(store: InMemoryCheckpointStore) {
  return store.listCheckpoints(scope.fullyQualifiedNamespace, scope.eventHubName, scope.consumerGroup);
}

for (const [label, create] of [
  ["Last successful event", checkpointOnlyOnSuccess],
  ["Last delivered event", checkpointEvenWithFailures],
] as const) {
  test(`${label} skips an earlier processing failure`, async () => {
    const store = new InMemoryCheckpointStore();
    const processed: number[] = [];
    const failures: unknown[][] = [];
    const processor = await partition(store, "0", create(async (item) => {
      if (item.sequenceNumber === 20) throw new Error("handling failed");
      processed.push(item.sequenceNumber);
    }, (...values) => failures.push(values)));

    await processor.processEvents(batch);

    assert.deepEqual(processed, [10, 30]);
    assert.equal(failures.length, 1);
    const checkpoints = await read(store);
    assert.deepEqual(checkpoints, [{ ...scope, partitionId: "0", sequenceNumber: 30, offset: "300" }]);
    assert.equal(getEventPositionFilter({ offset: checkpoints[0].offset }), "amqp.annotation.x-opt-offset > '300'");
  });

  test(`${label} checkpoints after a fully processed batch`, async () => {
    const store = new InMemoryCheckpointStore();
    const processed: number[] = [];
    const processor = await partition(store, "0", create(async (item) => {
      processed.push(item.sequenceNumber);
    }, () => assert.fail("unexpected processing error")));

    await processor.processEvents(batch);

    assert.deepEqual(processed, [10, 20, 30]);
    assert.deepEqual((await read(store)).map((item) => item.sequenceNumber), [30]);
  });
}

test("Maintained callback propagates a failure and checkpoints only after a successful retry", async () => {
  const store = new InMemoryCheckpointStore();
  let shouldFail = true;
  const processed: number[] = [];
  const processor = await partition(store, "0", checkpointHandlers(async (item) => {
    if (shouldFail && item.sequenceNumber === 20) throw new Error("handling failed");
    processed.push(item.sequenceNumber);
  }, async () => {}));

  await assert.rejects(processor.processEvents(batch), /handling failed/);
  await processor.processEvents([]);
  assert.deepEqual(processed, [10]);
  assert.deepEqual(await read(store), []);

  shouldFail = false;
  await processor.processEvents(batch);
  assert.deepEqual(processed, [10, 10, 20, 30]);
  assert.deepEqual((await read(store)).map((item) => item.sequenceNumber), [30]);
});

test("The shared timer checkpoints a different partition's offset on an empty callback", async () => {
  const store = new InMemoryCheckpointStore();
  let now = 0;
  const handlers = checkpointOnTimer(async () => {}, () => {}, () => now);
  const first = await partition(store, "0", handlers);
  const second = await partition(store, "1", handlers);
  await first.processEvents([event(10)]);
  assert.deepEqual(await read(store), []);

  now = 30_000;
  await second.processEvents([]);

  assert.deepEqual(await read(store), [{ ...scope, partitionId: "1", sequenceNumber: 10, offset: "100" }]);
});

test("The timer uses the correct partition when that partition alone supplies events", async () => {
  const store = new InMemoryCheckpointStore();
  let now = 0;
  const handlers = checkpointOnTimer(async () => {}, () => {}, () => now);
  const processor = await partition(store, "0", handlers);
  await processor.processEvents([event(10)]);

  now = 30_000;
  await processor.processEvents([event(20)]);

  assert.deepEqual(await read(store), [{ ...scope, partitionId: "0", sequenceNumber: 20, offset: "200" }]);
});
