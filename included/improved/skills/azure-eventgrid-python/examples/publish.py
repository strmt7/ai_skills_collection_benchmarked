"""Publish one bounded batch from an outbox using a caller-owned credential."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from azure.core.credentials import TokenCredential
from azure.core.messaging import CloudEvent
from azure.eventgrid import EventGridPublisherClient


@dataclass(frozen=True)
class Record:
    source: str
    event_id: str
    event_type: str
    occurred: datetime
    data: dict[str, object]


def publish_batch(
    endpoint: str,
    credential: TokenCredential,
    records: Sequence[Record],
    *,
    namespace_topic: str | None = None,
) -> None:
    """Send CloudEvents once. The caller retains the original records for reconciliation."""
    if namespace_topic is not None and not namespace_topic.strip():
        raise ValueError("A namespace topic must be nonempty")
    seen: set[tuple[str, str]] = set()
    events = []
    for record in records:
        if not all(field.strip() for field in (record.source, record.event_id, record.event_type)):
            raise ValueError("Expected source, event ID and type")
        if record.occurred.utcoffset() is None:
            raise ValueError("Expected a time zone for the occurrence")
        key = (record.source, record.event_id)
        if key in seen:
            raise ValueError("Duplicate event identity in batch")
        seen.add(key)
        events.append(
            CloudEvent(
                source=record.source,
                id=record.event_id,
                type=record.event_type,
                time=record.occurred.astimezone(UTC),
                datacontenttype="application/json",
                data=record.data,
            )
        )
    if events:
        with EventGridPublisherClient(endpoint, credential, namespace_topic=namespace_topic) as client:
            client.send(events)
