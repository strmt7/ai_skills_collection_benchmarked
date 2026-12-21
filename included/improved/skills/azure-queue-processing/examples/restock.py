"""Apply a restock once, even if a queue delivery is repeated after a restart."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from azure.storage.queue import QueueMessage

SCHEMA = """
CREATE TABLE stock (
    sku TEXT PRIMARY KEY NOT NULL,
    units INTEGER NOT NULL CHECK (typeof(units) = 'integer' AND units >= 0)
);
CREATE TABLE restocks (
    operation TEXT PRIMARY KEY NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL
);
"""


def unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError("Duplicate field")
    return record


def commit_restock(database: Path, message: QueueMessage) -> None:
    """Commit a business key and stock change together, or raise without acknowledging."""
    record = json.loads(message.content, object_pairs_hook=unique_fields)
    if not isinstance(record, dict) or record.keys() != {"operation", "sku", "quantity"}:
        raise ValueError("Expected one restock operation")
    operation, sku, quantity = record["operation"], record["sku"], record["quantity"]
    if not all(isinstance(value, str) and value.strip() for value in (operation, sku)):
        raise ValueError("Expected nonblank operation and SKU")
    if type(quantity) is not int or not 1 <= quantity < 2**63:
        raise ValueError("Expected a positive integer quantity")

    # Open an existing database. The first statement takes the write lock.
    with (
        closing(sqlite3.connect(database.resolve().as_uri() + "?mode=rw", uri=True, isolation_level="IMMEDIATE")) as db,
        db,
    ):
        inserted = db.execute(
            "INSERT INTO restocks (operation, sku, quantity) VALUES (?, ?, ?) ON CONFLICT(operation) DO NOTHING",
            (operation, sku, quantity),
        )
        if inserted.rowcount == 0:
            previous = db.execute("SELECT sku, quantity FROM restocks WHERE operation = ?", (operation,)).fetchone()
            if previous != (sku, quantity):
                raise ValueError("Operation reused with different details")
            return
        changed = db.execute("UPDATE stock SET units = units + ? WHERE sku = ?", (quantity, sku))
        if changed.rowcount != 1:
            raise ValueError("Unknown SKU")
