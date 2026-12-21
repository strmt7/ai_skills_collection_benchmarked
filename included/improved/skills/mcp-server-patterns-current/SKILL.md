---
name: mcp-server-patterns-current
description: Build or debug a Model Context Protocol server in Node.js and TypeScript. Register MCP tools, resources and prompts, validate input and output, choose a transport and verify discovery and invocation with a real client.
license: MIT
metadata:
  source: affaan-m/ECC
  source-commit: c05b2d6614f62f6db0047669aa4eefb223d478f9
  revision-status: experimental-unbenchmarked
---

# Build an MCP server a client can use

Start with the intended client, its connection method, and a concrete
request and expected response. Resolve the project's installed SDK and
schema library from its lockfile. Check the installed type declarations
before copying registration calls across versions.

## Choose a small interface

- Use a tool for an operation with arguments and a result. Describe the
  effect, units, cost and whether a repeat can change state. Validate
  arguments before doing work and test the returned shape separately.
- Use a resource for data a client can read by URI. Keep the listed URI,
  returned URI, media type and content consistent.
- Use a prompt for a reusable message template. Verify its arguments and
  rendered messages without running a model.

Separate registration from connection setup. Return a fresh server for each
independent lifecycle. Keep handler logic testable without the transport.

## Verify the boundary

For a local child process, use stdio when supported. Reserve stdout for
protocol messages. Send necessary diagnostics to stderr and keep private
inputs out of them. For a remote service, confirm the client supports the
selected Streamable HTTP endpoint. Check session creation, cancellation,
reconnection and cleanup in that environment separately.

Connect a client, list each capability and call it by its advertised name.
Check an ordinary result, a valid empty or zero value, a missing item and
malformed input. Distinguish tool errors from transport failures. If both
text and structured output describe a result, verify they agree.

Bound slow operations and propagate cancellation. A timeout can leave a
write's outcome unknown. Check the operation's recorded state before any
retry. Close the client and owned resources on success and failure.

## Run the local example

Copy the complete [example directory](example/README.md) to a fresh
workspace. It includes a locked TypeScript server and a client that starts
it, checks discovery, reads a resource, renders a prompt and invokes the
tool. No account or model is involved. The example covers local stdio only.
