---
name: loki-storage-config-current
description: Generate or revise a Grafana Loki storage configuration with an explicit log retention period. Use for validating that a Loki configuration preserves the requested retention across deployment modes.
license: Apache-2.0
compatibility: Python 3.11 or newer for generation. The base configuration profiles were verified with Loki 3.7.11.
metadata:
  status: experimental-unbenchmarked
---

# Configure Grafana Loki storage and retention

Determine the target Loki version, deployment mode, object store, current schema
periods and intended global retention. Keep historical schema dates for data
already stored. Review retention and stream overrides before changing existing
storage. [Storage](https://grafana.com/docs/loki/latest/configure/storage/) · [Retention](https://grafana.com/docs/loki/latest/operations/storage/retention/)

From the skill directory, generate a draft at a new path. This example uses
local filesystem storage for a monolithic validation fixture.

```sh
python scripts/generate_config.py --mode monolithic --storage filesystem \
  --retention-days 0 --output loki-draft.yaml
loki -config.file=loki-draft.yaml -verify-config=true
```

Zero writes `0s` for the global period. Omitting the option preserves the
mode's default of 30 days for monolithic, 90 for simple scalable, or 180 for
microservices. Positive whole days are written verbatim as a duration. Negative
days fail generation. Inspect tenant or stream overrides and the object store's
lifecycle policy separately. [Loki duration contract](https://github.com/grafana/loki/blob/v3.7.11/pkg/validation/limits.go)

The Loki 3.7 format places query timeout under `limits_config` and frontend
options under `frontend`. The generator defaults the compactor delete-request
store to the selected storage backend. The legacy `sqlite` and `boltdb` values
choose the metadata database format. Qualify optional parameters and the
actual deployment separately from static configuration parsing. [Configuration examples](https://grafana.com/docs/loki/latest/configure/examples/configuration-examples/)
