---
name: frontend-patterns-current
description: Trace and fix React UI bugs involving stale fetch results, useEffect cleanup, repeated refresh, StrictMode, accessibility or rendering cost. Use with the project's existing framework, data layer and browser targets.
license: MIT
---

# React UI and request lifecycles

Start with the user action, what should remain visible and which component
owns the state. Check the project's supported runtime and framework. For
data loading, prefer its existing loader or query cache. Use an Effect
when the component must synchronize with an external system.

## Trace the failure

With code access (`trace-ui`), follow one interaction through its event
handler, request, state update and next render. For a request race, write
down **which request owns the screen** at each step. A key alone cannot
distinguish two refreshes of the same item.

- Include every response-determining input in a stable key. Partition or
  clear cached data when the account or access scope changes. Keep secrets
  out of keys, URLs and logs.
- Check HTTP status and validate the response shape before display. Parsing
  JSON proves neither success nor the expected TypeScript type.
- Decide whether a refresh clears old data. Never present another key's
  result as current. Check the first render after a key change, before
  the new Effect runs. Trace loading and error state as well as data.
- Distinguish an incidental render from a request change. An inline callback
  or options object can cause a loop. A stable callback can still read stale
  values. Keep dependencies honest and inspect what the latest commit used.

## Change the smallest responsible boundary

For `change-ui`, read the code and existing tests before editing. Give
each request an owner. Install the new owner **before** cancelling the
previous request. An abort listener can synchronously start a newer
refresh. Recheck ownership before starting work, after awaiting it, in
the rejection path and before clearing the active handle. On cleanup,
revoke ownership and abort only work the component owns. A transport
may ignore cancellation. Never silently retry a mutation.

[request.ts](references/request.ts) shows this contract for client reads.
Its stable `refetch` uses the latest Effect context. A new fetcher alone
does not refetch. Change the key or call `refetch`. Refresh clears data.
Disabling clears visible state and makes refetch a no-op. Failures appear
in `error`. The example has no cache, deduplication, retries, persistence,
server rendering or success and error callbacks. Check the caller's API
before adapting it.

For interactions, prefer native controls and maintained accessible
primitives. Check labels, keyboard behavior, visible focus, focus return,
modal background isolation and meaningful empty, loading and error states.
Roles alone cannot implement a menu. Keep rendering pure, including
copying shared arrays before sorting. Measure render and layout costs
before adding memoization or virtualization.

## Prove the fix

For `test-ui`, add cases to the existing test harness. For `verify-ui`,
run the relevant tests and report what actually ran. Use deferred responses
instead of sleeps. Exercise these sequences where applicable.

| Sequence | Check |
|---|---|
| Start A, switch to B, resolve B, then resolve or reject A | B stays visible without A's error. |
| Refresh twice on the same key | Only the latest request can finish loading or publish data. |
| Refresh from an abort listener | The superseded caller starts no extra work. |
| Disable or unmount with a pending read | The signal aborts. A late reply cannot restore state. |
| Render in development StrictMode | Setup, cleanup and setup can start two reads. The first cannot win. |

Check real interaction on supported browsers separately. Report untested
paths. Passing component checks does not establish accessibility or an
agent performance gain. Original sources remain in `provenance/`.
