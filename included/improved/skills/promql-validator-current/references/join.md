# Diagnose missing or duplicated queue owners

A dashboard should show queue depth per cluster, service and shard, with
one team label added. Two clusters reuse the service name. The metadata
gauge must equal one for every active ownership record.

Run `promtool test rules sample/join.yml` from this directory. The
[fixture](sample/join.yml) needs no server. It uses synthetic samples at
zero and one minute.

## Inspect the data before joining

```promql
count by (cluster, service) (service_owner_info) > 1
```

A returned key has competing metadata rows. Look at their full labels.
Resolve conflicting owners at the source. If they represent a real
additional dimension, include it on both sides and revise the output
contract. Picking an arbitrary winner can misroute an incident.

```promql
queue_depth unless on (cluster, service) service_owner_info
```

This finds queues that would disappear from an arithmetic join. Swap the
operands to find unused ownership records. Also check
`service_owner_info != 1` because multiplication by zero would erase a
nonzero depth. Missing metadata and a depth of zero are distinct.

## Enrich only when the key is sound

```promql
queue_depth * on (cluster, service) group_left(team) service_owner_info
```

Several shards on the left can match one owner on the right. The grouping
modifier names the side with many rows. Its label list copies labels from
the one side. Reversing the operands here would require `group_right(team)`.

The first case returns three owned shards including a zero. The unmatched
worker queue appears only in the missing-owner check. The second case
expects the duplicate detector to return two for the east API. The join
itself would fail there, so the second case tests the diagnostic.
The last two cases distinguish a stale owner from a present owner with
an invalid value of zero. Only the stale series stops matching.

To reproduce that failure, copy the first case's join assertion into the
second case in a disposable copy. Expect a duplicate-series error. Dropping
`cluster` from the join key in the first case also makes the right side
ambiguous. A successful parse cannot distinguish these inputs.
