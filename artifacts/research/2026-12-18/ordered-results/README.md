# Lifetime of unconsumed results

Saving an exception for later reporting can keep its traceback and frame
locals alive. See the [Python exception handling reference](https://docs.python.org/3.14/reference/compound_stmts.html#except-clause).

The maintained Python helper now releases the deque of futures and its
iterator reference on exit. The caller still owns the source. The error
and traceback remain available. Objects referenced by the failing operation
itself or by the caller may still be alive.

## Reproduce

From the repository root, run the following command using a supported Python
interpreter. Use only a reviewed helper file since the probe imports it.

```text
python -I -B artifacts/research/2026-12-18/ordered-results/probe.py included/improved/skills/python-ordered-work/scripts/ordered_window.py
```

With one worker and a window of six, the producer waits until the last of
five calls has created its payload. The worker failure occurs at position
one. The source failure occurs after five inputs. Each successful call creates
a distinct object with a 1 MiB buffer. Weak references measure reachability
after the context exits and garbage collection runs, while the exception
remains available. A separate control drops the caller's last reference to
an unexhausted input container after a worker failure.

| Scenario | Previous helper | Revised helper |
| --- | ---: | ---: |
| Worker failure | 4 of 4 retained | 0 of 4 retained |
| Source failure | 5 of 5 retained | 0 of 5 retained |
| Normal early exit | 0 of 5 retained | 0 of 5 retained |
| Unexhausted input container | Retained | Released |

[Recorded results](results.json) matched across two runs per helper on each
of four Windows Python versions. These are object lifetime observations.
They do not measure process memory returned to the operating system,
throughput or model performance.
