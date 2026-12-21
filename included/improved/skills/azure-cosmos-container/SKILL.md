---
name: azure-cosmos-container
description: Create missing Azure Cosmos DB NoSQL containers or inspect existing partition and TTL settings with a portable Python CLI. Use for explicit database and container IDs, hierarchical partition keys, and machine-readable output.
license: MIT
---

# Azure Cosmos DB containers

Use a project-owned Python environment with `azure-cosmos==4.17.2`. Add `azure-identity` for Microsoft Entra authentication.

Set `COSMOS_ENDPOINT` to the intended account URL. The CLI uses `COSMOS_KEY` when supplied and `DefaultAzureCredential` otherwise. Keep credentials in the environment. Confirm the account and capacity mode before creating resources.

```sh
python scripts/setup_cosmos_container.py --database app --container orders \
  --partition-key /tenant /day --ttl 90 --throughput 400 --output json
python scripts/setup_cosmos_container.py --database app --container orders --info --output json
```

Run from this skill directory or pass the absolute path to the script.

- **Inspect first.** Use `--info` with the database, container and output format. Creation options are rejected. Compare the returned settings with your requirements before deciding whether to create anything.
- **Create missing resources.** Omitting `--info` can create both the database and container. Supply partition paths in order. For a serverless account, use `--serverless` or omit dedicated throughput. Each `--composite-index` takes two or more absolute property paths in order, such as `/tenant /day`. [Composite indexes](https://learn.microsoft.com/en-us/azure/cosmos-db/index-policy#composite-indexes)
- **Check the result.** The helper compares partition paths and any requested TTL. Existing containers retain their settings. A successful exit does not confirm that an existing indexing policy or throughput matches the creation options.

JSON output contains the observed container properties. Diagnostics go to stderr. Read-only inspection returns the partition, TTL, and indexing settings from one container read. Use the actual workload and account limits when deciding on partition paths and indexing. [Partitioning](references/partitioning.md) · [Query patterns](references/query-patterns.md)

The native controls used the released SDK with a local transport. The original source and license accompany this maintained package. [Provenance](NOTICE.md)
