"""Measure one known service obligation with an inclusive deadline."""

from datetime import UTC, datetime, timedelta


def _utc(value: datetime) -> datetime:
    if value.utcoffset() is None:
        raise ValueError("An explicit time zone is required")
    return value.astimezone(UTC)


def assess(
    start: datetime,
    cutoff: datetime,
    target: timedelta,
    warning_percent: int,
    *,
    completed: datetime | None = None,
    excluded: tuple[tuple[datetime, datetime], ...] = (),
) -> tuple[str, timedelta]:
    """Return status and counted time after clipping and merging excluded intervals."""
    origin, end = _utc(start), _utc(cutoff)
    finish = None if completed is None else _utc(completed)
    if end < origin or (finish is not None and finish < origin):
        raise ValueError("Cutoff and completion must be at or after start")
    if target <= timedelta() or type(warning_percent) is not int or not 0 <= warning_percent <= 100:
        raise ValueError("Expected a positive target and an integer warning percentage from 0 to 100")

    done = finish is not None and finish <= end
    if finish is not None:
        end = min(end, finish)
    elapsed = end - origin
    cursor = origin
    for left, right in sorted((_utc(a), _utc(b)) for a, b in excluded):
        if right < left:
            raise ValueError("Reversed exclusion")
        first, last = max(left, cursor), min(right, end)
        if first < last:
            elapsed -= last - first
            cursor = last

    if done:
        return ("late" if elapsed > target else "met"), elapsed
    if elapsed > target:
        return "overdue", elapsed
    # Compare integer microseconds to avoid rounding or overflowing timedeltas.
    tick = timedelta.resolution
    warned = (elapsed // tick) * 100 > (target // tick) * warning_percent
    return ("at_risk" if warned else "on_track"), elapsed
