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
