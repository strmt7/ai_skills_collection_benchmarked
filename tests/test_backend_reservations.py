"""Receiver controls for two independent commit boundaries, using temporary databases only."""

from __future__ import annotations

import runpy
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier

import pytest

REFERENCE = (
    Path(__file__).resolve().parents[1] / "included/improved/skills/backend-patterns-current/references/reservations.py"
)


@pytest.fixture
def receiver(tmp_path: Path) -> Path:
    path = tmp_path / "inventory.sqlite"
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        db.executescript(runpy.run_path(str(REFERENCE))["SCHEMA"])
        db.executemany("INSERT INTO stock VALUES (?, ?, ?)", [("north", "box", 5), ("south", "box", 5)])
    return path


def balances(path: Path) -> list[int]:
    with closing(sqlite3.connect(path)) as db:
        return [row[0] for row in db.execute("SELECT units FROM stock ORDER BY account")]


def test_receiver_commits_before_worker_can_record_reply(receiver: Path, tmp_path: Path) -> None:
    # A worker exits after reservation, before it records the reply in the separate queue.
    sender = tmp_path / "queue.sqlite"
    with closing(sqlite3.connect(sender, isolation_level=None)) as queue:
        queue.execute("CREATE TABLE jobs (operation TEXT PRIMARY KEY, generation INTEGER, done INTEGER)")
        queue.execute("INSERT INTO jobs VALUES ('shipment', 1, 0)")
        worker = """
import runpy, sys
reserve = runpy.run_path(sys.argv[1])["reserve"]
accepted = reserve(sys.argv[2], "north", sys.argv[3], "box", 2)
raise SystemExit(73 if accepted else 74)
"""
        (key,) = queue.execute("SELECT operation FROM jobs WHERE done = 0").fetchone()
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-c", worker, str(REFERENCE), str(receiver), key],
            check=False,
            timeout=30,
        )
        assert result.returncode == 73
        assert balances(receiver) == [3, 5]
        queue.execute("UPDATE jobs SET generation = 2 WHERE done = 0")
        operation, generation = queue.execute("SELECT operation, generation FROM jobs WHERE done = 0").fetchone()
        reserve = runpy.run_path(str(REFERENCE))["reserve"]
        assert reserve(receiver, "north", operation, "box", 2) is True
        assert queue.execute("UPDATE jobs SET done = 1 WHERE generation = 1").rowcount == 0
        assert queue.execute("UPDATE jobs SET done = 1 WHERE generation = ?", (generation,)).rowcount == 1
        assert balances(receiver) == [3, 5]


def test_scope_and_intent_are_independent(receiver: Path) -> None:
    reserve = runpy.run_path(str(REFERENCE))["reserve"]
    assert reserve(receiver, "north", "a", "box", 2)
    for sku, units in [("crate", 2), ("box", 1)]:
        with pytest.raises(ValueError, match="different"):
            reserve(receiver, "north", "a", sku, units)
    assert reserve(receiver, "south", "a", "box", 2)
    assert reserve(receiver, "north", "b", "box", 2)
    assert balances(receiver) == [1, 3]


def test_decline_is_terminal_for_one_operation(receiver: Path) -> None:
    reserve = runpy.run_path(str(REFERENCE))["reserve"]
    assert reserve(receiver, "north", "a", "box", 6) is False
    with closing(sqlite3.connect(receiver, isolation_level=None)) as db:
        db.execute("UPDATE stock SET units = 7 WHERE account = 'north'")
    assert reserve(receiver, "north", "a", "box", 6) is False
    assert reserve(receiver, "north", "b", "box", 6) is True
    assert balances(receiver) == [1, 5]


def test_receipt_write_failure_rolls_back_inventory(receiver: Path) -> None:
    reserve = runpy.run_path(str(REFERENCE))["reserve"]
    with closing(sqlite3.connect(receiver, isolation_level=None)) as db:
        db.execute("CREATE TRIGGER fail BEFORE INSERT ON receipts BEGIN SELECT RAISE(ABORT, 'no receipt'); END")
        with pytest.raises(sqlite3.IntegrityError, match="no receipt"):
            reserve(receiver, "north", "a", "box", 3)
        assert balances(receiver) == [5, 5]
        db.execute("DROP TRIGGER fail")
    assert reserve(receiver, "north", "a", "box", 3) is True
    assert balances(receiver) == [2, 5]


@pytest.mark.parametrize("second_key", ["same", "other"])
def test_competing_deliveries_use_distinct_connections(receiver: Path, second_key: str) -> None:
    reserve = runpy.run_path(str(REFERENCE))["reserve"]
    start = Barrier(2, timeout=15)

    def send(key: str) -> bool:
        start.wait()
        return reserve(receiver, "north", key, "box", 4)

    with ThreadPoolExecutor(max_workers=2) as workers:
        outcomes = list(workers.map(send, ["same", second_key]))
    assert sorted(outcomes) == [second_key == "same", True]
    assert balances(receiver) == [1, 5]


@pytest.mark.parametrize("units", [0, -1, 1.5, True, 2**63])
def test_bad_quantity_leaves_no_receipt(receiver: Path, units: object) -> None:
    reserve = runpy.run_path(str(REFERENCE))["reserve"]
    with pytest.raises(ValueError):
        reserve(receiver, "north", "a", "box", units)
    assert reserve(receiver, "north", "a", "box", 1) is True
    assert balances(receiver) == [4, 5]
