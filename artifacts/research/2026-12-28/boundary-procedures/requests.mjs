// Run from the isolated frontend control directory after compiling contracts.ts.
import assert from "node:assert/strict";
import { resolve } from "node:path";
import test from "node:test";
import { pathToFileURL } from "node:url";

const { sorted, fetchData, invalidIssues } = await import(
  pathToFileURL(resolve("out/contracts.js")).href
);

test("sort keeps equal order and input ownership", () => {
  const values = Object.freeze(
    [1, 2, 1].map((volume, i) => Object.freeze({ volume, i })),
  );
  assert.deepEqual(sorted(values).map(v => v.i), [1, 0, 2]);
  assert.deepEqual(values.map(v => v.i), [0, 1, 2]);
});

test("omit the signal property when the caller provides none", async (t) => {
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url, opts) => {
    calls.push([url, Object.hasOwn(opts ?? {}, "signal")]);
    return Response.json({ value: 0, note: null });
  });
  assert.deepEqual(await fetchData("test"), { value: 0, note: null });
  assert.deepEqual(calls, [["test", false]]);
});

test("forward cancellation and preserve its cause", async (t) => {
  const controller = new AbortController();
  const reason = new Error("cancelled");
  let seen;
  t.mock.method(globalThis, "fetch", async (_, opts) => {
    seen = opts?.signal;
    if (!seen) throw new Error("missing signal");
    return new Promise((_, reject) => {
      seen.addEventListener("abort", () => reject(seen.reason), { once: true });
    });
  });
  const result = fetchData("test", controller.signal);
  controller.abort(reason);
  await assert.rejects(result, error => error === reason);
  assert.equal(seen, controller.signal);
});

test("check status before decoding", async (t) => {
  const decode = t.mock.fn(async () => 1);
  t.mock.method(globalThis, "fetch", async () => ({
    ok: false, status: 409, statusText: "Conflict", json: decode,
  }));
  await assert.rejects(fetchData("test"), /HTTP 409/);
  assert.equal(decode.mock.callCount(), 0);
});

test("malformed success fails parsing", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response("{"));
  await assert.rejects(fetchData("test"), SyntaxError);
});

test("invalid inputs expose Zod issues", () => {
  assert.deepEqual(invalidIssues().map(i => i.code), ["invalid_type"]);
});
