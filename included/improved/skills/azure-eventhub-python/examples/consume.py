"""Sequential delivery within one partition. Bind the sink with functools.partial."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from azure.eventhub import EventData, PartitionContext
    from azure.eventhub.aio import PartitionContext as AsyncPartitionContext


def on_event(
    context: PartitionContext,
    event: EventData | None,
    *,
    commit: Callable[[PartitionContext, EventData], bool],
) -> None:
    """Return True from commit only after a durable write or a verified duplicate."""
    if event is None:
        return
    if commit(context, event) is not True:
        raise RuntimeError("Sink did not confirm the event")
    context.update_checkpoint(event)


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
    for event in batch:
        if await commit(context, event) is not True:
            raise RuntimeError("Sink did not confirm the event")
    await context.update_checkpoint(batch[-1])
