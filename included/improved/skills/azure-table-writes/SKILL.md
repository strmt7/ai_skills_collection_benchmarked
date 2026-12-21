---
name: azure-table-writes
description: Choose a Python Azure Tables write when fields disappear, obsolete values survive an upsert, or concurrent edits are lost. Covers azure.data.tables.TableClient, merge, replacement and ETag conflicts.
license: MIT
---

# Write an Azure Table entity

Identify the table, PartitionKey and RowKey. Decide what should happen if
the row is absent, a property is omitted or another writer has changed it.
Use the caller's contract for these outcomes. Ask if it leaves a destructive
choice unresolved.

| Intent | Python operation | Omitted properties on an existing row |
| --- | --- | --- |
| Insert only | `create_entity(row)` | An existing row conflicts |
| Insert or patch | `upsert_entity(row, mode=UpdateMode.MERGE)` | Retained |
| Insert or replace | `upsert_entity(row, mode=UpdateMode.REPLACE)` | Removed from the application data |
| Change an existing row only | `update_entity(row, mode=...)` | Choose merge or replacement explicitly |

In azure-data-tables 12.7.0 the default upsert merges. A quantity-only
replacement can drop the product name. A merge can leave an obsolete
discount behind. Only replace from a complete, authoritative record.
A projection that fetched just the quantity cannot supply that record.

## Protect a read followed by a write

For a conditional change, keep the ETag returned with the row you used
to make the decision. Pass it unchanged with `MatchConditions.IfNotModified`
to `update_entity`. See [the quantity example](examples/quantity.py).
An unconditional update can overwrite a newer value even in merge mode.

The ETag covers the entire entity. If one writer renames the product,
another writer holding the old version can get a conflict even when
merging only the quantity. Handle these outcomes separately.

- **412, ResourceModifiedError.** Report the conflict or reread the entire
  state needed for the decision and recompute under the caller's retry
  policy. Never attach a fresh ETag to a stale calculation.
- **404, ResourceNotFoundError.** Check the target table and keys. If a
  concurrent delete removed the row, preserve the deletion unless the
  business operation explicitly permits recreation. Falling back to an
  upsert can recreate an incomplete product.

After a timeout the original write may already have succeeded. Reconcile
the business operation before retrying an increment.

## Update several rows together

For known keys, read each entity directly. For a filtered selection, bind
values as parameters so a partition such as `O'Brien` survives quoting.
Project all fields needed for the decision and keep the returned metadata.

```python
rows = table.query_entities(
    query_filter="PartitionKey eq @pk and quantity ge @minimum",
    parameters={"pk": partition, "minimum": 0},
    select=["PartitionKey", "RowKey", "quantity"],
    results_per_page=50,
)
```

Iterate the results across pages. Page size does not limit the total or
define a transaction. The example's `set_quantities` takes pairs of read
entities and new quantities. It sends one conditional merge per distinct
row in one partition, with each row's own ETag. It rejects empty input and
more than 100 changes. Check the service's serialized batch size limit
separately. Never silently split a change that must commit as a unit.

On `TableTransactionError`, inspect the failing operation and cause. For
a stale row, reread and reconsider the whole decision before retrying.
The conditions protect only submitted rows. Another row can start matching
the filter between reads and writes.

## Match the stored type and client lifetime

In 12.7.0 a plain Python integer defaults to Int32. The example rejects
booleans and out-of-range values. For a column defined as Int64, use
`EntityProperty(value, EdmType.INT64)` from `azure.data.tables` consistently.

Provision tables separately unless the application owns creation. With
`azure.data.tables.aio`, keep the service client open with `async with`,
await writes and consume query results with `async for` inside that scope.
Close any async credential you own after the client exits.

## Verify through the caller

In a disposable table, start with a product name and quantity. Change the
quantity and read both properties back. Repeat with an absent row and
confirm that an update cannot recreate it. Have two readers fetch one
version. After the first writes, the second stale write must fail and
leave the winning quantity intact. Repeat with a product-only edit by the
first writer. A captured request verifies method, fields and condition.
Read back from an emulator or disposable service to check stored state.
Confirm the behavior against the target service before deployment.
