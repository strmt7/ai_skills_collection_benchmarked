"""Run with python -B examples/check_offline.py after installing azure-servicebus."""

import asyncio
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import AsyncMock, Mock, create_autospec

from azure.servicebus import ServiceBusReceiveMode, ServiceBusSubQueue
from azure.servicebus.aio import ServiceBusClient, ServiceBusReceiver
from azure.servicebus.aio.management import ServiceBusAdministrationClient
from delivery import Outcome, record_scan
from queue_ops import dead_letter_count, receive_one, sample_reasons


class QueueChecks(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.client = create_autospec(ServiceBusClient, instance=True)
        self.receiver = create_autospec(ServiceBusReceiver, instance=True)
        self.client.get_queue_receiver.return_value = self.receiver
        self.receiver.__aenter__.return_value = self.receiver

    async def test_idle(self) -> None:
        self.receiver.receive_messages.return_value = []
        handle = AsyncMock()
        self.assertIsNone(await receive_one(self.client, "scans", handle))
        self.client.get_queue_receiver.assert_called_once_with(
            queue_name="scans", receive_mode=ServiceBusReceiveMode.PEEK_LOCK, prefetch_count=0
        )
        self.receiver.receive_messages.assert_awaited_once_with(max_message_count=1, max_wait_time=5)
        handle.assert_not_called()
        self.receiver.__aexit__.assert_awaited_once()

    async def test_redelivery_after_uncertain_completion(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "inventory.sqlite"
            self.receiver.receive_messages.side_effect = [[Mock()], [Mock()]]
            self.receiver.complete_message.side_effect = [TimeoutError(), None]

            async def handle(_message: object) -> Outcome:
                return await asyncio.to_thread(record_scan, database, "scan-86", "pear")

            with self.assertRaises(TimeoutError):
                await receive_one(self.client, "scans", handle)
            self.receiver.__aexit__.assert_awaited_once()
            self.receiver.abandon_message.assert_not_called()
            self.receiver.dead_letter_message.assert_not_called()
            self.assertIs(await receive_one(self.client, "scans", handle), Outcome.DUPLICATE)
            self.assertEqual(self.receiver.complete_message.await_count, 2)
            with closing(sqlite3.connect(database)) as db:
                self.assertEqual(db.execute("SELECT item, quantity FROM totals").fetchall(), [("pear", 1)])

    async def test_read_only_inspection(self) -> None:
        admin = create_autospec(ServiceBusAdministrationClient, instance=True)
        for count in (None, 0, 40):
            admin.get_queue_runtime_properties.return_value = Mock(dead_letter_message_count=count)
            self.assertEqual(await dead_letter_count(admin, "scans"), count)
        self.receiver.peek_messages.return_value = [Mock(dead_letter_reason="InvalidPayload")]
        self.assertEqual(await sample_reasons(self.client, "scans"), ["InvalidPayload"])
        self.client.get_queue_receiver.assert_called_once_with(
            queue_name="scans", sub_queue=ServiceBusSubQueue.DEAD_LETTER
        )
        self.receiver.peek_messages.assert_awaited_once_with(max_message_count=10, timeout=5)
        self.receiver.receive_messages.assert_not_called()
        self.receiver.complete_message.assert_not_called()
        self.receiver.__aexit__.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
