"""Exercise settlement and the durable replay example without cloud dependencies."""

import asyncio
import runpy
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import AsyncMock, Mock, call

import pytest

DELIVERY = Path(__file__).resolve().parents[1] / "included/improved/skills/azure-servicebus-python/examples/delivery.py"
api = runpy.run_path(str(DELIVERY))
settle = api["settle"]
record_scan = api["record_scan"]
Outcome = api["Outcome"]


def _receiver() -> Mock:
    return Mock(complete_message=AsyncMock(), abandon_message=AsyncMock(), dead_letter_message=AsyncMock())


@pytest.mark.parametrize(
    ("decision", "method"),
    [
        (Outcome.COMMITTED, "complete_message"),
        (Outcome.DUPLICATE, "complete_message"),
        (Outcome.RETRY, "abandon_message"),
        (Outcome.INVALID, "dead_letter_message"),
    ],
)
@pytest.mark.parametrize("uncertain", [False, True])
def test_one_settlement_per_delivery(decision: object, method: str, uncertain: bool) -> None:
    receiver = _receiver()
    message = object()

    async def handle(delivery: object) -> object:
        assert delivery is message
        assert receiver.mock_calls == []
        return decision

    operation = getattr(receiver, method)
    if uncertain:
        operation.side_effect = TimeoutError()
        with pytest.raises(TimeoutError):
            asyncio.run(settle(receiver, message, handle))
    else:
        assert asyncio.run(settle(receiver, message, handle)) is decision
    kwargs = {"reason": "InvalidPayload"} if decision is Outcome.INVALID else {}
    operation.assert_awaited_once_with(message, **kwargs)
    assert receiver.mock_calls == [getattr(call, method)(message, **kwargs)]


@pytest.mark.parametrize("result", [None, True, 1, "COMMITTED"])
def test_ambiguous_result_leaves_delivery_unsettled(result: object) -> None:
    receiver = _receiver()
    with pytest.raises(ValueError, match="explicit"):
        asyncio.run(settle(receiver, object(), AsyncMock(return_value=result)))
    assert not receiver.mock_calls


@pytest.mark.parametrize("error", [TimeoutError, asyncio.CancelledError, RuntimeError])
def test_interrupted_work_never_settles(error: type[BaseException]) -> None:
    receiver = _receiver()
    with pytest.raises(error):
        asyncio.run(settle(receiver, object(), AsyncMock(side_effect=error)))
    assert not receiver.mock_calls


def test_replay_survives_reopen_and_rejects_conflicting_item(tmp_path: Path) -> None:
    db = tmp_path / "scans.db"
    assert record_scan(db, "01", "red") is Outcome.COMMITTED
    assert record_scan(db, "01", "red") is Outcome.DUPLICATE
    with pytest.raises(ValueError, match="different item"):
        record_scan(db, "01", "blue")
    assert record_scan(db, "02", "red") is Outcome.COMMITTED
    with closing(sqlite3.connect(db)) as check:
        assert check.execute("SELECT item, quantity FROM totals").fetchall() == [("red", 2)]


def test_failed_effect_rolls_back_deduplication_record(tmp_path: Path) -> None:
    db = tmp_path / "scans.db"
    record_scan(db, "01", "red")
    with closing(sqlite3.connect(db)) as check:
        check.execute("CREATE TRIGGER full BEFORE INSERT ON totals BEGIN SELECT RAISE(ABORT, 'no room'); END")
        with pytest.raises(sqlite3.IntegrityError, match="no room"):
            record_scan(db, "02", "blue")
        assert check.execute("SELECT operation_id FROM scans").fetchall() == [("01",)]
        check.execute("DROP TRIGGER full")
    assert record_scan(db, "02", "blue") is Outcome.COMMITTED


def test_two_workers_can_claim_one_operation_only_once(tmp_path: Path) -> None:
    db = tmp_path / "scans.db"
    with ThreadPoolExecutor(max_workers=2) as workers:
        futures = [workers.submit(record_scan, db, "01", "red") for _ in range(2)]
        outcomes = [future.result(timeout=10) for future in futures]
    assert set(outcomes) == {Outcome.COMMITTED, Outcome.DUPLICATE}
    with closing(sqlite3.connect(db)) as check:
        assert check.execute("SELECT quantity FROM totals").fetchall() == [(1,)]


def test_invalid_input_never_opens_the_store(tmp_path: Path) -> None:
    db = tmp_path / "scans.db"
    assert record_scan(db, " ", "tea") is Outcome.INVALID
    assert record_scan(db, "01", "") is Outcome.INVALID
    assert not db.exists()
    with pytest.raises(ValueError, match="persistent"):
        record_scan(Path(":memory:"), "01", "tea")
