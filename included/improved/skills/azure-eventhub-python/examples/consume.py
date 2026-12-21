"""Sequential delivery within one partition. Bind the sink with functools.partial."""

from __future__ import annotations

from inspect import isawaitable, iscoroutine, iscoroutinefunction
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from azure.eventhub import EventData, PartitionContext
    from azure.eventhub.aio import PartitionContext as AsyncPartitionContext


def _sync_call(operation: Callable[..., object], *args: object) -> object:
    """A wrapper can return a coroutine even when it looks synchronous."""
    result = operation(*args)
    if isawaitable(result):
        if iscoroutine(result):
            result.close()
        raise TypeError("Expected a synchronous operation")
    return result


def on_event(
    context: PartitionContext,
    event: EventData | None,
    *,
    commit: Callable[[PartitionContext, EventData], bool],
) -> None:
    """Return True from commit only after a durable write or a verified duplicate."""
    if event is None:
        return
    checkpoint = context.update_checkpoint
    if iscoroutinefunction(checkpoint) or iscoroutinefunction(commit):
        raise TypeError("Use a synchronous partition context and sink")
    if _sync_call(commit, context, event) is not True:
        raise RuntimeError("Sink did not confirm the event")
    _sync_call(checkpoint, event)


async def on_event_batch(
    context: AsyncPartitionContext,
    events: list[EventData],
    *,
    commit: Callable[[AsyncPartitionContext, EventData], Awaitable[bool]],
) -> None:
    """One checkpoint after the whole batch. A failed prefix can replay."""
    # A caller can reuse the list while the sink is suspended.
    batch = tuple(events)
    if not batch:
        return
    checkpoint = context.update_checkpoint
    if not iscoroutinefunction(checkpoint):
        raise TypeError("Use an async partition context for batch delivery")
    for event in batch:
        if await commit(context, event) is not True:
            raise RuntimeError("Sink did not confirm the event")
    await checkpoint(batch[-1])
