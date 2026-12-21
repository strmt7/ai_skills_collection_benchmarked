"""Process one received message when the work fits within one renewal."""

from collections.abc import Callable
from inspect import iscoroutine

from azure.storage.queue import QueueClient, QueueMessage


def _commit_sync(commit: Callable[[QueueMessage], object], message: QueueMessage) -> None:
    result = commit(message)
    if result is not None:
        if iscoroutine(result):
            result.close()
        raise TypeError("commit must finish synchronously and return None")


def process_received(
    queue: QueueClient, message: QueueMessage, commit: Callable[[QueueMessage], None], *, visibility_seconds: int
) -> None:
    """The callback must return None after durable, idempotent work or raise."""
    if type(visibility_seconds) is not int or visibility_seconds <= 0:
        raise ValueError("Expected a positive whole number of seconds")
    current = queue.update_message(message, visibility_timeout=visibility_seconds)
    # Keep acknowledgement independent of the mutable object passed to the callback.
    message_id, receipt = current.id, current.pop_receipt
    if not message_id or not receipt:
        raise ValueError("Renewal did not provide a message ID and pop receipt")
    _commit_sync(commit, current)
    queue.delete_message(message_id, pop_receipt=receipt)
