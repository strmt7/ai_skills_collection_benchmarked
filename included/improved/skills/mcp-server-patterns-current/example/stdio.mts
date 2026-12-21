import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { createServer } from "./server.mts";

await createServer().connect(new StdioServerTransport());
