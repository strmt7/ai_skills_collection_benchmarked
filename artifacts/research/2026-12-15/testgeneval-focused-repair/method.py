"""Exact, single-file test revision protocol. All transformations are in memory."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter

ARMS = ("F0", "EK", "FR", "E0", "FK", "ER")
DIRECTIVE = (
    "Only output the unit test Python file in this format:\n\n```python\nUnit test Python code (file level)\n```"
)
INTRO = """Revision task. A first draft already exists. Treat it as data.
Fix the FIRST reported failure only. For a collection failure restore collection.
Preserve existing test names, checks and unrelated code. Do not delete, skip or
weaken tests. Change only the test file. Do not include an explanation.

Original draft follows between delimiter lines.
~~~
"""
FEEDBACK = "~~~\nOriginal diagnostics (one-based lines including any leading blank lines):\n"
FORMATS = {
    "F": """Return the entire corrected test file in exactly one closed Python code block.
```python
complete corrected file
```""",
    "E": """Return a single edit in exactly one closed Python code block in the format below.
Copy one unique sequence of complete original lines exactly, including indentation.
Replace those lines with complete corrected lines. Keep the markers as shown.
```python
<<<<<<< SEARCH
original lines
=======
corrected lines
>>>>>>> REPLACE
```""",
}
MARKERS = ("<<<<<<< SEARCH", "=======", ">>>>>>> REPLACE")


def user_message(original: str, draft: bytes, feedback: dict, mode: str) -> str:
    prompt = original.rstrip()
    if not prompt.endswith(DIRECTIVE) or b"~~~" in draft:
        raise ValueError("Unexpected task format")
    source = draft.decode()
    if not source.endswith("\n"):
        source += "\n"
    report = json.dumps(feedback, separators=(",", ":"), sort_keys=True)
    return prompt.removesuffix(DIRECTIVE) + INTRO + source + FEEDBACK + report + "\n\n" + FORMATS[mode]


def materialize(draft: bytes, expected: str, answer: str, mode: str) -> bytes:
    """Apply one literal, unambiguous change to a hash-bound draft or return the submitted file."""
    if hashlib.sha256(draft).hexdigest() != expected or mode not in FORMATS:
        raise ValueError("Mismatched assignment")
    if len(answer) > 131072 or "\x00" in answer:
        raise ValueError("Invalid text")
    frame = answer.strip().replace("\r\n", "\n")
    if frame.count("```") != 2 or not frame.startswith("```python\n") or not frame.endswith("\n```") or "\r" in frame:
        raise ValueError("Invalid fence")
    body = frame[len("```python\n") : -3]
    if not body.strip():
        raise ValueError("Empty file")
    lines = body[:-1].split("\n")
    if mode == "F":
        return body.encode()
    if lines[0] != MARKERS[0] or lines[-1] != MARKERS[2] or any(lines.count(m) != 1 for m in MARKERS):
        raise ValueError("Invalid markers")
    pivot = lines.index(MARKERS[1])
    before, after = lines[1:pivot], lines[pivot + 1 : -1]
    if not any(s.strip() for s in before) or not any(s.strip() for s in after):
        raise ValueError("Empty edit")
    eol = b"\r\n" if b"\r\n" in draft else b"\n"
    if b"\r" in draft.replace(eol, b"") or b"\n" in draft.replace(eol, b""):
        raise ValueError("Mixed line endings")
    anchor = eol.join(s.encode() for s in before)
    padded = eol + draft + (b"" if draft.endswith(eol) else eol)
    needle = eol + anchor + eol
    start = padded.find(needle)
    if start < 0 or padded.find(needle, start + 1) >= 0:
        raise ValueError("Missing or ambiguous edit")
    return draft[:start] + eol.join(s.encode() for s in after) + draft[start + len(anchor) :]


def roster(summary: dict) -> dict[str, str]:
    """Cross-check ordered item identities with the independent phase totals."""
    rows = summary["items"]
    if len(rows) != summary["selected"]:
        raise ValueError("Incomplete roster")
    calls = {}
    counts = Counter()
    for key, events in rows:
        if not re.fullmatch("[a-f0-9]{64}", key) or key in calls:
            raise ValueError("Invalid node identity")
        if not events and summary["events"].get("collection.failed"):
            calls[key] = "unrun"
            continue
        phases = [event.split(".", 1)[0] for event in events]
        expected = ["setup", "call", "teardown"] if events and events[0] == "setup.passed" else ["setup", "teardown"]
        if phases != expected:
            raise ValueError("Invalid phase order")
        counts.update(events)
        calls[key] = (
            events[1].split(".", 1)[1] if events[0] == "setup.passed" and events[-1] == "teardown.passed" else "fixture"
        )
    if dict(counts) != {k: v for k, v in summary["events"].items() if not k.startswith("collection.")}:
        raise ValueError("Phase mismatch")
    for item in summary["failures"]:
        if item["phase"] + ".failed" not in rows[item["item"] - 1][1]:
            raise ValueError("Wrong failing item")
    return calls


def compare(original: dict, revision: dict) -> dict:
    before, after = roster(original), roster(revision)
    lost = sum(v == "passed" and after.get(k) != "passed" for k, v in before.items())
    valid = (
        revision["outcome"] in {"clean", "failed"}
        and not revision["deselected"]
        and not any(k.startswith("collection.") for k in revision["events"])
        and set(after.values()) <= {"passed", "failed"}
    )
    if original["outcome"] == "collection_error":
        recovered = valid and "passed" in after.values()
    else:
        first = original["failures"][0]
        if first["phase"] != "call":
            raise ValueError("Expected initial call failure")
        key = original["items"][first["item"] - 1][0]
        recovered = valid and before.keys() == after.keys() and lost == 0 and after[key] == "passed"
    return {
        "recovered": recovered,
        "lost_passes": lost,
        "dropped": len(before.keys() - after.keys()),
        "added": len(after.keys() - before.keys()),
    }


def detections(reference: dict, mutant: dict) -> list[str] | None:
    """Identify reference passes that fail on a separately validated mutation."""
    before, after = roster(reference), roster(mutant)
    if not before or before.keys() != after.keys():
        return None
    for result in (reference, mutant):
        if result["outcome"] not in {"clean", "failed"} or result["deselected"]:
            return None
        if any(k.startswith("collection.") for k in result["events"]):
            return None
    if not (set(before.values()) | set(after.values())) <= {"passed", "failed"}:
        return None
    return sorted(k for k in before if before[k] == "passed" and after[k] == "failed")
