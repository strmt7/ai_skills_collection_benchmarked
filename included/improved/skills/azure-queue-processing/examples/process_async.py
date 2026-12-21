"""Handle one received Queue Storage message within a single renewal."""

from collections.abc import Awaitable, Callable
from inspect import iscoroutine

from azure.storage.queue import QueueMessage
from azure.storage.queue.aio import QueueClient


async def process_received(
    queue: QueueClient,
    message: QueueMessage,
    commit: Callable[[QueueMessage], Awaitable[None]],
    *,
    visibility_seconds: int,
) -> None:
    """Await the durable effect before deleting with the latest receipt."""
    if type(visibility_seconds) is not int or visibility_seconds <= 0:
        raise ValueError("Expected a positive whole number of seconds")
    current = await queue.update_message(message, visibility_timeout=visibility_seconds)
    message_id, receipt = current.id, current.pop_receipt
    if not message_id or not receipt:
        raise ValueError("Renewal did not provide a message ID and pop receipt")
    result = await commit(current)
    if result is not None:
        if iscoroutine(result):
            result.close()
        raise TypeError("commit must finish the work and return None")
    await queue.delete_message(message_id, pop_receipt=receipt)
