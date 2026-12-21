---
name: workflow-call-inputs
description: Define and validate typed inputs for GitHub Actions reusable workflows, including when a manually dispatched workflow offers choice or environment inputs.
license: Apache-2.0
metadata:
  source: akin-ozer/cc-devops-skills
  source-commit: 7fe7595e4512f8ce43dcf956aa5190b96d627dd1
  revision-status: experimental-unbenchmarked
---

# Reusable workflow input types

This adaptation addresses input
types only; it does not qualify the source generator's other templates.

For `on.workflow_call.inputs`, GitHub requires each input's type to be
`boolean`, `number`, or `string`. Use a value matching the declared type for
an optional default. Here is a complete reusable workflow:

```yaml
name: Reusable input example
on:
  workflow_call:
    inputs:
      target:
        type: string
        required: true
      repetitions:
        type: number
        default: 2
      verbose:
        type: boolean
        default: false
jobs:
  show:
    runs-on: ubuntu-latest
    steps:
      - name: Show inputs
        env:
          TARGET: ${{ inputs.target }}
          REPETITIONS: ${{ inputs.repetitions }}
          VERBOSE: ${{ inputs.verbose }}
        run: printf 'target=%s repetitions=%s verbose=%s\n' "$TARGET" "$REPETITIONS" "$VERBOSE"
```

`workflow_dispatch` additionally supports `choice` and `environment` inputs;
those are not valid `workflow_call` input types. If a reusable workflow needs
one of those values, receive it as a string and check any allowed-value or
environment requirements appropriate to that workflow. Do not assume a
manual selection alone configures the called job's environment.

Check both the caller and the called workflow, including default values and
expressions. Validate the generated files with the project's available GitHub
Actions tooling and review current GitHub documentation. Static linting can
catch invalid definitions; it does not prove that a hosted run will succeed.
The [component controls](../../../../docs/research-workflow-call-inputs.md)
cover selected definitions and have not measured agent effectiveness.

## Connect the caller

Save the first example as `.github/workflows/reusable.yml`. In a second
workflow, call it at job level and pass named inputs under `with`. A local
`./` reference selects the same commit, so review both files together.

```yaml
name: Run the report
on:
  workflow_dispatch:
    inputs:
      target:
        type: choice
        options: [summary, detail]
        required: true
      verbose:
        type: boolean
        default: false
jobs:
  report:
    uses: ./.github/workflows/reusable.yml
    with:
      target: ${{ inputs.target }}
      verbose: ${{ inputs.verbose }}
```

Here the choice supplies a string. The Boolean stays typed through the
`inputs` context. Omitting `repetitions` uses the called workflow's default.

For each caller, list required keys, omitted defaults and extra keys.
Trace every expression back to its declared type. Check a false value
separately from omission. For example, a nonempty string such as `maybe`
or a numeric count is a poor substitute for a Boolean even when a linter
accepts it. Resolve ambiguous conversions at the source. When changing a
shared contract, update affected callers and check an incompatible caller
as a negative control. See GitHub’s [input passing rules](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows#passing-inputs-and-secrets-to-a-reusable-workflow).
