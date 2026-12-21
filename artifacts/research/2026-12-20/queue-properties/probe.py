"""Exercise the published queue property on fixed traces with single injected faults."""

import json
import re
import runpy
import tempfile
from collections import deque
from itertools import product
from pathlib import Path

import pytest

GUIDE = Path("included/improved/skills/property-testing-current/references/controls.md")
A = ("append", 1)
B = ("append", 2)
F = ("front", 1)
G = ("front", 2)
T = ("take", None)


class DropOnReject(deque):
    def insert(self, i, value):
        if self and len(self) == self.maxlen:
            self.popleft()
            raise IndexError
        return super().insert(i, value)


class WrongEnd(deque):
    def append(self, value):
        if self and len(self) == self.maxlen:
            self.pop()
        return super().append(value)


class DropDuplicate(deque):
    def append(self, value):
        if value not in self:
            super().append(value)


class BadReturn(deque):
    def popleft(self):
        return super().popleft() + 1


class AcceptFull(deque):
    def insert(self, i, value):
        self.appendleft(value)


class EmptySentinel(deque):
    def popleft(self):
        return super().popleft() if self else None


class LeakyZero(deque):
    def __init__(self, *, maxlen):
        super().__init__(maxlen=maxlen or 1)


class AppendReturnsValue(deque):
    def append(self, value):
        super().append(value)
        return value


def main():
    with tempfile.TemporaryDirectory() as root:
        path = Path(root) / "test_queue.py"
        source = re.findall(r"^```python\n(.*?)^```$", GUIDE.read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL)[1]
        path.write_text(source, encoding="utf-8")
        check = runpy.run_path(str(path))["test_bounded_queue"].hypothesis.inner_test
        count = 0
        for capacity in range(5):
            for size in range(1, 6):
                for steps in product((A, B, F, G, T), repeat=size):
                    check(capacity, steps)
                    count += 1
        faults = [
            (DropOnReject, 2, [B, F, G, A, T]),
            (WrongEnd, 2, [B, F, A]),
            (DropDuplicate, 2, [A, A]),
            (BadReturn, 1, [A, T]),
            (AcceptFull, 1, [A, F]),
            (EmptySentinel, 0, [T]),
            (LeakyZero, 0, [B]),
            (AppendReturnsValue, 2, [A]),
        ]
        rejected = []
        for implementation, capacity, steps in faults:
            check(capacity, steps)
            with pytest.MonkeyPatch.context() as patch:
                patch.setitem(check.__globals__, "deque", implementation)
                try:
                    check(capacity, steps)
                except (AssertionError, pytest.fail.Exception) as exc:
                    rejected.append([implementation.__name__, type(exc).__name__])
                else:
                    raise RuntimeError(f"Undetected fault in {implementation.__name__}")
        print(json.dumps({"reference_traces": count, "detected": rejected}, indent=2))


if __name__ == "__main__":
    main()
