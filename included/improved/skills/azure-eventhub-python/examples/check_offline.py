"""Run with python -B check_offline.py in an environment with azure-eventhub."""

import asyncio
import unittest
from unittest.mock import AsyncMock, Mock, call

from azure.eventhub import EventData, EventDataBatch, PartitionContext
from azure.eventhub.aio import PartitionContext as AsyncPartitionContext
from consume import on_event, on_event_batch
from send import send_bodies


def encoded_limit(*bodies: str, **route: str) -> int:
    batch = EventDataBatch(partition_key=route.get("partition_key"), partition_id=route.get("partition_id"))
    for body in bodies:
        batch.add(EventData(body))
    return batch.size_in_bytes


class BatchingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.producer = Mock()
        self.limit = encoded_limit("a")
        self.producer.create_batch.side_effect = lambda **route: EventDataBatch(max_size_in_bytes=self.limit, **route)

    def test_exact_fit_and_rollover(self) -> None:
        for route in ({}, {"partition_key": "tenant"}, {"partition_id": "0"}):
            with self.subTest(route=route):
                self.producer.reset_mock()
                self.limit = encoded_limit("ü", "é", **route)
                bodies: list[str | bytes] = ["ü", "é", b"42"]
                send_bodies(self.producer, iter(bodies), **route)
                self.assertEqual(
                    self.producer.create_batch.call_args_list,
                    [call(partition_key=route.get("partition_key"), partition_id=route.get("partition_id"))] * 2,
                )
                batches = [item.args[0] for item in self.producer.send_batch.call_args_list]
                self.assertEqual([len(batch) for batch in batches], [2, 1])
                self.assertEqual(batches[0].size_in_bytes, self.limit)

    def test_route_types_before_consumption(self) -> None:
        for route in ({"partition_id": 0}, {"partition_key": False}, {"partition_key": b"tenant"}):
            with self.subTest(route=route):
                bodies = iter(["pending"])
                with self.assertRaises(TypeError):
                    send_bodies(self.producer, bodies, **route)
                self.assertEqual(next(bodies), "pending")
                self.assertFalse(self.producer.mock_calls)

    def test_empty_input(self) -> None:
        send_bodies(self.producer, [])
        self.assertEqual(self.producer.mock_calls, [])

    def test_invalid_route(self) -> None:
        with self.assertRaises(ValueError):
            send_bodies(self.producer, ["a"], partition_key="a", partition_id="0")
        self.assertEqual(self.producer.mock_calls, [])

    def test_oversize_first_or_after_valid_body(self) -> None:
        for prefix in ([], ["a"]):
            with self.subTest(prefix=prefix), self.assertRaises(ValueError):
                send_bodies(self.producer, [*prefix, "ab"])
        self.producer.send_batch.assert_not_called()

    def test_failure_after_one_send(self) -> None:
        self.producer.send_batch.side_effect = [None, TimeoutError()]
        with self.assertRaises(TimeoutError):
            send_bodies(self.producer, ["a", "b", "c"])
        self.assertEqual(self.producer.send_batch.call_count, 2)


class CheckpointTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_contexts_store_the_confirmed_position(self) -> None:
        first, last = EventData("first"), EventData("last")
        for event, number, offset in ((first, 41, b"8601"), (last, 42, b"9001")):
            event.raw_amqp_message.annotations = {b"x-opt-sequence-number": number, b"x-opt-offset": offset}
        expected = {
            "fully_qualified_namespace": "example.invalid",
            "eventhub_name": "orders",
            "consumer_group": "reader",
            "partition_id": "0",
            "sequence_number": 42,
            "offset": "9001",
        }
        store = Mock()
        context = PartitionContext("example.invalid", "orders", "reader", "0", store)
        on_event(context, last, commit=Mock(return_value=True))
        store.update_checkpoint.assert_called_once_with(expected)

        async_store = AsyncMock()
        async_context = AsyncPartitionContext("example.invalid", "orders", "reader", "0", async_store)
        sink = AsyncMock(side_effect=[True, False, True, True])
        with self.assertRaises(RuntimeError):
            await on_event_batch(async_context, [first, last], commit=sink)
        async_store.update_checkpoint.assert_not_called()
        await on_event_batch(async_context, [first, last], commit=sink)
        async_store.update_checkpoint.assert_awaited_once_with(expected)

    async def test_mixed_contexts_rejected_before_delivery(self) -> None:
        store, async_store = Mock(), AsyncMock()
        context = PartitionContext("example.invalid", "orders", "reader", "0", store)
        async_context = AsyncPartitionContext("example.invalid", "orders", "reader", "0", async_store)
        sync_sink, async_sink = Mock(return_value=True), AsyncMock(return_value=True)
        event = EventData("one")
        with self.assertRaises(TypeError):
            on_event(async_context, event, commit=sync_sink)
        with self.assertRaises(TypeError):
            await on_event_batch(context, [event], commit=async_sink)
        for operation in (sync_sink, async_sink, store.update_checkpoint, async_store.update_checkpoint):
            operation.assert_not_called()

    async def test_list_reuse_during_first_write(self) -> None:
        original = [EventData(body) for body in ("41", "42", "43")]
        batch = original.copy()
        context = AsyncMock()
        written = []

        async def commit(_context: object, event: EventData) -> bool:
            written.append(event.body_as_str())
            if len(written) == 1:
                asyncio.get_running_loop().call_soon(batch.clear)
                await asyncio.sleep(0)
            return True

        await on_event_batch(context, batch, commit=commit)
        self.assertEqual(batch, [])
        self.assertEqual(written, ["41", "42", "43"])
        context.update_checkpoint.assert_awaited_once_with(original[-1])


if __name__ == "__main__":
    unittest.main()
