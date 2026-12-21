"""Publish one bounded batch from an outbox using a caller-owned credential."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from math import isfinite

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


def _text(value: object) -> str:
    if type(value) is not str:
        raise ValueError("Expected a JSON string")
    value.encode("utf-8")
    return value


def _snapshot(value: object) -> object:
    """Copy JSON containers without letting either SDK serializer coerce values or keys."""
    if type(value) is dict:
        return {_text(key): _snapshot(item) for key, item in value.items()}
    if type(value) is list:
        return [_snapshot(item) for item in value]
    if type(value) is str:
        return _text(value)
    if value is None or type(value) in (bool, int) or (type(value) is float and isfinite(value)):
        return value
    raise ValueError("Expected JSON data with finite numbers")


def publish_batch(
    endpoint: str,
    credential: TokenCredential,
    records: Sequence[Record],
    *,
    namespace_topic: str | None = None,
) -> None:
    """Send CloudEvents once. The caller retains the original records for reconciliation."""
    if namespace_topic is not None and not _text(namespace_topic).strip():
        raise ValueError("A namespace topic must be nonempty")
    seen: set[tuple[str, str]] = set()
    events = []
    for record in records:
        if not all(_text(field).strip() for field in (record.source, record.event_id, record.event_type)):
            raise ValueError("Expected source, event ID and type")
        if record.occurred.utcoffset() is None:
            raise ValueError("Expected a time zone for the occurrence")
        key = (record.source, record.event_id)
        if key in seen:
            raise ValueError("Duplicate event identity in batch")
        seen.add(key)
        if type(record.data) is not dict:
            raise ValueError("Expected a JSON object for event data")
        try:
            data = _snapshot(record.data)
        except RecursionError as exc:
            raise ValueError("Cyclic or excessively nested event data") from exc
        events.append(
            CloudEvent(
                source=record.source,
                id=record.event_id,
                type=record.event_type,
                time=record.occurred.astimezone(UTC),
                datacontenttype="application/json",
                data=data,
            )
        )
    if events:
        with EventGridPublisherClient(endpoint, credential, namespace_topic=namespace_topic) as client:
            client.send(events)
