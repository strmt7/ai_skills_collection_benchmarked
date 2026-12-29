---
name: backend-patterns-current
description: Trace a backend request through a queue, worker and receiver. Review durable jobs, outbox delivery, idempotency keys and lost replies. Also covers server validation, authentication, retries, caching and logging.
license: MIT
---

# Backend boundaries

Trace the request to its observable outcome. Identify which component owns
each change and which failures the caller can distinguish. Keep the existing
framework unless a particular boundary needs a different guarantee.

## Jobs that must survive a restart

- **Review a supplied contract** (`review-delivery`). From the request alone,
  list the durable facts after acceptance, after the receiver acts and after
  acknowledgement. If the reply is lost, what distinguishes a completed job
  from an unstarted one? Flag missing guarantees. Never assume a provider
  recognizes a repeated key.
- **Trace the implementation** (`trace-job`). Read the relevant code and tests.
  Follow one operation ID from acceptance through retries. Find the actual
  commit points, the worker's claim check and the receiver's duplicate check.
- **Design a regression** (`test-redelivery`). Using that trace, write an
  isolated test that loses a reply after the effect commits. Reclaim the job,
  repeat delivery and check the effect count, result and stale worker.
- **Change the handoff** (`change-worker`). After tracing code and tests,
  edit the failing boundary. Preserve the operation ID across attempts.
  A new lease or worker must not create another operation.
- **Verify recovery** (`verify-redelivery`). Read the implementation and
  tests. Run only the authorized isolated checks. Inspect committed state
  from a fresh connection after failure and recovery. Report any untested
  handoff, especially one that crosses services.

Use [durable job boundaries](references/durable-jobs.md) for the failure
matrix and a receiver example. A queue acknowledgement alone cannot tell
you whether a remote service applied the change.

## Other server boundaries

**Authentication:** parse the scheme separately from the credential. Scheme names
are case insensitive. Use the existing verifier and validate its configured
trust and claim rules. Catch known credential failures at that boundary; let
unexpected verifier outages and application failures reach their appropriate
error boundary. Never wrap a downstream handler in a catch that turns every
synchronous failure into 401. Return an authentication challenge with 401.

**Validation and errors:** distinguish public validation/domain failures from
internal diagnostics. Zod 4 exposes `.issues`; `.errors` was removed. Preserve
causes and cancellation. Log an unexpected failure once in the appropriate
restricted channel; return a stable public response without internal detail.
Validate database results as required by the boundary, not just by a type cast.
An RPC that returns an error envelope can still be a successful transport call.

**Retries:** use the client's established policy. Opt in only for a classified,
replay-safe operation with an explicit attempt budget and deadline. Do not retry
credential/validation failures or cancellation. Honor applicable `Retry-After`
and load-control behavior; prefer an established implementation with suitable
jitter. Retrying a generic closure does not prove that its effects are safe.

**Data and caching:** project required fields, bound work and avoid N+1 queries
without mutating shared records. Define whether vector scores are similarities
or distances before sorting. Use a lookup map when repeated score lookups become
material. Transactions must preserve the intended failure semantics and avoid
leaking database diagnostics. Cache-aside can return stale data despite a delete
on write; a local generation counter does not solve cross-instance consistency.
Choose keys, access scope, expiration, outage behavior and freshness requirements
explicitly. A cache for authorization or rate enforcement cannot inherit an
opportunistic read cache's failure policy without review.

**Rate limits and jobs:** trust forwarded client identity only through a verified
ingress/proxy contract. A raw `X-Forwarded-For` value is not that contract. Bound
identity cardinality and state retention. A local map is not a distributed
limiter. An in-memory queue that logs and drops failures is not durable delivery:
define acknowledgements, retry/dead-letter handling, shutdown and idempotency
before using it for critical work. Preserve the project's supported OS.

**Logs:** reserve severity, message and timestamp fields. Keep approved context
separate from those fields, and apply explicit redaction/allowlisting and size
limits. Do not log request credentials, arbitrary bodies or unrestricted error
objects as a default recipe.

[boundaries.ts](references/boundaries.ts) contains small Web Request examples
for these failure boundaries. It injects a verifier instead of implementing JWT
cryptography, and its retry helper requires an explicit replay-safe read policy.
The operation must honor the supplied signal to stop its underlying work; the
helper cannot undo completed effects. Its log formatter shows a small context
allowlist, not universal secret detection. Use the framework's established
middleware, retry client and logging system where available.

Verify real failure paths and ordinary success. Selected native component checks
do not certify Redis, database transactions, a production framework integration
or an AI agent's task performance.
