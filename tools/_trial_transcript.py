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


def _token_suffix(text: str, position: int) -> str:
    """Supply a syntax probe for the unfinished token at the decoder's error offset."""
    if text[position] == '"':
        # The n also finishes a pending backslash as a newline escape.
        return 'n"'
    # Some decoders point at the u even when all four hex digits are present.
    # No other partial token needs more than these five characters.
    if len(text) - position > 5:
        return ""
    tail = text[position:]
    if tail.startswith("u"):
        return "0" * (5 - len(tail)) + '"'
    if tail in {"-", ".", "e", "E", "e+", "e-", "E+", "E-"}:
        return "0"
    for word in ("true", "false", "null"):
        if word.startswith(tail):
            return word[len(tail) :]
    return ""


def _interrupted_object(error: json.JSONDecodeError) -> bool:
    """Check whether the decoder stopped inside a possible final JSON object.

    A partial token gets one syntax probe. It must move the failure all the
    way to the new end of input. No probe bytes become part of the evidence.
    """
    text = error.doc
    if not text.lstrip(" \t").startswith("{"):
        return False
    if error.pos == len(text):
        return True
    suffix = _token_suffix(text, error.pos)
    if not suffix:
        return False
    try:
        strict_json(text + suffix)
    except json.JSONDecodeError as probe:
        return probe.pos == len(probe.doc)
    except ValueError:
        return False
    return False


def parse_events(raw: bytes, *, allow_truncated_final: bool = False) -> list[dict[str, Any]]:
    """Parse validated native client events in emitted order.

    Parameters
    ----------
    raw : bytes
        UTF-8 JSON Lines transcript from the native client.
    allow_truncated_final : bool
        For interrupted runs only, omit an unfinished final JSON object
        without a line terminator. Complete records still require validation.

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
        partial = allow_truncated_final and index == len(lines) - 1 and not line.endswith((b"\n", b"\r"))
        try:
            text = line.decode("utf-8")
        except UnicodeDecodeError as exc:
            if not partial or exc.reason != "unexpected end of data":
                raise ValueError("transcript is not UTF-8") from exc
            # A cut scalar is legal only in an open string. A placeholder
            # cannot finish that string or turn a broken token into a value.
            text = line[: exc.start].decode("utf-8") + "\ufffd"
        try:
            event = strict_json(text)
        except json.JSONDecodeError as exc:
            if partial and _interrupted_object(exc):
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
