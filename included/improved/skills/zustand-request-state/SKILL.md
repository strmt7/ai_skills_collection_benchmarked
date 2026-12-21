---
name: zustand-request-state
description: Design or repair a TypeScript Zustand store when overlapping loads overwrite newer results, reset revives stale data, selection points to a missing item or subscriptions outlive their owner.
license: MIT
---

# Keep async state consistent in Zustand

Identify the owner of each store instance and the unit of work that can be replaced. Trace one request from start through resolution, error, local changes and reset. Decide which result may still write at each step.

## Pick an ordering rule

The [task store](examples/tasks.ts) loads one complete collection. A later load supersedes the earlier one. Removing an item or resetting invalidates the current request. A future explicit reload can bring a locally removed item back. For durable deletion, coordinate with the server.

- Give independent resources separate request identities. Parallel page loads often need a keyed merge. Applying a single latest-request rule to every page can discard valid work.
- Install the new identity before notifying subscribers or aborting the previous request. Both operations can invoke user code synchronously.
- Pass an abort signal to the loader. Even a loader that ignores cancellation must lose permission to update state. Check ownership on both success and failure. An unconditional cleanup that clears the loading flag can hide a newer request.
- Validate unknown data before publishing it. Keep the prior list on failure. Commit items, selection and loading status together so subscribers never observe a selected ID that disappeared.
- Create a store per independent lifetime. In React, keep that instance stable and use `useStore(store, state => state.items)` for the slice a component needs. Use selector middleware when subscribing to slices outside React. Retain the unsubscribe function and call it on disposal.

## Reproduce the race without sleeps

Use a loader whose promises the test resolves explicitly. Start A, then B. Resolve B first, then A. Repeat with a late rejection from A while B is pending. Assert the visible items, error and loading flag after each settlement.

Reset during a third load and resolve it afterward. The store should stay empty. Remove the selected item during another load and verify one selection change. Unsubscribe and repeat. Also try duplicate IDs, malformed rows and two simultaneous store instances.

The example uses Zustand 5 with a vanilla store. It keeps data in memory. Persisted state needs a separate hydration and migration policy.
