"""Run offline against the extracted examples. No credentials or broker required."""

from __future__ import annotations

import asyncio
import os
import runpy
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(os.environ.get("MESSAGING_SKILLS", "included/improved/skills")).resolve()
HUB = ROOT / "azure-eventhub-python/examples"
BUS = ROOT / "azure-servicebus-python/examples"
batch = runpy.run_path(str(HUB / "consume.py"))["on_event_batch"]
sink = runpy.run_path(str(BUS / "delivery.py"))
record, settle, Outcome = sink["record_scan"], sink["settle"], sink["Outcome"]


class Delivery(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.database = Path(folder.name) / "orders.db"

    def quantity(self):
        with closing(sqlite3.connect(self.database)) as con:
            return con.execute("SELECT item, quantity FROM totals ORDER BY item").fetchall()

    async def test_untyped_redelivery(self):
        first = ("17", "ticket")
        receiver = AsyncMock()

        async def handler(message):
            return record(self.database, *message)

        self.assertIs(await settle(receiver, first, handler), Outcome.COMMITTED)
        for delivery in ((b"17", "ticket"), ("18", b"ticket")):
            with self.subTest(delivery=delivery), self.assertRaises(TypeError):
                await settle(receiver, delivery, handler)
        self.assertEqual(self.quantity(), [("ticket", 1)])
        self.assertEqual(len(receiver.mock_calls), 1)
        receiver.complete_message.assert_awaited_once_with(first)

    async def test_replay_at_each_boundary(self):
        events = [("01", "tea"), ("02", "tea"), ("03", "coffee")]
        for failure in ("before", "after", "checkpoint", "cancel"):
            with self.subTest(failure=failure):
                self.database = self.database.with_name(failure + ".db")
                context = AsyncMock()
                visits = []

                async def apply(_, event, *, visits=visits, failure=failure):
                    visits.append(event)
                    if len(visits) == 2 and failure == "before":
                        raise TimeoutError
                    result = record(self.database, *event)
                    if len(visits) == 2 and failure in ("after", "cancel"):
                        raise asyncio.CancelledError if failure == "cancel" else TimeoutError
                    return result in (Outcome.COMMITTED, Outcome.DUPLICATE)

                if failure == "checkpoint":
                    context.update_checkpoint.side_effect = TimeoutError
                with self.assertRaises(asyncio.CancelledError if failure == "cancel" else TimeoutError):
                    await batch(context, events, commit=apply)
                if failure == "checkpoint":
                    context.update_checkpoint.assert_awaited_once_with(events[-1])
                    self.assertEqual(self.quantity(), [("coffee", 1), ("tea", 2)])
                else:
                    context.update_checkpoint.assert_not_called()
                    self.assertEqual(visits, events[:2])
                    self.assertEqual(self.quantity(), [("tea", 1 if failure == "before" else 2)])
                restarted = AsyncMock()
                await batch(restarted, events, commit=apply)
                restarted.update_checkpoint.assert_awaited_once_with(events[-1])
                self.assertEqual(self.quantity(), [("coffee", 1), ("tea", 2)])

    async def test_conflict_after_unknown_settlement(self):
        receiver = AsyncMock()
        receiver.complete_message.side_effect = TimeoutError

        async def accept(item):
            return record(self.database, "42", item)

        with self.assertRaises(TimeoutError):
            await settle(receiver, "ticket", accept)
        with self.assertRaises(ValueError):
            await settle(receiver, "different", accept)
        self.assertEqual(len(receiver.mock_calls), 1)
        receiver.complete_message.side_effect = None
        self.assertIs(await settle(receiver, "ticket", accept), Outcome.DUPLICATE)
        self.assertEqual(self.quantity(), [("ticket", 1)])
        self.assertEqual(receiver.complete_message.await_count, 2)
        self.assertEqual(len(receiver.mock_calls), 2)


class Routing(unittest.TestCase):
    def test_bad_route_before_first_read(self):
        with patch.dict(sys.modules, {"azure.eventhub": Mock()}):
            send = runpy.run_path(str(HUB / "send.py"))["send_bodies"]
        for route in (dict(partition_id=0), dict(partition_key=False), dict(partition_key=b"tenant")):
            with self.subTest(route=route):
                client = Mock()
                bodies = iter(["next"])
                with self.assertRaises(TypeError):
                    send(client, bodies, **route)
                self.assertEqual(next(bodies), "next")
                self.assertFalse(client.mock_calls)


if __name__ == "__main__":
    unittest.main()
