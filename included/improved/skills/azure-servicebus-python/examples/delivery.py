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

    with closing(sqlite3.connect(filename, isolation_level="IMMEDIATE")) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS scans (operation_id TEXT PRIMARY KEY, item TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS totals (item TEXT PRIMARY KEY, quantity INTEGER NOT NULL)")
        inserted = db.execute(
            "INSERT INTO scans VALUES (?, ?) ON CONFLICT(operation_id) DO NOTHING", (operation_id, item)
        )
        if inserted.rowcount == 0:
            previous = db.execute("SELECT item FROM scans WHERE operation_id = ?", (operation_id,)).fetchone()
            if previous != (item,):
                raise ValueError("Operation ID reused for a different item")
            return Outcome.DUPLICATE
        effect = db.execute(
            "INSERT INTO totals VALUES (?, 1) ON CONFLICT(item) DO UPDATE SET quantity = quantity + 1", (item,)
        )
        if effect.rowcount != 1:
            raise RuntimeError("The scan did not update exactly one inventory total")
        return Outcome.COMMITTED
