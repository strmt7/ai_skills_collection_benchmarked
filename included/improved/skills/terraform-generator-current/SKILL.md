---
name: terraform-generator-current
description: Create or refactor Terraform or OpenTofu configuration and modules. Design typed inputs, stable for_each keys, outputs, validation and state migrations. Review planned creates, updates, replacements and deletes before deploying.
license: Apache-2.0
---

# Generate Terraform configuration

Start with the intended change and the existing state boundary. Identify the
root module, selected workspace, tool version, provider aliases, module
sources and deployment owner. Read the version constraints and lock file.
Use the actual provider schema and supported features for the target
runtime. Verify compatibility separately if both Terraform and OpenTofu
are supported.

## Design the smallest interface

- Trace each input to a resource, local value or output. Declare types and
  constraints. Decide whether null, empty, zero and false have different
  meanings. Test omitted properties and explicit overrides. Check for
  misspelled keys before object conversion discards extra attributes.
- Define merge precedence. A shallow merge replaces a nested value as a
  whole. Validate the final shape when composing defaults across modules.
- Prefer direct references for dependencies. Use data sources for required
  lookups whose values are available in the target environment. Avoid
  introducing remote reads into a local calculation.
- Expose the identifiers and values downstream callers need. Keep plans,
  state and machine-specific variable files private.

## Preserve resource identity

Choose stable keys known before planning. For independently managed
instances, use a map with `for_each` so inserting a key does not renumber
its neighbors. A key change changes the address. Distinguish disabling
a setting from removing a resource from the map. A disabled workload
might still need its identity and storage.

For existing resources, map old addresses to new ones explicitly. Check
the planned action for every move and every dependent resource. Do not
assume a move prevents replacement when an immutable argument also changes.
Preserve migration declarations for supported upgrade paths.

## Verify the change

Format, initialize in an appropriate isolated directory and validate. Use
local plan tests before any authorized environment plan. Check intended
values, unknowns, rejected inputs and outputs. A plan may read real systems
even when it makes no changes. Inspect the complete action list, including
deletes and replacements. Treat unexpected destruction as a reason to
stop and resolve the discrepancy. Keep applying changes separate from
writing and reviewing configuration.

Try the [local service map](references/plan.md) for executable examples of
typed overrides, defaults and stable addresses.
