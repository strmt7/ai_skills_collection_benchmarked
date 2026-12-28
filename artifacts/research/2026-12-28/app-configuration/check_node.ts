import assert from "node:assert/strict";
import { AppConfigurationClient } from "@azure/app-configuration";
import { createHttpHeaders, isRestError, type HttpClient } from "@azure/core-rest-pipeline";
import { refresh, replaceText } from "./settings.js";

async function check(label?: string): Promise<void> {
  const key = "ui.title";
  const old = {
    key, label: label ?? null, etag: "v1", content_type: "text/plain",
    tags: { team: label ?? "docs" }, value: label ?? "old",
  };
  const changed = { ...old, etag: "v2", value: "new" };
  const steps: [string, string | undefined, number, unknown][] = [];
  const httpClient: HttpClient = {
    async sendRequest(request) {
      const step = steps.shift();
      assert.ok(step, "Unexpected request");
      const [method, match, status, reply] = step;
      const url = new URL(request.url);
      assert.equal(request.method, method);
      assert.equal(url.pathname, "/kv/ui.title");
      assert.deepEqual(url.searchParams.getAll("label"), label ? [label] : []);
      assert.equal(request.headers.get("If-Match"), method === "PUT" ? match : undefined);
      assert.equal(request.headers.get("If-None-Match"), method === "GET" ? match : undefined);
      if (method === "PUT") {
        assert.equal(typeof request.body, "string");
        const body = JSON.parse(String(request.body));
        assert.equal(body.value, "new");
        assert.equal(body.content_type, "text/plain");
        assert.deepEqual(body.tags, old.tags);
      }
      return {
        request, status, headers: createHttpHeaders({ "Content-Type": "application/json" }),
        bodyAsText: status === 304 ? "" : JSON.stringify(reply),
      };
    },
  };
  const client = new AppConfigurationClient(
    "https://store.invalid",
    { getToken: async () => ({ token: "fixture", expiresOnTimestamp: 4102444800000 }) },
    { httpClient, retryOptions: { maxRetries: 0 } },
  );
  steps.push(["GET", undefined, 200, old]);
  const current = await client.getConfigurationSetting({ key, label });
  assert.equal(current.etag, "v1");
  assert.equal(current.label ?? undefined, label);
  steps.push(["GET", '"v1"', 304, undefined]);
  assert.equal(await refresh(client, current), current);
  steps.push(["GET", '"v1"', 200, changed]);
  assert.equal((await refresh(client, current)).value, "new");
  steps.push(["PUT", '"v1"', 200, changed]);
  const saved = await replaceText(client, current, "new");
  assert.equal(saved.etag, "v2");
  assert.equal(saved.value, "new");
  steps.push(["GET", '"v1"', 200, { ...changed, content_type: "application/json" }]);
  await assert.rejects(refresh(client, current), /text\/plain/);
  for (const status of [404, 409, 412]) {
    const method = status === 404 ? "GET" : "PUT";
    steps.push([method, '"v1"', status, { error: { code: String(status) } }]);
    await assert.rejects(
      method === "GET" ? refresh(client, current) : replaceText(client, current, "new"),
      (error: unknown) => isRestError(error) && error.statusCode === status,
    );
    assert.equal(current.etag, "v1");
    assert.equal(current.value, label ?? "old");
  }
  for (const etag of [undefined, "*", " "]) {
    await assert.rejects(replaceText(client, { ...current, etag }, "new"), /concrete version/);
  }
  await assert.rejects(replaceText(client, { ...current, contentType: "application/json" }, "new"), /text\/plain/);
  assert.equal(steps.length, 0);
}

await check();
await check("preview");
console.log("Both label cases passed");
