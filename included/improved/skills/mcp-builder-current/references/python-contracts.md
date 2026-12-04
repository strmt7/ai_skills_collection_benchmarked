# Qualified Python MCP contracts

These calls were exercised with Python 3.14.10 and official MCP 2.3.0. The portable
fixture contains exact executable examples. For migrations from the SDK’s
former `FastMCP` class, update server imports and instantiation to `MCPServer`.

| Operation | Current tested contract |
|---|---|
| Server | `from mcp.server.mcpserver import MCPServer, Context` |
| Local transport | `server.run(transport="stdio")` |
| Client transport | `async with stdio_client(StdioServerParameters(...)) as (read, write)` |
| Client session | `async with ClientSession(read, write) as session` |
| Modern protocol | `await session.discover()`; selected `2026-07-28` |
| Legacy handshake | `await session.initialize()`; selected `2025-11-25` |
| Tools page | `await session.list_tools(params=PaginatedRequestParams(cursor=cursor))`; result `next_cursor` |
| Tool execution | `await session.call_tool(name, arguments, read_timeout_seconds=seconds)` |
| Serialization | `result.model_dump(mode="json", by_alias=True)`; inspect `isError`, `structuredContent`, `content` |
| Progress | `await ctx.report_progress(0.25, total=1.0, message="...")` |
| Logging | `await ctx.info("...")`; do not use nonexistent `log_info` |
| Lifespan data | `ctx.request_context.lifespan_context` |
| Tool timeout | `MCPError` with `REQUEST_TIMEOUT`; keep other error categories distinct |

A bare `dict` return annotation in the initial fixture emitted text without
structured content. A `TypedDict` with explicit field types qualified automatic
structured output. Verify the actual wire result, rather than assuming that
JSON-looking text is a structured result. The initial failed control remains in
the collection's research records.

The fixture uses the server parameter expected by the lifespan callback and
cleans up in `finally`. An actual tool error preserves `isError: true`; it is not
converted into a nominally successful string. Pagination fixtures prove both a
second page, opaque empty-string continuation, cursor-cycle rejection and finite
page/tool-count limits. Only `next_cursor is None` terminates enumeration;
truthiness drops valid continuations. They do not stand for pagination support
in every deployed server.

## Loopback Streamable HTTP

The Python 3.14.10 and MCP 2.3.0 fixture listens on an ephemeral port at
`127.0.0.1`. Run it in the installed SDK environment.

```sh
python scripts/qualify_http.py
```

The fixture serves `server.streamable_http_app(json_response=True)` and
opens `streamable_http_client(url, http_client=request)` as `(read, write)`.
It uses `ClientSession.initialize()` to negotiate `2025-11-25`. It observes
establishment and deletion of the session, a structured tool result, and an
error result for invalid arguments. The command gives startup, requests and
shutdown finite time limits and closes the socket on exit.
[Negotiated transport](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) · [Tagged Python SDK client](https://github.com/modelcontextprotocol/python-sdk/blob/2118f14f8a19bc158d8a1cf90af58d85d187f849/src/mcp/client/streamable_http.py)

Remote transport, authentication, concurrent request isolation, resource access,
and form/URL elicitation still need dedicated fixtures. See the [TypeScript
stdio contracts](typescript-contracts.md) for the separate SDK fixture.
Do not extrapolate local stdio results to those contracts.

Primary sources:

- [Python MCP SDK](https://github.com/modelcontextprotocol/python-sdk).
- [Python SDK pagination contract](https://py.sdk.modelcontextprotocol.io/advanced/pagination/).
- [Published MCP 2026-07-28 specification](https://modelcontextprotocol.io/specification/2026-07-28).
- [Elicitation constraints](https://modelcontextprotocol.io/specification/2026-07-28/client/elicitation).
- [TypeScript MCP SDK](https://github.com/modelcontextprotocol/typescript-sdk).
