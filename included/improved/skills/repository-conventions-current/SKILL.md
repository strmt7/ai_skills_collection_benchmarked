---
name: repository-conventions-current
description: Check imported or generated repository convention profiles against the current project before applying them. Use during repository onboarding or when copied guidance conflicts with current instructions, manifests, tooling or CI.
license: MIT
---

# Verify repository conventions

## Check a proposed rule (`review-profile`)

Name the target file, the decision and the source of the proposed rule.
A profile imported from another project still describes that project.
A historical example does not establish policy. If the task gives only
a profile, list the local evidence needed to accept or reject the rule.

For instance, “the formatter uses 120 columns” leaves open which
formatter, version, directory and flags apply. A style preference
cannot override a requirement. Report unresolved conflicts explicitly.

## Resolve the rule for one file (`resolve-setting`)

Start with the instructions that govern the change. Follow the actual
launcher from its working directory to the configuration for that path.
Check inherited options, command-line overrides and one nearby example.
Record any difference between required policy and tool behavior.

Different tools combine settings differently. [Ruff](https://docs.astral.sh/ruff/configuration/)
normally selects the closest applicable configuration. Check `extend`
for explicit inheritance. [EditorConfig](https://editorconfig.org/) can
combine matching properties from several files. Compare effective values
for the same file before attributing a difference to the editor.

- Follow recorded path history through renames. Preserve the source
  project, revision and evidence. A commit title cannot establish
  migration frequency, architecture or test coverage.
- Use the project's branch, attribution and publication rules. Never
  copy another contributor's identity or change global configuration.
- Preserve the supported OS and harness. Resolve paths from the project
  or explicit settings. Avoid global hooks and unrequested migrations.
- Look at error handling in the caller. Inside an existing async function,
  let an operation fail directly when there is no recovery or added context.

```typescript
return await operation();
```

When adding context, preserve the cause and cancellation behavior.

## Check actual selection (`verify-selection`)

Use the authorized project runner. Compare the intended target with the
files, rules or cases the normal command actually selected. When Ruff is
in use, check `ruff check --show-settings FILE` with the project's
launcher and options. A formatter width alone does not enable a lint rule.
Keep the settings output private. Report only relevant differences.

## Check pytest discovery (`check-discovery`)

In a trusted checkout, compare the ordinary suite and the nested target
using the same environment and `pytest --collect-only`. Collection
can execute project code. Record the configuration file and case IDs.
An empty nested `pytest.toml` can change discovery in pytest 9.
Naming a file directly may collect a test the directory run misses.
[`--rootdir`](https://docs.pytest.org/en/stable/reference/customize.html)
does not force a configuration file. Use `-c` only for an intentional
comparison. Report which cases were collected and which actually ran.
