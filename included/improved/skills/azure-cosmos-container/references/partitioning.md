# Choose a partition key from the workload

Start with the IDs and key values callers actually know. List the hottest
writes, point reads, range queries and groups that must commit together.
Estimate storage growth and peak requests for the busiest key. An average
item count can hide one tenant that consumes most of the throughput.

## One tenant per logical partition

With `PartitionKey(path="/tenant")`, store `{"id": "e1", "tenant": "north"}`
and read it using the value `"north"`. Keep the tenant stable across retries.
This layout supports the [single-tenant examples](query-patterns.md).
Measure request charges, latency, throttling and normalized throughput per
partition key range alongside application traffic by tenant. Distinguish
an overloaded range from account-wide pressure before changing the layout.

## When a tenant needs several partitions

Consider a hierarchical key only if the workload can accommodate the new
transaction boundary. The following **different container** uses a UTC day
within each tenant. Pass an immutable event timestamp, never the retry time.

```python
from datetime import timezone

from azure.cosmos import PartitionKey

event_key = PartitionKey(path=["/tenant", "/day"])


def event_item(tenant, event_id, occurred):
    if occurred.utcoffset() is None:
        raise ValueError("Provide a timestamp with a UTC offset")
    utc = occurred.astimezone(timezone.utc)
    return {
        "id": event_id,
        "tenant": tenant,
        "day": utc.date().isoformat(),
        "occurred": utc.isoformat(),
    }


def read_event(container, item):
    key = [item["tenant"], item["day"]]
    return container.read_item(item=item["id"], partition_key=key)
```

Use string tenant and event IDs. Store the exact ordered key values with
the ID for later point reads. A tenant prefix alone is insufficient. Verify
the existing container definition before writing. Declaring a new key in
client code cannot migrate existing data.

A day boundary does little for a burst concentrated in one day. If writes
must spread further, evaluate a stable hash of an immutable ID with a
versioned bucket count. Preserve the mapping across readers and retries.
Measure the extra query fan-out and restrict concurrency. If transactions
must span buckets, reconsider the design before moving data.

For a migration, replay representative skew and late events in a separate
container. Reconcile IDs, full keys and item contents, account for writes
during the copy, and retain a tested rollback path before cutover.
