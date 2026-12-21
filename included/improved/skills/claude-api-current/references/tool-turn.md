# Return a single result turn

This example accepts a completed Python SDK message and a local dictionary
of stock counts. It handles a tool named `lookup_stock` with exactly one
string field named `sku`. It performs no network operations.

```python
def stock_reply(message, stock):
    if message.stop_reason != "tool_use":
        raise ValueError("Expected a complete tool request")
    calls = [block for block in message.content if block.type == "tool_use"]
    ids = [call.id for call in calls]
    if not ids or any(not item.strip() for item in ids) or len(set(ids)) != len(ids):
        raise ValueError("Missing or repeated call ID")

    results = []
    for call in calls:
        args = call.input
        sku = args.get("sku")
        valid = (
            call.name == "lookup_stock"
            and set(args) == {"sku"}
            and isinstance(sku, str)
            and sku in stock
        )
        results.append({
            "type": "tool_result",
            "tool_use_id": call.id,
            "content": str(stock[sku]) if valid else "Invalid lookup",
            "is_error": not valid,
        })
    return [
        {"role": "assistant", "content": message.content},
        {"role": "user", "content": results},
    ]
```

Append both returned entries to the existing conversation in order. Retain
the application's tool declarations on the next request. The function is
for local lookups only. It cannot provide exactly-once external writes.

Try a response containing a text block, a call for `book` and another for
`paper`. With `{"book": 0}`, the user turn must contain two results in
order. The first is a successful string `"0"` and the second is an error.
Repeated IDs invalidate the entire turn. A response stopped by a token
limit must never execute a partial call.
