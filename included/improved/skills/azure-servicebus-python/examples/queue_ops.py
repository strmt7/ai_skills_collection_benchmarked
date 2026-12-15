"""Async queue operations. Supply an open client and a durable handler."""

from collections.abc import Awaitable, Callable

from azure.servicebus import ServiceBusReceivedMessage, ServiceBusReceiveMode, ServiceBusSubQueue
from azure.servicebus.aio import ServiceBusClient
from azure.servicebus.aio.management import ServiceBusAdministrationClient
from delivery import Outcome, settle


async def receive_one(
    client: ServiceBusClient, queue: str, handle: Callable[[ServiceBusReceivedMessage], Awaitable[Outcome]]
) -> Outcome | None:
    """Process one delivery from a non-session queue, or return None on idle."""
    async with client.get_queue_receiver(
        queue_name=queue, receive_mode=ServiceBusReceiveMode.PEEK_LOCK, prefetch_count=0
    ) as receiver:
        messages = await receiver.receive_messages(max_message_count=1, max_wait_time=5)
        if not messages:
            return None
        return await settle(receiver, messages[0], handle)


async def dead_letter_count(admin: ServiceBusAdministrationClient, queue: str) -> int | None:
    """Preserve an unavailable queue count as None."""
    properties = await admin.get_queue_runtime_properties(queue)
    return properties.dead_letter_message_count


async def sample_reasons(client: ServiceBusClient, queue: str) -> list[str | None]:
    """Inspect at most ten reasons without locking or removing any messages."""
    async with client.get_queue_receiver(queue_name=queue, sub_queue=ServiceBusSubQueue.DEAD_LETTER) as receiver:
        messages = await receiver.peek_messages(max_message_count=10, timeout=5)
        return [message.dead_letter_reason for message in messages]
