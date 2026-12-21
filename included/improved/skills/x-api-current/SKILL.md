---
name: x-api-current
description: Build X (Twitter) API integrations for recent search, timelines, analytics, media posts and reply threads. Handle pagination, partial results, rate limits and uncertain publication outcomes.
license: MIT
metadata:
  source: affaan-m/ECC
  source-commit: 846ffb75da9a5f4e677d927af1ad4a1951652267
  revision-status: experimental-unbenchmarked
---

# Integrate the X API

Separate read requests, draft preparation and publication. Confirm the
target account, operation and allowed data use. Check the deployed client's
endpoint, permission requirements, fields, quota and billing before making
a live request. Use the application's configured authorization path.
Never print credentials, private messages or raw error bodies.

## Read a bounded set

Freeze the query, filters, time window, requested fields and page budget.
Check whether the client returns individual pages or follows cursors itself.
Do not advance the same cursor in two layers. Inspect both transport errors
and response-level errors. A page may contain data and errors together.

Keep post IDs as strings. Deduplicate by ID and preserve retrieval order
when it matters. For resumable processing, commit the processed page and
its next cursor together. Scope checkpoints to the query and account.
After restarting, reconcile duplicates against durable state. Detect a
repeated cursor and stop instead of looping.

See [bounded recent search](references/pages.md) for a Python example.
For analytics, state the observation time, filters, unique records and
missing fields. Distinguish zero activity from an unavailable metric.
Disclose partial coverage before interpreting any trend.

## Prepare a post or thread

Keep drafts local until the user authorizes publication. Verify the exact
copy, destination, media rights, accessibility text and current formatting
limits. Confirm that uploaded media finished processing before referencing
it. Recheck approval if the content or account changes.

For a thread, publish in order. Save each confirmed post ID with the
approved item and intended parent before sending the next reply. If a
request times out after submission, stop. Check the target account and
reconcile any existing post before resuming. Never restart the whole
thread automatically. A draft, upload or request receipt alone does not
prove publication.

## Recover and report

Bound requests by time and count. Respect server retry guidance, including
quota resets. If the delay exceeds the budget, stop with a resumable state.
Check automatic retries before retrying writes. Report confirmed results,
uncertain operations and remaining work separately. Use simulated pages and
write receipts in tests. No live post is needed to exercise recovery.
