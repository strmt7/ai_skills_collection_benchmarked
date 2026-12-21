"""Finite sends through a caller-owned synchronous, non-buffered producer."""

from collections.abc import Iterable

from azure.eventhub import EventData, EventHubProducerClient


def send_bodies(
    producer: EventHubProducerClient,
    bodies: Iterable[str | bytes],
    *,
    partition_key: str | None = None,
    partition_id: str | None = None,
) -> None:
    """Keep one route per call. Earlier sends may have succeeded on failure."""
    if partition_id is not None and partition_key is not None:
        raise ValueError("Choose either a partition ID or a partition key")
    if any(value is not None and not isinstance(value, str) for value in (partition_id, partition_key)):
        raise TypeError("Partition IDs and keys must be text")
    if partition_key == "" or partition_id == "":
        raise ValueError("An empty route can silently change distribution")
    if isinstance(bodies, (str, bytes)):
        raise TypeError("Pass a sequence of bodies, even for one event")

    batch = None
    for body in bodies:
        if not isinstance(body, (str, bytes)):
            raise TypeError("Expected a text or binary event body")
        if batch is None:
            batch = producer.create_batch(partition_id=partition_id, partition_key=partition_key)
        event = EventData(body)
        try:
            batch.add(event)
        except ValueError:
            if len(batch) == 0:
                raise
            # Prove this body fits alone before flushing any pending work.
            fresh = producer.create_batch(partition_id=partition_id, partition_key=partition_key)
            fresh.add(EventData(body))
            producer.send_batch(batch)
            batch = fresh
    if batch is not None:
        producer.send_batch(batch)
