# Estimate context headroom

Use the actual model and request. Respect the client's current context meter
and reserve space for generation. Leave headroom unknown when the relevant
fields are unavailable. [OpenAI compaction](https://developers.openai.com/api/docs/guides/compaction)

- **Claude Messages API.** With caching fields, total input is `input_tokens +
  cache_creation_input_tokens + cache_read_input_tokens`. Token counting gives
  an estimate for the structured request. [Context window](https://platform.claude.com/docs/en/build-with-claude/context-windows) · [Token counting](https://platform.claude.com/docs/en/build-with-claude/token-counting)
- **OpenAI Responses API.** Treat `input_tokens_details.cached_tokens` as part
  of `input_tokens`. [Prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching)

Retain key task facts separately from vendor compaction items. Session totals
and tool-call counts describe activity across requests.
