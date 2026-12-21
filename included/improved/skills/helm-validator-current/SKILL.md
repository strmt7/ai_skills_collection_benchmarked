---
name: helm-validator-current
description: Validate Helm charts, troubleshoot Kubernetes template rendering and upgrades, check values schemas, and trace Service selectors and target ports across releases with Helm 3 or 4.
license: Apache-2.0
---

# Validate a Helm chart

Start from the deployment command or its declared inputs. Record the Helm
version, chart version, release name, namespace, ordered values files and
overrides, target Kubernetes version and required APIs. Identify what
should change and which resource identities must survive the upgrade.
Use synthetic values in shared reproductions.

## Reproduce the rendered objects

1. Inspect the chart and its locked dependencies. If dependencies are
   missing, reconstruct them from the lock in an isolated copy using the
   approved sources. Flag missing pins or unexpected dependency changes.
2. Run `helm lint --strict` and `helm template` with the intended values.
   Compare defaults, actual overrides, disabled components and boundary
   inputs. Include a wrong-type case when type coercion could change
   behavior. Check for string values such as `"false"` and numeric zero.
3. Render the previous and proposed versions with the same release
   identity. Also test the proposed chart with `--is-upgrade`. Set
   `--kube-version` and `--api-versions` for relevant capability branches.
   These flags simulate inputs. They cannot establish live API availability,
   lookup results, admission behavior or successful rollout.
4. Package in a temporary directory, inspect the archive and repeat the
   render checks against the archive. Check for missing files, especially
   dependencies and assets referenced through `.Files`.

## Check relationships after rendering

Parse every YAML document. Index resources by API group, kind, effective
namespace and name. Report unexpected collisions, omissions or replacements.
Compare workload selectors with the previous release before accepting a
template change. For equality selectors, require every selected key and
value on the intended Pods. Additional Pod labels are allowed. Evaluate
selector expressions separately.

Trace Services through selectors to Pods and named ports. Test a neighboring
release in the same namespace to catch selectors that are too broad. Resolve
configuration references and verify that optional objects and their
consumers appear together. Check custom resources against the relevant
versions of their schemas and report any unavailable schemas.

Use the [routing exercise](references/validation.md) for a local example.
Report the smallest failing values, rendered object and field, expected
relationship, proposed correction and rerun result. Separate local checks
from any explicitly authorized cluster verification.
