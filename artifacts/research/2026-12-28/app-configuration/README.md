# Azure App Configuration SDK checks

The two examples exercise a conditional refresh and a versioned replacement of a full text setting. These are offline SDK checks. They do not measure skill effectiveness or contact an Azure store.

## Why these cases matter

The pinned Python guide and its acceptance notes use `ConfigurationSettingFilter`. Importing that name fails with 1.10.1. The [Python client](https://learn.microsoft.com/en-us/python/api/azure-appconfiguration/azure.appconfiguration.azureappconfigurationclient?view=azure-python) accepts a list of filters directly. The check constructs `ConfigurationSettingsFilter` and binds arguments to the public method signature. It does not create or poll a snapshot.

The TypeScript acceptance notes put `etag` in the options of `getConfigurationSetting`. With 1.13.2 and TypeScript 7.1.2 a literal options object fails with TS2353. Passing the same properties in a variable compiled but produced no conditional header. The [JavaScript client](https://learn.microsoft.com/en-us/javascript/api/%40azure/app-configuration/appconfigurationclient?view=azure-node-latest) takes the version on the identifier. The check inspects the actual header after SDK serialization.

For each SDK the transport supplies a labeled and an unlabeled setting in separate runs. Each run checks a first read, an unchanged read, a changed read, a successful replacement, a changed media type, a missing key, a lock and a lost update. It checks metadata and [conditional headers](https://learn.microsoft.com/en-us/azure/azure-app-configuration/rest-api-key-value), rejects invalid write inputs and fails on unexpected requests. Status codes come from the fixture. The tests cover neither provider refresh scheduling nor authentication, retries under load or live service behavior.

## Reproduce outside the checkout

Copy this directory into an empty scratch location. Beside the checks, copy `examples/settings.py` from the installed `azure-appconfiguration-python` guide and `examples/settings.ts` from `azure-appconfiguration-typescript`. Use a fresh Python 3.14 virtual environment and Node 24 with npm. Package installation needs registry access. The checks use in-memory transports and require no account or environment settings.

```sh
python -m pip install --require-hashes --only-binary=:all: -r requirements.lock
python -B check_python.py
npm ci --ignore-scripts --no-audit --fund=false
npm exec --offline -- tsc --ignoreConfig --strict --module NodeNext --target ES2023 --types node --noEmitOnError check_node.ts
node check_node.js
```

Each check should print `Both label cases passed`. When a check fails, compare the emitted label, conditional header and body against the requested operation before changing an expected value. Keep generated JavaScript and dependency directories in the scratch location.
