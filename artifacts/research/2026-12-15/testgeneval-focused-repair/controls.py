"""Standalone pre-trial controls for exact edits and item recovery."""

from __future__ import annotations

import hashlib
import runpy
from pathlib import Path


def check() -> int:
    protocol = runpy.run_path(str(Path(__file__).with_name("method.py")))
    apply = protocol["materialize"]
    compare = protocol["compare"]
    count = 0

    def verify(ok):
        nonlocal count
        if not ok:
            raise ValueError(f"Failed control {count + 1}")
        count += 1

    def digest(raw):
        return hashlib.sha256(raw).hexdigest()

    def edit(old, new):
        return "```python\n<<<<<<< SEARCH\n" + old + "\n=======\n" + new + "\n>>>>>>> REPLACE\n```"

    raw = b"head\n    a\ntail"
    one = edit("    a", "    b")
    verify(apply(raw, digest(raw), one, "E") == b"head\n    b\ntail")
    verify(apply(raw, digest(raw), edit("head", "new\nhead"), "E") == b"new\n" + raw)
    verify(apply(raw, digest(raw), edit("tail", "end"), "E") == b"head\n    a\nend")
    verify(apply(raw, digest(raw), edit("    a", "    a"), "E") == raw)
    verify(apply(raw, digest(raw), "```python\na\n```", "F") == b"a\n")
    for ending in (b"\n", b"\r\n"):
        text = ending.join(["α".encode(), b"b", b"c", b""])
        verify(apply(text, digest(text), edit("α\nb", "φ"), "E") == "φ".encode() + ending + b"c" + ending)

    def rejected(function, *args):
        try:
            function(*args)
        except ValueError:
            verify(True)
        else:
            verify(False)

    for draft, block in (
        (raw, edit("a", "b")),
        (raw, edit("hea", "b")),
        (raw, edit("missing", "b")),
        (raw, edit("", "b")),
        (raw, edit("head", "")),
        (raw, one + one),
        (raw, "prefix\n" + one),
        (raw, one[:-1]),
        (raw, one.replace("=======", "=======\n=======")),
        (raw, one.replace("<<<<<<< SEARCH", "")),
        (raw, one.replace(">>>>>>> REPLACE", "")),
        (b"a\na\na\n", edit("a\na", "b")),
        (b"a\nb\na", edit("a", "b")),
        (b"a\r\nb\nc", edit("b", "c")),
    ):
        rejected(apply, draft, digest(draft), block, "E")
    rejected(apply, raw, digest(raw + b" "), one, "E")
    rejected(apply, raw, digest(raw), "```python\n\n```", "F")

    def sample(data):
        rows = []
        events = {}
        failures = []
        for i, (name, status) in enumerate(data.items(), 1):
            phases = ["setup.passed", "call." + status, "teardown.passed"]
            rows.append([digest(name.encode()), phases])
            for phase in phases:
                events[phase] = events.get(phase, 0) + 1
            if status == "failed":
                failures.append({"item": i, "phase": "call"})
        return dict(
            items=rows,
            selected=len(rows),
            deselected=0,
            events=events,
            failures=failures,
            outcome="failed" if failures else "clean",
        )

    base = sample({"a": "failed", "b": "passed", "c": "failed"})
    partial = sample({"b": "passed", "c": "failed", "a": "passed"})
    verify(compare(base, partial) == dict(recovered=True, lost_passes=0, dropped=0, added=0))
    for after in (
        base,
        sample({"a": "failed", "b": "passed", "c": "passed"}),
        sample({"a": "passed", "b": "failed", "c": "passed"}),
        sample({"a": "passed", "b": "passed", "c": "skipped"}),
        sample({"a": "passed", "b": "passed"}),
        sample({"a": "passed", "z": "passed", "c": "passed"}),
        {**partial, "deselected": 1},
    ):
        verify(not compare(base, after)["recovered"])
    broken = {**sample({}), "outcome": "collection_error", "events": {"collection.failed": 1}}
    verify(compare(broken, partial)["recovered"])
    verify(not compare(broken, broken)["recovered"])
    rejected(compare, base, {**partial, "selected": 4})
    rejected(compare, base, {**partial, "items": partial["items"][:2] * 2, "selected": 4})
    rejected(compare, base, {**partial, "events": base["events"]})
    rejected(compare, base, {**partial, "failures": [{"item": 1, "phase": "call"}]})
    detect = protocol["detections"]
    verify(detect(partial, base) == [digest(b"a")])
    verify(detect(base, partial) == [])
    verify(detect(base, base) == [])
    verify(detect(base, broken) is None)
    verify(detect(broken, partial) is None)
    verify(detect(base, sample({"b": "failed"})) is None)
    verify(detect(partial, {**base, "deselected": 1}) is None)
    verify(detect(partial, sample({"a": "failed", "b": "skipped", "c": "passed"})) is None)
    return count


if __name__ == "__main__":
    print(check())
