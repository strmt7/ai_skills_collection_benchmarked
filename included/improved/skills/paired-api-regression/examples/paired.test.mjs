// Run with node --test. Replace inventory with the project's real entry point.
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

function fixture(region) {
  const values = new Map([
    ["east", ["a", 0, null]],
    ["west", ["b", 5, "ready"]],
  ]);
  const row = values.get(region);
  return Response.json(row ? [{ id: row[0], stock: row[1], note: row[2] }] : []);
}

async function inventory(mode, region, read) {
  if (mode === "fixture") return fixture(region);
  if (mode !== "store") throw new RangeError("Unknown inventory mode");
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
  for (const mode of ["fixture", "store"]) {
    test(`${mode} / ${region}`, async () => {
      const calls = [];
      const response = await inventory(mode, region, async (requested) => {
        calls.push(requested);
        return stored.filter((row) => row.region === requested);
      });
      assert.deepEqual(calls, mode === "store" ? [region] : []);
      await assertResult(response, expected);
    });
  }
}

test("store uses the returned rows even when the fixture differs", async () => {
  const response = await inventory("store", "east", async () => [
    { key: "changed", available: 2, note: null },
  ]);
  await assertResult(response, [{ id: "changed", stock: 2, note: null }]);
});

test("unavailable store propagates the original read error", async () => {
  const unavailable = new Error("offline");
  await assert.rejects(
    inventory("store", "east", async () => {
      throw unavailable;
    }),
    (error) => error === unavailable,
  );
});

test("unknown mode rejects before reading", async () => {
  const calls = [];
  await assert.rejects(
    inventory("other", "east", async (region) => {
      calls.push(region);
      return [];
    }),
    RangeError,
  );
  assert.deepEqual(calls, []);
});
