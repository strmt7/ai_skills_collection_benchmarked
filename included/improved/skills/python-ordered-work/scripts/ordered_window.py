"""An ordered, bounded window for finite-time blocking work on Python 3.11+."""

from collections import deque
from collections.abc import Callable, Generator, Iterable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import closing, contextmanager
from typing import TypeVar

T = TypeVar("T")
R = TypeVar("R")


@contextmanager
def ordered_window(
    work: Callable[[T], R], inputs: Iterable[T], *, workers: int, window: int
) -> Iterator[Generator[R, None, None]]:
    """Yield one result per input. The caller owns inputs and each work item's timeout.

    Results arrive in input order. Stream closure or failure cancels queued
    calls where possible. Context exit waits for started work.
    """
    try:
        if type(workers) is not int or type(window) is not int or not 1 <= workers <= window:
            raise ValueError("Require integers with 1 <= workers <= window")
        source = iter(inputs)
        pool = ThreadPoolExecutor(max_workers=workers)
        results = _results(pool, work, source, window)
    finally:
        del inputs, work

    try:
        with closing(results):
            yield results
    finally:
        # Keep the iterator alive while started calls finish using its resources.
        pool.shutdown(wait=True, cancel_futures=True)
        del source


def _results(
    pool: ThreadPoolExecutor, work: Callable[[T], R], source: Iterator[T], window: int
) -> Generator[R, None, None]:
    pending: deque[Future[R]] = deque()
    try:
        exhausted = False
        while True:
            while not exhausted and len(pending) < window:
                try:
                    value = next(source)
                except StopIteration:
                    exhausted = True
                    break
                pending.append(pool.submit(work, value))
                del value
            if not pending:
                return
            yield pending.popleft().result()

    finally:
        # Cancelling futures alone leaves their arguments in the executor
        # queue behind busy workers. Drain this stream's private pool now.
        # The outer context still waits for started calls before exit.
        if pending:
            pool.shutdown(wait=False, cancel_futures=True)
            pending.clear()
        del source, work
