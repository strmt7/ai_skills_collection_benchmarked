"""One locked delivery and a small durable sink for offline replay drills."""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from enum import Enum, auto
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from pathlib import Path

    from azure.servicebus import ServiceBusReceivedMessage
    from azure.servicebus.aio import ServiceBusReceiver


class Outcome(Enum):
    COMMITTED = auto()
    DUPLICATE = auto()
    RETRY = auto()
    INVALID = auto()


async def settle(
    receiver: ServiceBusReceiver,
    message: ServiceBusReceivedMessage,
    handle: Callable[[ServiceBusReceivedMessage], Awaitable[Outcome]],
) -> Outcome:
    """The handler owns the effect. Only this function may settle the delivery."""
    outcome = await handle(message)
    if outcome is Outcome.COMMITTED or outcome is Outcome.DUPLICATE:
        await receiver.complete_message(message)
    elif outcome is Outcome.RETRY:
        await receiver.abandon_message(message)
    elif outcome is Outcome.INVALID:
        await receiver.dead_letter_message(message, reason="InvalidPayload")
    else:
        raise ValueError("Expected an explicit processing outcome")
    return outcome


def record_scan(database: Path, operation_id: str, item: str) -> Outcome:
    """Count one item per business operation in a local file-backed SQLite database."""
    if not isinstance(operation_id, str) or not isinstance(item, str):
        raise TypeError("Decode the operation ID and item to text before recording a scan")
    if not operation_id.strip() or not item.strip():
        return Outcome.INVALID
    filename = os.fspath(database)
    if not isinstance(filename, str) or filename in ("", ":memory:") or filename.startswith("file:"):
        raise ValueError("Replay requires a persistent file path, not a SQLite URI or binary filename")

    # Reserve the writer before reading the starting quantity. Returning from the
    # context commits both changes, and any failed check rolls them both back.
    with closing(sqlite3.connect(filename, isolation_level=None)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS scans (operation_id TEXT PRIMARY KEY, item TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS totals (item TEXT PRIMARY KEY, quantity INTEGER NOT NULL)")

        def state() -> tuple[str | None, int | None]:
            return db.execute(
                "SELECT (SELECT item FROM scans WHERE operation_id = ?), (SELECT quantity FROM totals WHERE item = ?)",
                (operation_id, item),
            ).fetchone()

        previous, quantity = state()
        if previous is not None and previous != item:
            raise ValueError("Operation ID reused for a different item")
        if quantity is not None and (type(quantity) is not int or quantity < 1):
            raise RuntimeError("Invalid inventory total")
        if previous is not None:
            if quantity is None:
                raise RuntimeError("Recorded scan has no inventory total")
            return Outcome.DUPLICATE
        if quantity == 2**63 - 1:
            raise RuntimeError("Inventory total exceeds SQLite integer capacity")

        db.execute("INSERT INTO scans (operation_id, item) VALUES (?, ?)", (operation_id, item))
        db.execute(
            "INSERT INTO totals (item, quantity) VALUES (?, 1) ON CONFLICT(item) DO UPDATE SET quantity = quantity + 1",
            (item,),
        )
        # A nonzero row count cannot reveal a trigger that reverted the write.
        recorded, total = state()
        if recorded != item or type(total) is not int or total != (quantity or 0) + 1:
            raise RuntimeError("Scan marker or inventory total differs after the write")
        return Outcome.COMMITTED
