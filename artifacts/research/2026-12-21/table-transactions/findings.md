# Conditional Azure Table transactions

The original quantity replacement omitted the product name. A conditional
merge preserves that property while detecting a concurrent rename. The SDK
also encoded a Python boolean as a Boolean and rejected an ordinary integer
of 2³¹. The maintained example checks signed Int32 quantities before sending.

The offline fixture inspects each of 100 conditional updates in one request.
Run `python -B -m pytest -n 0 -q tests/skill_sdk_replay.py -k table_writes`
with Python 3.14 and uv. Simulated responses establish request shape only.

In Azurite 3.38.0 a parameterized query returned three projected rows across
three nonempty pages for partition `O'Brien`. Renaming the last product made
its version stale. The transaction failed at index 2 and quantities stayed
at 0, 1 and 2. A fresh read followed by a new transaction stored 10, 11 and
12 without losing the rename. An async round trip preserved an explicit
Int64 of 2⁴⁰. Hosted Azure, Cosmos DB, payload limits and model performance
remain untested.
