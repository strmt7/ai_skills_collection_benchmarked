"""Check a run-length transform without assuming hashable values or replayable input."""

from collections.abc import Callable, Iterable, Iterator
from itertools import groupby, islice, pairwise, product, repeat
from typing import TypeVar

T = TypeVar("T")


def runs(values: Iterable[T]) -> Iterator[tuple[T, int]]:
    """Emit maximal consecutive runs. Consume each shared group before advancing."""
    for value, group in groupby(values):
        yield value, sum(1 for _ in group)


def check(transform: Callable[[Iterable[int]], Iterable[tuple[int, int]]]) -> int:
    """Check all short binary sequences. A failing input is reported in increasing length order."""
    checked = 0
    for length in range(7):
        for source in product((0, 1), repeat=length):
            result = list(islice(transform(iter(source)), length + 1))
            if len(result) > length or any(
                type(row) is not tuple or len(row) != 2 or type(row[0]) is not int for row in result
            ):
                raise AssertionError(("invalid shape", source, result))
            if any(type(n) is not int or not 1 <= n <= length for _, n in result):
                raise AssertionError(("invalid count", source, result))
            if any(left[0] == right[0] for left, right in pairwise(result)):
                raise AssertionError(("split run", source, result))
            expanded = tuple(item for value, n in result for item in repeat(value, n))
            if expanded != source:
                raise AssertionError(("changed sequence", source, result))
            checked += 1
    return checked


if __name__ == "__main__":
    print(f"Checked {check(runs)} binary sequences")
