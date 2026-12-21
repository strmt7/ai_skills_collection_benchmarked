---
name: terraform-validator-current
description: Validate Terraform and OpenTofu modules, diagnose HCL and input errors, review plan changes and interpret CLI diagnostics, warnings, preconditions, checks and detailed exit codes.
license: Apache-2.0
---

# Validate Terraform and OpenTofu changes

Identify the root module, executable and version, working directory,
selected workspace, variable sources and intended resource changes. Check
the repository's version constraints, provider locks, module sources and
existing validation jobs. Use the same engine as the target environment.
If compatibility with both engines matters, run each in a separate copy.

## Match the check to the question

- **Formatting.** Run `terraform fmt -check -diff` on the intended files.
  Keep the diff local when it contains input values. A formatting failure
  says nothing about whether a particular deployment will succeed.
- **Configuration.** In an isolated copy of the complete module tree, run
  `terraform init -backend=false -input=false` and `terraform validate -json`.
  Preserve the checked-in dependency selections. Where a complete provider
  lock exists, use `-lockfile=readonly` during initialization. Initialization
  can fetch modules and providers. If these are unavailable, identify the
  missing dependency and report the check as incomplete.
- **Inputs and behavior.** Use representative values, including boundaries,
  omitted fields and explicit nulls. Exercise conditions with a plan or
  reviewed plan-only tests. A successful validation can coexist with a
  rejected input. A failed advisory check can leave a plan usable.
  Try the [local capacity example](references/validation.md).
- **Deployment impact.** Review a plan against the intended state only
  when that environment is in scope. Backend-free initialization does
  not reproduce remote state. Planning can contact providers and execute
  data sources. Inspect test files before running them because tests can
  apply infrastructure.

## Interpret results

For OpenTofu, use `tofu` in place of `terraform`. Capture process status,
stdout and stderr separately. Read validation JSON as one document and
plan JSON as a stream of events. If a command fails before producing
structured output, preserve the failure category. Never infer success
from an empty diagnostic list.

In a saved plan, compare resource addresses and actions with the requested
change. Investigate replacements, deletions, drift, moved addresses and
output changes. Trace unexpected actions to their inputs before editing
the configuration. Separate values known now from checks deferred until
apply. Keep state, plan files and raw diagnostics private.

Return the engine version, checks run, first actionable cause, affected
source location, smallest correction and rerun result. Name untested
workspaces and unresolved warnings. Keep dependency upgrades, state
changes and applies outside a validation-only task.
