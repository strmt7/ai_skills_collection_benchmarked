# Qualified controls

`benchmarks/dependency-regressions/property_oracle_controls.py` contains eight
independent fixtures. They passed on Python 3.14.8 with Hypothesis 6.168.3 and
again on Python 3.14.10 with Hypothesis 6.170.27.

- An independent addition expression rejects a subtraction mutant.
- A shifted encoder and inverse decoder pass 401 roundtrips but violate an
  independently specified signed 64-bit big-endian zero vector.
- A constant normalizer passes idempotence and violates content preservation.
- Set equality and length accept changed duplicate counts; a multiset rejects it.
- Default regex generation can violate a full-match domain; `fullmatch=True`
  generates a full-match fixture.
- `sets` and `frozensets` produce different collection types.
- A fixed seed retains the configured seven-example budget.
- Contradictory assumptions fail with `FailedHealthCheck`, with zero successful
  examples and no health-check suppression.

## Bounded search

For a left insertion point, count how many keys in the sorted slice are
strictly smaller than the probe. Add the starting offset to get an absolute
index. This linear oracle checks a binary search without replicating its loop.
The key function acts on records. The probe is already a key.
[Python binary search contract](https://docs.python.org/3/library/bisect.html#bisect.bisect_left)

Save the example as `test_boundary.py` in a project with Hypothesis and pytest.
Run `python -m pytest -q test_boundary.py` from that directory. The fixed cases
cover empty input, equal keys, a restricted interval and an empty slice.
Generated cases include both arbitrary probes and keys present in the slice.

```python
from bisect import bisect_left
from operator import itemgetter

from hypothesis import example, given
from hypothesis import strategies as st


@st.composite
def searches(draw):
    key = st.integers(-10, 10)
    rows = draw(st.lists(st.tuples(key, st.integers()), max_size=40))
    rows.sort(key=itemgetter(0))
    lo = draw(st.integers(0, len(rows)))
    hi = draw(st.integers(lo, len(rows)))
    if lo < hi and draw(st.booleans()):
        probe = rows[draw(st.integers(lo, hi - 1))][0]
    else:
        probe = draw(key)
    return rows, lo, hi, probe


@given(searches())
@example(([], 0, 0, 2))
@example(([(1, 9), (1, 8)], 0, 2, 1))
@example(([(0, 9), (1, 8), (2, 7)], 1, 2, 3))
@example(([(1, 0), (1, 0)], 1, 1, 0))
def test_left_boundary(case):
    rows, lo, hi, probe = case
    before = rows.copy()
    expected = lo + sum(key < probe for key, _ in before[lo:hi])
    index = bisect_left(rows, probe, lo, hi, key=itemgetter(0))
    assert index == expected
    assert rows == before
```

Try substituting `bisect_right` for `bisect_left`. On equal keys the result
moves past the matching records. With unrelated probes, a generated run can
miss every tie. The explicit tie always distinguishes these operations.
Choosing an existing key on some draws exercises the same distinction across
different bounds and record layouts.

The input snapshot suffices here because the records are immutable integer
pairs. For mutable payloads, capture the fields whose values must survive the
call. Keep the independent expected result separate from the mutated object.
[Hypothesis introduction](https://hypothesis.readthedocs.io/en/latest/tutorial/introduction.html)

## Fixture lifetime and replay

The current Python controls reproduced the fixture-lifetime guard and the
state leak after suppressing it. Recreating state inside each example passed.
An example database replayed a generated failure. Replay with an empty database
skipped, while an explicit example reproduced the failure independently of
database contents. Retain the actual minimized value when you need a durable
regression. A Hypothesis failure blob is tied to its generating library version.

On Node.js 26.13.1 with fast-check 4.11.0, a stock-reservation implementation
passed 120 generated sequences against an independent event-history model.
Six seeded defects failed and replayed the same minimized sequences. The test
also rejected sharing one mutable implementation across otherwise independent
cases. Exact lockfile replay reproduced the result offline.

With fast-check, retain the seed and `counterexamplePath` together. Supply that
path as `path` with the original property and compatible configuration.
Set `endOnFailure` when replaying the recorded minimal case. Keep normal
shrinking enabled when searching for a shorter counterexample.

These are functional controls for oracle quality, case isolation, and replay.
Comparative skill performance is tracked through the collection's model studies.

Official current documentation:
[Hypothesis strategies](https://hypothesis.readthedocs.io/en/latest/reference/strategies.html),
[Hypothesis failure replay](https://hypothesis.readthedocs.io/en/latest/tutorial/replaying-failures.html),
[Hypothesis fixture health checks](https://hypothesis.readthedocs.io/en/latest/how-to/suppress-healthchecks.html),
[fast-check model-based testing](https://fast-check.dev/docs/advanced/model-based-testing/), and
[fast-check replay parameters](https://fast-check.dev/docs/api/interfaces/Parameters/).
