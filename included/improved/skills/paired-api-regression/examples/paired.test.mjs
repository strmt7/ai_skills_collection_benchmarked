// Run with node --test. Adapt the two public adapters to your own feature.
import assert from "node:assert/strict";
import test from "node:test";

const stored = [
  { key: "a", region: "east", available: 0, note: null, internal: 17 },
  { key: "b", region: "west", available: 5, note: "ready", internal: 23 },
];

// Independent expectations from the public contract, including zero and nulls.
const cases = [
  ["east", [{ id: "a", stock: 0, note: null }]],
  ["west", [{ id: "b", stock: 5, note: "ready" }]],
  ["north", []],
];

async function fixture(region) {
  const inventory = new Map([
    ["east", ["a", 0, null]],
    ["west", ["b", 5, "ready"]],
  ]);
  const row = inventory.get(region);
  return Response.json(row ? [{ id: row[0], stock: row[1], note: row[2] }] : []);
}

async function fromStore(region, read) {
  const rows = await read(region);
  return Response.json(
    rows.map(({ key, available, note }) => ({ id: key, stock: available, note })),
  );
}

async function assertResult(response, expected) {
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), expected);
}

for (const [region, expected] of cases) {
  test(`fixture / ${region}`, async () => {
    await assertResult(await fixture(region), expected);
  });

  test(`store / ${region}`, async () => {
    const calls = [];
    const response = await fromStore(region, async (requested) => {
      calls.push(requested);
      return stored.filter((row) => row.region === requested);
    });
    assert.deepEqual(calls, [region]);
    await assertResult(response, expected);
  });
}

test("unavailable store propagates a read error", async () => {
  const unavailable = new Error("offline");
  await assert.rejects(
    fromStore("east", async () => {
      throw unavailable;
    }),
    (error) => error === unavailable,
  );
});
