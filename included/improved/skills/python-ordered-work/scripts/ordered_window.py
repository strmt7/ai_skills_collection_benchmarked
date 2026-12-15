"""An ordered, bounded window for finite-time blocking work on Python 3.11+."""

from collections import deque
from collections.abc import Callable, Generator, Iterable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from typing import TypeVar

T = TypeVar("T")
R = TypeVar("R")


@contextmanager
def ordered_window(work: Callable[[T], R], inputs: Iterable[T], *, workers: int, window: int) -> Iterator[Iterator[R]]:
    """Yield one result per input. The caller owns inputs and each work item's timeout.

    Results arrive in input order. On exit, cancel pending calls and wait for
    started work. Consume the iterator only inside the context.
    """
    if type(workers) is not int or type(window) is not int or not 1 <= workers <= window:
        raise ValueError("Require integers with 1 <= workers <= window")
    source = iter(inputs)
    pool = ThreadPoolExecutor(max_workers=workers)

    def results() -> Generator[R, None, None]:
        pending: deque[Future[R]] = deque()
        exhausted = False
        while True:
            while not exhausted and len(pending) < window:
                try:
                    value = next(source)
                except StopIteration:
                    exhausted = True
                    break
                pending.append(pool.submit(work, value))
            if not pending:
                return
            yield pending.popleft().result()

    stream = results()
    try:
        yield stream
    finally:
        stream.close()
        pool.shutdown(wait=True, cancel_futures=True)
