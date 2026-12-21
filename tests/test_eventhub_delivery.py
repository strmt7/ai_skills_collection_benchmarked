"""Exercise the portable callbacks and ordered sends without an Azure dependency."""

import asyncio
import inspect
import runpy
import sys
from pathlib import Path
from unittest.mock import AsyncMock, Mock, call, patch

import pytest

EXAMPLES = Path(__file__).resolve().parents[1] / "included/improved/skills/azure-eventhub-python/examples"


@pytest.mark.parametrize("confirmation", [True, False, None, 1, "yes"])
def test_checkpoint_requires_explicit_confirmation(confirmation: object) -> None:
    handler = runpy.run_path(str(EXAMPLES / "consume.py"))["on_event"]
    log = Mock()
    log.commit.return_value = confirmation
    context = log.context
    handler(context, None, commit=log.commit)
    assert log.mock_calls == []
    event = object()
    if confirmation is True:
        handler(context, event, commit=log.commit)
        assert log.mock_calls == [call.commit(context, event), call.context.update_checkpoint(event)]
    else:
        with pytest.raises(RuntimeError, match="confirm"):
            handler(context, event, commit=log.commit)
        assert log.mock_calls == [call.commit(context, event)]


@pytest.mark.parametrize("failure", ["sink", "checkpoint"])
def test_consumer_propagates_failures_without_retrying(failure: str) -> None:
    handler = runpy.run_path(str(EXAMPLES / "consume.py"))["on_event"]
    commit = Mock(return_value=True)
    context = Mock()
    failing = commit if failure == "sink" else context.update_checkpoint
    failing.side_effect = TimeoutError(failure)
    with pytest.raises(TimeoutError, match=failure):
        handler(context, "item", commit=commit)
    commit.assert_called_once_with(context, "item")
    assert context.update_checkpoint.call_count == int(failure == "checkpoint")


@pytest.mark.parametrize("failure", ["reject", "cancel", "checkpoint", "none"])
def test_sequential_batch_progress(failure: str) -> None:
    handler = runpy.run_path(str(EXAMPLES / "consume.py"))["on_event_batch"]
    context = AsyncMock()
    commit = AsyncMock(return_value=True)
    asyncio.run(handler(context, [], commit=commit))
    commit.assert_not_called()
    context.update_checkpoint.assert_not_called()
    items = ["first", "middle", "last"]
    if failure in ("reject", "cancel"):
        commit.side_effect = [True, False if failure == "reject" else asyncio.CancelledError()]
        with pytest.raises(RuntimeError if failure == "reject" else asyncio.CancelledError):
            asyncio.run(handler(context, items, commit=commit))
        assert commit.await_args_list == [call(context, item) for item in items[:2]]
        context.update_checkpoint.assert_not_called()
        return
    if failure == "checkpoint":
        context.update_checkpoint.side_effect = TimeoutError()
        with pytest.raises(TimeoutError):
            asyncio.run(handler(context, items, commit=commit))
    else:
        asyncio.run(handler(context, items, commit=commit))
    assert commit.await_args_list == [call(context, item) for item in items]
    context.update_checkpoint.assert_awaited_once_with(items[-1])


@pytest.mark.parametrize("replacement", [["42", "43"], ["90"], ["41", "42", "43", "90"], []])
def test_batch_membership_is_fixed_before_the_first_await(replacement: list[str]) -> None:
    handler = runpy.run_path(str(EXAMPLES / "consume.py"))["on_event_batch"]
    items = ["41", "42", "43"]
    context = AsyncMock()
    effects = []

    async def commit(_context: object, event: str) -> bool:
        effects.append(event)
        if len(effects) == 1:
            asyncio.get_running_loop().call_soon(items.__setitem__, slice(None), replacement)
            await asyncio.sleep(0)
        return True

    asyncio.run(handler(context, items, commit=commit))
    assert items == replacement
    assert effects == ["41", "42", "43"]
    context.update_checkpoint.assert_awaited_once_with("43")


class _Batch(list[bytes]):
    def add(self, event: bytes) -> None:
        if sum(map(len, self)) + len(event) > 5:
            raise ValueError("capacity")
        self.append(event)


@pytest.mark.parametrize("length", [0, 1, 2, 9, 127])
def test_one_shot_stream_keeps_order_across_rollovers(length: int) -> None:
    with patch.dict(sys.modules, {"azure.eventhub": Mock(EventData=bytes)}):
        send = runpy.run_path(str(EXAMPLES / "send.py"))["send_bodies"]
    producer = Mock()
    producer.create_batch.side_effect = lambda **kwargs: _Batch()
    payloads = [bytes([index]) * (index % 5 + 1) for index in range(length)]
    send(producer, iter(payloads), partition_key="tenant")
    batches = [item.args[0] for item in producer.send_batch.call_args_list]
    assert all(batches)
    assert [event for batch in batches for event in batch] == payloads
    assert producer.create_batch.call_args_list == [call(partition_id=None, partition_key="tenant")] * len(batches)


@pytest.mark.parametrize("operation", ["commit", "checkpoint"])
def test_sync_delivery_closes_unexpected_coroutines(operation: str) -> None:
    handler = runpy.run_path(str(EXAMPLES / "consume.py"))["on_event"]
    context = Mock()
    commit = Mock(return_value=True)

    async def deferred() -> bool:
        return True

    pending = deferred()
    try:
        target = commit if operation == "commit" else context.update_checkpoint
        target.return_value = pending
        with pytest.raises(TypeError, match="synchronous"):
            handler(context, object(), commit=commit)
        assert inspect.getcoroutinestate(pending) == inspect.CORO_CLOSED
        assert context.update_checkpoint.call_count == int(operation == "checkpoint")
    finally:
        pending.close()


def test_async_sink_cannot_enter_synchronous_delivery() -> None:
    handler = runpy.run_path(str(EXAMPLES / "consume.py"))["on_event"]
    context, commit = Mock(), AsyncMock(return_value=True)
    with pytest.raises(TypeError, match="synchronous"):
        handler(context, object(), commit=commit)
    commit.assert_not_called()
    context.update_checkpoint.assert_not_called()
