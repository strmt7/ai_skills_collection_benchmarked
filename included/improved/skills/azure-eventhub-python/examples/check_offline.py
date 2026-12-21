"""Run with python -B check_offline.py in an environment with azure-eventhub."""

import asyncio
import unittest
from unittest.mock import AsyncMock, Mock, call

from azure.eventhub import EventData, EventDataBatch
from consume import on_event_batch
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
