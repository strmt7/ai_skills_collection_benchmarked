import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";

const client = new Client({ name: "stock-check", version: "1.0.0" });
const transport = new StdioClientTransport({
  command: process.execPath,
  args: [fileURLToPath(new URL("./stdio.mts", import.meta.url))],
  env: {},
});
const errors: Error[] = [];
client.onerror = error => errors.push(error);

async function lookup(args: Record<string, unknown>) {
  return client.callTool({ name: "lookup_stock", arguments: args });
}

try {
  await client.connect(transport);
  assert.deepEqual((await client.listTools()).tools.map(t => t.name), ["lookup_stock"]);
  assert.deepEqual((await client.listResources()).resources.map(r => r.uri), ["stock://catalog"]);
  assert.deepEqual((await client.listPrompts()).prompts.map(p => p.name), ["count_report"]);
  const resource = await client.readResource({ uri: "stock://catalog" });
  assert.deepEqual(resource.contents, [{
    uri: "stock://catalog", mimeType: "application/json", text: '["book","pencil"]',
  }]);
  const prompt = await client.getPrompt({ name: "count_report", arguments: { sku: "book" } });
  assert.deepEqual(prompt.messages, [{
    role: "user",
    content: { type: "text", text: "Look up stock for book. Report units or state that the item is unknown." },
  }]);

  for (const args of [{}, { sku: 1 }, { sku: "BOOK" }, { sku: "book", extra: true }]) {
    const result = await lookup(args);
    assert.equal(result.isError, true);
    assert.equal(result.structuredContent, undefined);
  }
  const missing = await lookup({ sku: "paper" });
  assert.equal(missing.isError, true);
  assert.deepEqual(missing.content, [{ type: "text", text: "Unknown SKU" }]);
  for (const [sku, units] of [["book", 0], ["pencil", 12]] as const) {
    const result = await lookup({ sku });
    assert.ok(!result.isError);
    assert.deepEqual(result.structuredContent, { sku, units });
    assert.deepEqual(result.content, [{ type: "text", text: JSON.stringify({ sku, units }) }]);
  }
} finally {
  await client.close();
}
assert.deepEqual(errors, []);
console.log("Stock server checks passed");
