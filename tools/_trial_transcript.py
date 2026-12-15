"""Strict, shared parsing for recorded trial events and grader responses."""

from __future__ import annotations

import json
import math
from typing import Any


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _finite_float(value: str) -> float:
    # Standard exponents can overflow even when the token is valid JSON.
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("non-finite JSON number")
    return number


def strict_json(text: str | bytes | bytearray) -> Any:
    """Decode JSON with unique object keys and finite numeric values.

    Parameters
    ----------
    text : str, bytes, or bytearray
        JSON text or encoded input accepted by the standard library decoder.

    Returns
    -------
    Any
        Decoded JSON value.

    Raises
    ------
    ValueError
        If the input contains invalid syntax, duplicate keys, non-finite
        or overflowing numbers, or nesting beyond the parser limit.
    """

    try:
        return json.loads(
            text, object_pairs_hook=_unique_object, parse_constant=_finite_float, parse_float=_finite_float
        )
    except RecursionError as exc:
        raise ValueError("JSON nesting exceeds the parser limit") from exc


def parse_events(raw: bytes, *, allow_truncated_final: bool = False) -> list[dict[str, Any]]:
    """Parse validated native client events in emitted order.

    Parameters
    ----------
    raw : bytes
        UTF-8 JSON Lines transcript from the native client.
    allow_truncated_final : bool
        Accept a final incomplete JSON line without a line terminator.

    Returns
    -------
    list of dict
        Parsed events with valid completion, item and token usage records.

    Raises
    ------
    ValueError
        If an event is malformed or the transcript contains multiple turns
        marked complete.
    """
    lines = raw.splitlines(keepends=True)
    events: list[dict[str, Any]] = []
    for index, line in enumerate(lines):
        try:
            event = strict_json(line.decode("utf-8"))
        except UnicodeDecodeError as exc:
            raise ValueError("transcript is not UTF-8") from exc
        except json.JSONDecodeError as exc:
            if allow_truncated_final and index == len(lines) - 1 and not line.endswith((b"\n", b"\r")):
                break
            raise ValueError(f"transcript contains an invalid event on line {index + 1}") from exc
        except ValueError as exc:
            raise ValueError(f"transcript contains an invalid event on line {index + 1}") from exc
        if not isinstance(event, dict) or not isinstance(event.get("type"), str):
            raise ValueError(f"transcript contains a malformed event on line {index + 1}")
        if event["type"] == "item.completed" and not isinstance(event.get("item"), dict):
            raise ValueError(f"transcript contains a malformed completed item on line {index + 1}")
        usage = event.get("usage") if event["type"] == "turn.completed" else None
        if usage is not None and (
            not isinstance(usage, dict)
            or any(type(value) is not int or value < 0 for value in usage.values())
            or not {"input_tokens", "output_tokens"}.issubset(usage)
            or usage.get("cached_input_tokens", 0) > usage["input_tokens"]
        ):
            raise ValueError(f"transcript contains invalid usage on line {index + 1}")
        events.append(event)
    if sum(event["type"] == "turn.completed" for event in events) > 1:
        raise ValueError("transcript contains multiple completed turns")
    return events
