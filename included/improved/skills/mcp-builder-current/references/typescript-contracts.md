# TypeScript MCP stdio contracts

The fixture uses Node 26.13.1, TypeScript 5.9.3 and the official MCP client and
server packages at 2.4.0. It launches a local arithmetic server as a subprocess.

| Operation | Contract |
| --- | --- |
| Client and transport | Import `Client` from `@modelcontextprotocol/client` and `StdioClientTransport` from `@modelcontextprotocol/client/stdio`. |
| Server and transport | Import `McpServer` from `@modelcontextprotocol/server` and `serveStdio` from `@modelcontextprotocol/server/stdio`. |
| Modern discovery | Set client `versionNegotiation: { mode: { pin: '2026-07-28' } }` and register tools through the SDK’s `serveStdio` factory. |
| Legacy handshake | A client with default options selects `2025-11-25` in the fixture. The fixture calls `serveStdio(createServer, { legacy: 'serve' })`. |
| Selected version | After `await client.connect(transport, { timeout })`, check `getNegotiatedProtocolVersion()` and `getProtocolEra()`. |
| Structured output | Declare `outputSchema`, return `structuredContent`, and inspect the typed `CallToolResult` together with `content` and `isError`. |
| Cleanup | Close the client in `finally`. Reserve the subprocess stdout for protocol messages and use stderr for server logs. |

The direct `McpServer.connect(new StdioServerTransport())` path served the
legacy client. A modern pin returned `ERA_NEGOTIATION_FAILED` on that path,
even with an explicit server version list. The `serveStdio` factory qualified
both eras. Test automatic fallback separately if the application uses it.

## Run the local fixture

From `scripts/typescript` under the installed skill, install the exact npm graph
and type-check the fixture. A cold install fetches pinned packages from the npm
registry. With a populated cache, `npm ci` also accepts `--offline`. The two
Node runs use local stdio.

```sh
npm ci --ignore-scripts --no-audit --no-fund
npm exec --offline -- tsc --strict --noEmit --module NodeNext --moduleResolution NodeNext --target ES2024 --types node qualify.mts
node qualify.mts --modern
node qualify.mts --legacy
```

Both modes check the selected version, tool names, structured sum and deliberate
tool error. The [fixture](../scripts/typescript/qualify.mts) emits a JSON receipt
with its source SHA-256. Test pagination, cancellation, progress and HTTP
separately where your application uses them.

- [Official TypeScript SDK 2.4.0 release](https://github.com/modelcontextprotocol/typescript-sdk/releases/tag/v2.4.0)
- [Pinned `serveStdio` factory](https://github.com/modelcontextprotocol/typescript-sdk/blob/951fe5603a7ec0b2dcb6a0b95d92cd86f93ad9e5/packages/server/src/server/serveStdio.ts#L359)
- [MCP 2026-07-28 stdio binding](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio)
