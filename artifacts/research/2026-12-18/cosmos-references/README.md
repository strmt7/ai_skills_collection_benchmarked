# Cosmos reference replay

From the checkout root, follow the [isolated wheel setup](../cosmos-inspection/README.md).
Use that interpreter and wheel directory for each command.

```text
python -I -B artifacts/research/2026-12-18/cosmos-references/verify.py WHEELS 4.17.1
python -I -B artifacts/research/2026-12-18/cosmos-references/verify.py WHEELS 4.17.2
```

Compare parsed stdout with [observed.json](observed.json). The runner executes only
the reviewed versions of the three Python blocks. Review source changes before
updating either digest. The transport supplies synthetic responses. The SDK
constructs the requests and consumes the responses.

The original references read continuation state from the result instead of
the page iterator, used a missing batch API, and truncated a group to its
first 100 items. The replacement resumes after the first page. Both SDKs
followed an empty intermediate response to the final result. Five rejected
groups (empty, repeated ID, wrong tenant, missing ID and 101 distinct items)
made no document requests. The accepted batch sent both items. A separate
hierarchical point read used the preceding UTC date across a year boundary.
A timestamp without an offset failed before use.

The source acceptance checklist describes general client setup, authentication,
CRUD and queries. Keep it as a source reference. Its connection conventions
and asynchronous examples do not define the maintained synchronous helper's
CLI. This review does not certify every source example. Neither replay checks
service-side SQL, transaction rollback, throttling, billing or model performance.
