# Reliable Windows component logs

The [hosted backend check](https://github.com/strmt7/ai_skills_collection_benchmarked/actions/runs/52158923650/job/161287053123)
failed on a broken JSON event after Go reported the expected failure
of the original example. The output contained the trailing bytes of
an exit message after the package result. The parser still rejects
malformed records.

## Cause and check

[Duplicated Windows file handles](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-duplicatehandle)
share one position. The parent inspected that position with `tell()`
while the child wrote to it. A race could overwrite part of the output.
The parent now measures the combined lengths with
[`os.fstat`](https://docs.python.org/3/library/os.html#os.fstat)
and checks again after the job empties. This bounds observed log size.
It cannot measure cumulative writes by a process that truncates its log.

To reproduce the measurement, compare the runner at
[`65860e49`](https://github.com/strmt7/ai_skills_collection_benchmarked/commit/65860e4986a087f6d83d36bd74a422894a3b9a67)
with the updated runner on Windows x64, CPython 3.14.11. Use separate
new binary files for each stream, the default 20 ms monitor interval and
the same child in each trial.

```python
import msvcrt
import os

msvcrt.setmode(1, os.O_BINARY)
for i in range(62_000):
    os.write(1, (f"{i:07d}" + "x" * (i % 31) + "\n").encode())
```

Generate the expected bytes independently before the comparisons.
We ran two blocks in previous, updated, updated, previous order.

| Runner | Bytes in capture order | Exact copies of 1,426,000 bytes |
| --- | --- | ---: |
| Previous | 1,425,542 · 1,425,759 · 1,425,401 · 1,425,460 | 0/4 |
| Updated | 1,426,000 · 1,426,000 · 1,426,000 · 1,426,000 | 4/4 |

Timing changes the number of lost bytes. This reproduces a failure
mechanism locally. The hosted trace alone cannot identify the precise
interleaving. The regression tests check the monitor without depending
on that timing. They also check the exact combined limit and a one-byte
excess after both streams rewind.

## Component replay

Two clean [backend runs](../../../../benchmarks/component-controls/backend/README.md)
agreed with the existing observations. The first detected the changed
runner digest as expected. The second matched the refreshed evidence.
Original examples still passed 6/16 Node and 3/6 Go controls. Maintained
examples passed 16/16 and 6/6. All 11 [native controls](../../../../benchmarks/component-controls/native-testing/result.json)
also passed. Published commands identify the compiler and workspace
relative to their roles. Full logs stay local.

These checks concern capture integrity and fixed component behavior.
They do not measure skill effectiveness.
