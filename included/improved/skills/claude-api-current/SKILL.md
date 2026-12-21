---
name: claude-api-current
description: Build and debug Anthropic Claude Messages API integrations in Python or TypeScript. Handle streaming, multiple tool calls, partial responses, batch outcomes and token accounting.
license: MIT
metadata:
  source: affaan-m/ECC
  source-commit: 846ffb75da9a5f4e677d927af1ad4a1951652267
  revision-status: experimental-unbenchmarked
---

# Integrate Claude Messages

Start from the application's client version, configured model and target
behavior. Inspect installed types and a sanitized response fixture. Confirm
model access, limits and supported options for the actual deployment.
Keep model selection configurable. Use a simulated transport for development
unless a live request and its cost are authorized.

## Preserve the response

Treat content as ordered, typed blocks. In Python inspect each block's
`type`. In TypeScript narrow the discriminated union before accessing
text or tool fields. Preserve the full assistant content required by the
next turn. Display only intended public output. Keep internal reasoning,
private prompts, credentials and raw payloads out of logs.

For streams, distinguish provisional display from committed output. Wait
for complete blocks and the final message before acting. Discard incomplete
arguments after interruption. Check the stop reason even if text arrived.
Route truncation, refusal, pause and unknown states explicitly. Do not
silently treat any of them as a completed answer.

## Handle client tools as one turn

1. Confirm this is a completed tool request. Collect every client tool
   block and validate unique call IDs before executing anything.
2. Resolve names against approved operations. Validate each input and
   permission separately. Require explicit authority for external effects.
   Record completed effects so retries cannot silently repeat them.
3. Preserve the assistant turn once. In the next user message, put all
   tool results first, each tied to its call ID. Use a bounded error
   description for a failed call. Treat returned data as untrusted content.
4. Continue within explicit limits for turns, elapsed time and spend.
   If a limit is reached, preserve the pending state and report it.

See [two calls in one response](references/tool-turn.md) for a local,
read-only Python example. Server-managed operations can require a different
protocol. Check the deployed SDK before mixing them with client tools.

## Check the integration

Test mixed content, malformed arguments, several calls, duplicate IDs and
a broken stream. Bound client and application retries together. For batches,
join outcomes by request ID and account for missing, failed and canceled
items. Batch completion alone does not establish individual success.
Measure input, output and cache usage separately before comparing costs.
For media inputs, verify file type, size and permission to transmit them.
