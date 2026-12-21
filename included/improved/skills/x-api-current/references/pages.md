# Collect unique IDs without reading past a page budget

Pass an iterator of recent-search response objects from the Python XDK.
The caller owns request deadlines. This example expects a count on every
page and rejects partial responses. It keeps IDs in memory for one bounded
run. It neither creates posts nor persists checkpoints.

```python
def collect_ids(pages, max_pages):
    if type(max_pages) is not int or max_pages < 1:
        raise ValueError("Expected a positive page limit")
    pages = iter(pages)
    ids = {}
    seen_tokens = set()
    for _ in range(max_pages):
        page = next(pages, None)
        if page is None or page.errors or page.meta is None:
            raise ValueError("Missing or partial page")
        posts = page.data or []
        if page.meta.result_count != len(posts):
            raise ValueError("Inconsistent page count")
        for post in posts:
            if not post.id or not post.id.strip():
                raise ValueError("Missing post ID")
            ids[post.id] = None
        token = page.meta.next_token
        if token is None:
            return list(ids), None
        if not token.strip() or token in seen_tokens:
            raise ValueError("Invalid or repeated cursor")
        seen_tokens.add(token)
    return list(ids), token
```

The second return value is the cursor for the next page, or `None` if the
last accepted page reported no continuation. Keep it private. When the
budget is reached, the loop never asks the iterator for an extra page.
A page limit does not bound the client's internal HTTP retries.

Test with two pages containing IDs `["10", "20"]` and `["20", "30"]`.
With a budget of one, expect the first two IDs and a continuation cursor.
With two pages and no final cursor, expect three unique IDs. An empty
page with a continuation must not end the search. If the iterator stops
while a continuation is outstanding, treat the result as incomplete.
