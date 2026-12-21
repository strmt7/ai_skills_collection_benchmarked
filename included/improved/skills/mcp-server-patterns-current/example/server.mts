import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";

const counts = new Map([["book", 0], ["pencil", 12]]);
const sku = z.string().regex(/^[a-z]{1,24}$/);

export function createServer() {
  const server = new McpServer({ name: "stock-example", version: "1.0.0" });

  server.registerTool("lookup_stock", {
    description: "Read a sample item's available units by lowercase SKU.",
    inputSchema: z.strictObject({ sku }),
    outputSchema: { sku, units: z.number().int().nonnegative() },
  }, ({ sku }) => {
    const units = counts.get(sku);
    if (units === undefined) {
      return { isError: true, content: [{ type: "text", text: "Unknown SKU" }] };
    }
    const stock = { sku, units };
    return {
      structuredContent: stock,
      content: [{ type: "text", text: JSON.stringify(stock) }],
    };
  });

  server.registerResource("catalog", "stock://catalog", {
    mimeType: "application/json",
  }, (uri) => ({
    contents: [{
      uri: uri.href,
      mimeType: "application/json",
      text: JSON.stringify([...counts.keys()]),
    }],
  }));

  server.registerPrompt("count_report", {
    description: "Prepare a stock check for a catalog item.",
    argsSchema: { sku },
  }, ({ sku }) => ({
    messages: [{
      role: "user",
      content: { type: "text", text: `Look up stock for ${sku}. Report units or state that the item is unknown.` },
    }],
  }));
  return server;
}
