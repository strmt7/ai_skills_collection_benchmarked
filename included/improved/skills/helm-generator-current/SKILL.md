---
name: helm-generator-current
description: Create or repair Helm charts, values schemas and Kubernetes templates. Diagnose unexpected defaults, optional resources, chart packaging, deployment selectors and upgrade behavior with local Helm renders.
license: Apache-2.0
---

# Generate a Helm chart

Identify the Helm major version, supported Kubernetes versions, target
namespace, release name constraints and workload contract. For an existing
chart, compare the released package and values with the proposed change.
Preserve existing value paths and types or document a migration. Check
which files are generated before replacing helpers or templates.

## Preserve caller intent

- Put defaults in `values.yaml`. Declare required keys, types and bounds in
  `values.schema.json`. Check the merged values, including overrides from
  files and the CLI. Keep string identifiers and typed flags distinct.
- Helm's `default` function treats zero and false as empty. A fallback of
  one replica can silently restart a deliberately scaled-down deployment.
  Use the merged value directly. For truly optional keys, distinguish
  absence with `hasKey` on a known map. Test null separately.
- Quote strings that resemble numbers or booleans. Render lists and maps
  with the required indentation. In loops preserve the root context for
  helpers that use release or chart metadata.

## Trace the rendered references

Keep deployment selectors stable across upgrades and match pod labels.
Check service selectors and target ports against the actual workload.
For autoscaling, identify the owner of replica count and test the transition
between fixed and managed scaling. Review disruption and rollout behavior.

Gate an optional resource, its consumers and its rollout annotations
together. A checksum include requires a real template even if the default
render never takes that branch. Keep per-release names consistent. Separate
custom resource definitions from their instances and verify controller
availability and upgrade ownership.

## Verify the deliverable

Run strict lint, render defaults and overrides, then package the chart and
repeat against the archive. Inspect the archive contents. Check edge cases
and rejected inputs, exact value types, cross-resource references and
unexpected differences between repeated renders. Compare proposed output
with the installed release privately. Keep rendered configuration out of
public logs.

Local rendering cannot establish cluster admission, controller behavior or
successful upgrades. Run authorized deployment tests separately and report
the exact environment and gaps. Start with the [offline chart exercise](references/render.md).
