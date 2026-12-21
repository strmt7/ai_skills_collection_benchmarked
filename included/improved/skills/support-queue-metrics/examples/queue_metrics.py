"""Count ticket transitions and first replies from complete, ordered ticket histories."""

from collections.abc import Iterable
from statistics import median


def measure(
    histories: Iterable[tuple[str, Iterable[tuple[int, str]]]], start: int, end: int
) -> dict[str, int | float | None]:
    """Summarize [start, end) using integer UTC seconds and one complete history per ticket.

    Each history starts with create. Further events are close, reopen or public
    human reply. The input order settles ties. Events from end onward have no
    bearing on this report. IDs and message content never appear in the output.
    """
    if type(start) is not int or type(end) is not int or start >= end:
        raise ValueError("Expected an increasing window in whole seconds")
    seen: set[str] = set()
    delays: list[int] = []
    opening = created = reopened = closed = closing = resolved = 0
    for ticket, events in histories:
        if not isinstance(ticket, str) or not ticket.strip() or ticket in seen:
            raise ValueError("Expected one history per distinct nonblank ticket ID")
        seen.add(ticket)
        born: int | None = None
        previous: int | None = None
        first_reply: int | None = None
        last_close: int | None = None
        active = False
        for at, event in events:
            if type(at) is not int or (previous is not None and at < previous):
                raise ValueError("Events must be ordered by whole seconds")
            if at >= start and previous is not None and previous < start:
                opening += active
            previous = at
            if at >= end:
                continue
            if born is None:
                if event != "create":
                    raise ValueError("Missing creation event")
                born = at
                active = True
                created += at >= start
            elif event == "reply":
                if first_reply is None:
                    first_reply = at
            elif event == "close" and active:
                active = False
                last_close = at
                closed += at >= start
            elif event == "reopen" and not active:
                active = True
                reopened += at >= start
            else:
                raise ValueError("Unknown event or invalid ticket transition")
        if previous is None:
            raise ValueError("Empty ticket history")
        if born is None:
            continue
        if previous < start:
            opening += active
        closing += active
        resolved += not active and last_close is not None and last_close >= start
        if born >= start and first_reply is not None:
            delays.append(first_reply - born)
    return {
        "opening_backlog": opening,
        "created": created,
        "reopens": reopened,
        "closes": closed,
        "closing_backlog": closing,
        "distinct_closed_at_end_with_close_in_window": resolved,
        "new_answered": len(delays),
        "new_unanswered": created - len(delays),
        "new_answered_median_seconds": median(delays) if delays else None,
    }
