---
name: azure-appconfiguration-typescript
description: Diagnose Azure App Configuration reads and writes with AppConfigurationClient in TypeScript or JavaScript. Use for @azure/app-configuration conditional requests, a missing ETag header, a 304 cache miss or label-specific conflicts.
compatibility: The TypeScript example uses @azure/app-configuration. Offline verification needs a test HTTP client. A store operation requires separate authorization.
license: MIT
---

# Preserve Azure App Configuration versions in TypeScript

Find the installed package and the owner of the cached value. If an application loads settings through a provider, trace its selectors, refresh trigger, interval and success handler first. A provider refresh can be deferred. A direct SDK request does not invalidate a separate provider cache.

## Follow the identifier (`trace-setting`)

Read the caller and tests without sending requests. Follow the endpoint, key and label into `getConfigurationSetting` and the response ETag back to the cache. An unlabeled setting and a labeled one may share a key. Avoid sharing cache entries across stores or labels. Report the first divergence without copying values or credentials.

The identifier carries `etag`. The options object carries `onlyIfChanged`. An extra property on a variable can pass TypeScript's structural checks yet leave the HTTP request unconditional.

```ts
const result = await client.getConfigurationSetting(
  { key, label, etag: cached.etag },
  { onlyIfChanged: true },
);
const next = result.statusCode === 304 ? cached : result;
```

This fragment assumes an intact cached setting with a concrete ETag. Use the [guarded example](examples/settings.ts) for a full `text/plain` setting. Never turn a projected result, feature flag or Key Vault reference into a text update.

## Reproduce the lost edit (`test-setting`)

Write a test with an injected HTTP client and two readers of the same version. Accept the first update and reject the stale second one. Keep the initial object unchanged until the promise resolves. Assert that the replacement carries key, label, tags, content type, new value and original ETag. Use `onlyIfUnchanged: true` on the set. A wildcard permits an overwrite of any existing version.

Return the test and expected failure if execution is outside scope.

## Check the wire (`verify-setting`)

Run the existing isolated tests with strict type checking. Inspect the emitted method, label and conditional headers. Report which requests ran and which responses were simulated.

- GET must carry `If-None-Match`. Reuse the cached object on 304. Treat 404 separately and surface a changed media type before publishing a new value.
- PUT must carry `If-Match`. Use the successful response's new ETag. For an unknown error, narrow it with `isRestError` from `@azure/core-rest-pipeline` before reading `statusCode`. Propagate unrelated errors.
- On 412, fetch the current representation and reconcile the user's intent before retrying. On 409, check for a lock. Never silently unlock or fall back to an unconditional write.

See the [JavaScript client](https://learn.microsoft.com/en-us/javascript/api/%40azure/app-configuration/appconfigurationclient?view=azure-node-latest) and [REST conditions](https://learn.microsoft.com/en-us/azure/azure-app-configuration/rest-api-key-value).
