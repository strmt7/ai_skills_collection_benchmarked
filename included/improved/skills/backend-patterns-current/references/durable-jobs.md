# Recover a job after a lost reply

Suppose a worker reserves two items. Inventory falls from five to three,
but the worker exits before recording the reply. A new worker needs to recover
the original decision. A fresh request ID can reduce stock
to one, even if the queue rejects every completion by the old worker.

## Identify what survives each interruption

| Stop point | Durable evidence | Recovery check |
| --- | --- | --- |
| Before the acceptance commit | Neither the business change nor the job | A retry can create both together. |
| After commit, before the client gets a reply | The request, original job ID and outbox record | Replay the same intent. A conflicting request must leave the original intact. |
| During a claim or renewal | Current generation and deadline | At expiry a new worker can claim. Reject stale renewal and completion. |
| After the receiver commits, before local completion | Receiver's recorded decision and effect | Reuse the operation ID or reconcile. Check one effect and the same result. |
| After local completion, before queue acknowledgement | Completed operation and recorded result | Redelivery observes completion. No new effect is needed. |

For a database-local effect, apply the change and complete the job in
one transaction guarded by the current unexpired claim. For a separate
receiver, persist the exact outbound intent and its key before sending.
An outbox preserves the obligation to publish. Monitor the relay for
stalled work and expect repeated sends. Keep transactions short. Never hold a
database lock while waiting for the receiver.

## Keep the identities separate

- **Acceptance.** Scope the caller's key to the account and operation.
  Compare normalized intent including defaults. Enforce uniqueness so concurrent
  attempts create at most one job and can return the same job ID.
- **Claim.** Issue a new generation for each claim. Check the generation,
  state and deadline atomically on renewal and completion. Use a shared
  clock. A worker name alone can be reused after a restart.
- **Effect.** Give each distinct effect its own stable key. Two identical
  shipments can be intentional. Never derive identity solely from the
  payload, attempt count or claim generation. Persist the original outcome
  with the effect so a retry can recover the same decision.

Check how the receiver treats simultaneous requests, rejected requests and
expired keys. Include delayed delivery, dead-letter replay and operator
retries in the recovery window. When a reply is missing and deduplication
is no longer assured, reconcile against an authoritative record before
resending. If the result cannot be established, hold the job for review.
Do not declare success or issue a new key just to finish a retry.

## Try a local receiver

[reservations.py](reservations.py) uses only Python's standard library.
Use a disposable SQLite database initialized with `SCHEMA` and a stock row.
Pass the database path, trusted account, operation ID, item and quantity to
`reserve`. Reopen the database between attempts. Repeat the example above,
reuse the key with a different quantity, then try a distinct operation.

This example records both acceptance and insufficient stock
as terminal decisions. If inventory changes, a new attempt to buy needs a
new operation. A database failure has no such meaning. The example keeps
receipts indefinitely and serializes writers with `BEGIN IMMEDIATE`.
It models one receiver. It does not simulate a network or coordinate
commits across databases.

## Choose the storage and service contract

Choose the claim mechanism for the actual database. For PostgreSQL workers,
`FOR UPDATE SKIP LOCKED` can avoid waiting on rows already held by another
worker. A concurrent claim can skip earlier rows, so specify delivery ordering
separately from the ordering of eligible rows.
[PostgreSQL SELECT locking clauses](https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE)

See [AWS on request identity and late retries](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/),
[Stripe on key retention and parameter changes](https://docs.stripe.com/api/idempotent_requests)
and [SQLite on writer contention](https://www.sqlite.org/lang_transaction.html).
