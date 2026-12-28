---
name: azure-appconfiguration-python
description: Debug Azure App Configuration conditional reads, concurrent writes and snapshots in Python with AzureAppConfigurationClient from azure-appconfiguration. Use when a label selects the wrong setting, refresh loses cached values or a writer overwrites concurrent edits.
compatibility: Python with azure-appconfiguration. Offline tests need an injected transport. A service operation requires separate access to the intended store.
license: MIT
---

# Read and change Azure App Configuration safely in Python

Identify the installed SDK, store endpoint, exact key and label. Reproduce the failing call with a redacted fixture. Keep values, connection strings and auth headers out of logs. For application-wide refresh, first check whether a configuration provider already owns selection, precedence and refresh.

## Trace one version (`trace-setting`)

Read the caller and tests. Follow a full `get_configuration_setting(key=key, label=label)` result to the cache and back to the writer. `None` selects the unlabeled setting. A list filter may return several labels. Never choose the first result as a fallback. Report the first point where store, key, label or version changes. Leave state untouched.

Use the sync client as a context manager. In async code use the client from `azure.appconfiguration.aio`, an async credential when applicable and `async with`. Await the individual reads and writes. Close resources you own even when a call raises.

## Design a regression (`test-setting`)

Use [the sync example](examples/settings.py) for a complete `text/plain` read from the same store. Give the fixture labels with different values and tags. Record requests with a fake transport. Stop after writing tests unless execution is authorized.

- For refresh, supply the saved ETag and `MatchConditions.IfModified`. The client returns `None` for an unchanged setting. Keep the old representation. A missing setting raises a separate error.
- For replacement, build a new setting with the intended value, metadata and identity. Pass the original ETag and `MatchConditions.IfNotModified` to `set_configuration_setting`. An unconditional set can create or overwrite. A wildcard only tests existence.
- Simulate another writer advancing the version before the replacement. Assert that the losing caller keeps its original value, surfaces the conflict and issues no unconditional retry. Use a fresh read and resolve intent before another write.

Avoid rewriting a feature flag, Key Vault reference or partially selected object as plain text. After a successful write, cache the returned setting and its new version.

## Verify the request (`verify-setting`)

Run existing isolated tests. Confirm the label and the actual `If-None-Match` on GET and `If-Match` on PUT. Check 304 reuse, 404 absence, 409 lock and 412 version conflict separately. For a locked setting, stop and report the lock. List untested cases and distinguish serialization from a service response.

For deployment snapshots check the installed signature before creating anything. With 1.10.1 import `ConfigurationSettingsFilter` from `azure.appconfiguration`. The sync call takes filters directly.

```python
from azure.appconfiguration import ConfigurationSettingsFilter

filters = [ConfigurationSettingsFilter(key="ui.*", label="preview")]
snapshot = client.begin_create_snapshot(name=snapshot_name, filters=filters).result()
```

Only run this creation step when explicitly authorized. Check the selected keys and labels against the deployment plan. Snapshot creation alone does not roll back an application.

See the [Python client](https://learn.microsoft.com/en-us/python/api/azure-appconfiguration/azure.appconfiguration.azureappconfigurationclient?view=azure-python) and [REST conditions](https://learn.microsoft.com/en-us/azure/azure-app-configuration/rest-api-key-value).
