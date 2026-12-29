"""One receiver, one operation type and a permanent receipt per scoped key.

For a disposable SQLite database initialized with SCHEMA. The caller supplies
an authorized account and a stable operation ID, independent of delivery count.
A declined reservation is a final result for this ID. No remote calls occur.
"""

import sqlite3
from contextlib import closing
from pathlib import Path

SCHEMA = """
CREATE TABLE stock (
    account TEXT NOT NULL, sku TEXT NOT NULL,
    units INTEGER NOT NULL CHECK (units >= 0),
    PRIMARY KEY (account, sku)
);
CREATE TABLE receipts (
    account TEXT NOT NULL, operation TEXT NOT NULL,
    sku TEXT NOT NULL, units INTEGER NOT NULL CHECK (units > 0),
    accepted INTEGER NOT NULL CHECK (accepted IN (0, 1)),
    PRIMARY KEY (account, operation)
);
"""


def reserve(database: Path | str, account: str, operation: str, sku: str, units: int) -> bool:
    """Commit a reservation and its reply together, or replay the recorded reply."""
    if not all(isinstance(value, str) and value.strip() for value in (account, operation, sku)):
        raise ValueError("Account, operation and item must be nonempty strings")
    if type(units) is not int or not 1 <= units < 2**63:
        raise ValueError("Expected a positive SQLite integer quantity")

    # Acquire the writer slot before looking up the key. A busy database is
    # an infrastructure error, never a business decision. Closing rolls back
    # an uncommitted transaction, including a failed receipt insert.
    with closing(sqlite3.connect(database, isolation_level=None)) as db:
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute(
            "SELECT sku, units, accepted FROM receipts WHERE account = ? AND operation = ?",
            (account, operation),
        ).fetchone()
        if prior is not None:
            if prior[:2] != (sku, units):
                raise ValueError("Operation reused with a different request")
            accepted = bool(prior[2])
        else:
            change = db.execute(
                "UPDATE stock SET units = units - ? WHERE account = ? AND sku = ? AND units >= ?",
                (units, account, sku, units),
            )
            accepted = change.rowcount == 1
            db.execute(
                "INSERT INTO receipts (account, operation, sku, units, accepted) VALUES (?, ?, ?, ?, ?)",
                (account, operation, sku, units, accepted),
            )
        db.execute("COMMIT")
        return accepted
