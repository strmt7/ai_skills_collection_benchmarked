"""Rich-free progress helpers.

Batch-C tools run in CI where progress bars are either invisible or actively
corrupt machine-consumer output. These helpers emit progress to **stderr**
only so JSON/markdown on stdout remains clean.
"""

from __future__ import annotations

import os
import sys
import time
from collections.abc import Iterable, Iterator, Sized
from typing import TypeVar

T = TypeVar("T")


def _is_tty() -> bool:
    return sys.stderr.isatty() and os.environ.get("CI") != "true"


def log_progress(message: str) -> None:
    """Write and flush a single progress line to stderr.

    Parameters
    ----------
    message : str
        Text emitted before the terminating newline.
    """

    sys.stderr.write(message + "\n")
    sys.stderr.flush()


def progress_iter(
    items: Iterable[T],
    *,
    label: str,
    total: int | None = None,
    step: int = 25,
) -> Iterator[T]:
    """Yield items lazily and emit paced progress on stderr.

    Parameters
    ----------
    items : Iterable[T]
        Items to traverse once in their original order.
    label : str
        Prefix used to identify the operation in progress messages.
    total : int or None, default=None
        Known item count. Infer it for sized inputs when omitted. Unsized
        inputs report only the processed count without buffering.
    step : int, default=25
        Positive interval between progress messages.

    Yields
    ------
    T
        Original input items.

    Raises
    ------
    ValueError
        If the explicit count is negative or the interval is not positive.
    """
    if type(step) is not int or step < 1:
        raise ValueError("Progress interval must be a positive integer")
    if total is not None and (type(total) is not int or total < 0):
        raise ValueError("Progress total must be a nonnegative integer or None")
    if total is None and isinstance(items, Sized):
        total = len(items)

    tty = _is_tty()
    start = time.monotonic()

    def report(index: int) -> None:
        elapsed = time.monotonic() - start
        count = str(index) if total is None else f"{index}/{total}"
        msg = f"[{label}] {count} ({elapsed:0.1f}s)"
        sys.stderr.write("\r" + msg + "  " if tty else msg + "\n")
        sys.stderr.flush()

    index = 0
    for index, item in enumerate(items, start=1):
        yield item
        if total != 0 and (index == total or index % step == 0):
            report(index)
    if total is None and index % step:
        report(index)
    if tty:
        sys.stderr.write("\n")
        sys.stderr.flush()
