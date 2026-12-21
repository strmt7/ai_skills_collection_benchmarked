# Query one tenant with the synchronous Python SDK

These examples use a container partitioned by `/tenant`. Supply the tenant from
the authorized request context. A partition key routes a request. It does
not authorize the caller. For a known ID, prefer
`container.read_item(item=item_id, partition_key=tenant)`.

## Resume a bounded read

Bind values as parameters. Select any dynamic field names or sort orders
from a fixed set of query shapes. Keep the query, parameter values, tenant,
container and SDK version with the opaque checkpoint.

```python
def read_pages(container, tenant, state, token=None):
    results = container.query_items(
        query="SELECT c.id, c.state FROM c WHERE c.state = @state ORDER BY c.id",
        parameters=[{"name": "@state", "value": state}],
        partition_key=tenant,
        max_item_count=50,
    )
    pages = results.by_page(continuation_token=token)
    for page in pages:
        yield list(page), pages.continuation_token
```

Process each page before saving its next token. A page may be empty and
still carry a continuation. Mark completion separately from an unstarted
read when the token is absent or iteration ends. On failure, restart from
the last durable checkpoint. Use idempotent writes because a crash between
writing and checkpointing can replay a page. An ordered read is not a
snapshot of a changing container.

For a real workload, collect request charges from response headers via a
response hook while consuming the iterator. Record missing observations
separately. Compare the same results and data distribution when evaluating
an index or projection. A page size is neither a total row limit nor a
charge cap. Test cross-partition queries and change feed checkpoints
separately before relying on resume behavior.

## Create a small group atomically

Use one logical partition. The caller supplies a finite list of JSON items
with distinct string IDs. Validate the entire group before sending it.

```python
def create_group(container, tenant, items):
    if not isinstance(tenant, str) or not tenant or not 1 <= len(items) <= 100:
        raise ValueError("Provide a tenant and 1 to 100 items")
    ids = set()
    for item in items:
        key = item.get("id")
        if item.get("tenant") != tenant or not isinstance(key, str) or not key or key in ids:
            raise ValueError("Check tenant and unique item IDs")
        ids.add(key)
    operations = [("create", (item,)) for item in items]
    return container.execute_item_batch(batch_operations=operations, partition_key=tenant)
```

The example caps the operation count. Check payload and execution limits
against the service as well. Never truncate a group or split it silently.
On a batch error inspect the failing operation. After an ambiguous timeout
reconcile the stored IDs and content before retrying. For updates based on
earlier reads, use conditional writes to detect stale versions.
