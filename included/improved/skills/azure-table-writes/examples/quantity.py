"""Update signed Int32 quantities using the versions read by the caller."""

from collections.abc import Iterable

from azure.core import MatchConditions
from azure.data.tables import TableClient, TableEntity, UpdateMode


def _patch(row: TableEntity, quantity: int) -> tuple[dict[str, object], str]:
    if type(quantity) is not int or not -(2**31) <= quantity < 2**31:
        raise ValueError("Expected a signed 32-bit integer quantity")
    partition, key = row["PartitionKey"], row["RowKey"]
    if not isinstance(partition, str) or not isinstance(key, str):
        raise ValueError("Both entity keys must be strings")
    etag = row.metadata.get("etag")
    if not isinstance(etag, str) or not etag.strip() or etag.strip() == "*":
        raise ValueError("A specific ETag from the original read is required")
    return {"PartitionKey": partition, "RowKey": key, "quantity": quantity}, etag


def set_quantity(table: TableClient, row: TableEntity, quantity: int) -> None:
    """Let missing rows and version conflicts propagate to the caller."""
    entity, etag = _patch(row, quantity)
    table.update_entity(
        entity=entity,
        mode=UpdateMode.MERGE,
        etag=etag,
        match_condition=MatchConditions.IfNotModified,
    )


def set_quantities(table: TableClient, changes: Iterable[tuple[TableEntity, int]]) -> None:
    """Submit one partition transaction. Never split the caller's atomic unit."""
    operations: list[tuple[str, dict[str, object], dict[str, object]]] = []
    partition = None
    seen = set()
    for row, quantity in changes:
        if len(operations) == 100:
            raise ValueError("A transaction can contain at most 100 updates")
        entity, etag = _patch(row, quantity)
        if partition is None:
            partition = entity["PartitionKey"]
        if entity["PartitionKey"] != partition:
            raise ValueError("A transaction must stay in one partition")
        if entity["RowKey"] in seen:
            raise ValueError("Duplicate row in transaction")
        seen.add(entity["RowKey"])
        options = {"mode": UpdateMode.MERGE, "etag": etag, "match_condition": MatchConditions.IfNotModified}
        operations.append(("update", entity, options))
    if not operations:
        raise ValueError("Expected at least one update")
    table.submit_transaction(operations)
