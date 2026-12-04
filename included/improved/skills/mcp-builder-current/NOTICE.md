# Attribution and modifications

This experimental overlay is adapted from Anthropic's `mcp-builder` skill at
commit `2c7ec5e78b8e5d43ea02e90bb8826f6b9f147b0c`. Its unchanged mirrored
entrypoint is retained in `provenance/original-SKILL.md`. The original package's
Apache-2.0 license is retained as `LICENSE`.

Modified on 2 October 2026: rewritten operating instructions; explicit current
SDK/protocol contracts; bounded operations and complete client loops;
independent evaluation guidance; an authored local SDK qualification fixture.
These changes are experimental. Runtime controls are not coding-agent efficacy
evidence. The original mirrored package remains unchanged.

Modified on 14 November 2026: qualified Python 3.14.10 and MCP 2.3.0;
preserved opaque empty-string pagination cursors; added tool-count bounds and
controls for empty cursors, cycles and page/tool limits.

Modified on 3 December 2026. Added the authored TypeScript local stdio fixture
and locked dependency graph. Qualified Node 26.13.1 with the official TypeScript
MCP SDK 2.4.0 for modern discovery and the legacy handshake.

Modified on 4 December 2026. Added the authored Python Loopback Streamable HTTP
fixture. Qualified the official MCP SDK 2.3.0 for the `2025-11-25` handshake,
structured tool results, invalid-argument handling and session cleanup.
