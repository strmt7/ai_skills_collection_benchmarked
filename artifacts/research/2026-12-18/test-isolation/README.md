# Isolate test inputs and expected results

An inventory has a limit of four and one existing hold. A reservation of
two should succeed. A reservation of four should fail without changing
the holds. This small contract exposes two different problems.

| Check | Shared object or shallow copy | Independent state |
| --- | --- | --- |
| Inspect alone | Passed | Passed |
| Inspect before reserving | Passed | Passed |
| Inspect after reserving | Saw the preceding reservation | Passed with a new inventory |
| Reject a reservation on unchanged code | Passed | Passed |
| Reject after an incorrect append | A shallow copy hid the append | An immutable snapshot exposed the append |

[Pytest passes parameters without copying them](https://docs.pytest.org/en/stable/how-to/parametrize.html).
The two parameterized cases start from the same object. Copying its outer
dictionary leaves the list shared. In the separate rejection check, the
expected value can change alongside the actual result even when the test
runs alone.

From the collection root, run
`python artifacts/research/2026-12-18/test-isolation/check.py` with the
development dependencies installed. Compare the JSON with [the recorded
runs](results.json). Each run starts a separate pytest process in a
temporary directory. The checker verifies the exact case order, process
status and assertion messages. The intentionally failing cases are local
diagnostics and do not run during ordinary test discovery.

All 13 runs agreed on Python 3.11.18, 3.12.16, 3.13.18 and 3.14.10 with
pytest 9.2.0. These results test the techniques. They do not measure
whether an agent chooses or applies them.
