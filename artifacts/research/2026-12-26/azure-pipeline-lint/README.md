# Which check caught the pipeline error?

Use the [preflight guide](../../../../included/repaired/skills/by-category/cloud-azure-microsoft-sdks/latest-release-devops/azure-pipelines-sequence-preflight/SKILL.md)
for malformed lists. Check duplicate keys with a YAML linter. Confirm
task references, triggers and expanded templates in the [Azure Pipelines
editor](https://learn.microsoft.com/en-us/azure/devops/pipelines/get-started/yaml-pipeline-editor?view=azure-devops).
A zero exit from all local commands can still miss a bad task reference.

These are **software regression controls**. No model or Azure service
was involved. All four columns show exit codes. Python 3.14.11 on
Windows and Linux produced identical results with PyYAML 6.0.4,
yamllint 1.38.0 and pathspec 1.1.1.

| Input | Lint | Strict lint | Original syntax | Sequence preflight |
|---|---:|---:|---:|---:|
| One script step | 0 | 0 | 0 | 0 |
| Trailing space after script | 0 | 2 | 0 | 0 |
| Duplicate top-level steps key | 1 | 1 | 0 | 2 |
| Bare string under steps | 0 | 0 | 0 | 1 |
| Bare string under jobs | 0 | 0 | 0 | 1 |
| Bare string under stages | 0 | 0 | 0 | 1 |
| Task name without version | 0 | 0 | 1 | 0 |
| Numeric task reference | 0 | 0 | 0 | 0 |
| Steps set to a scalar | 0 | 0 | 1 | 1 |
| Boolean trigger | 0 | 0 | 0 | 0 |
| Unquoted variable key `on` | 0 | 0 | 1* | 0 |
| Bare command inside runOnce deploy steps | 0 | 0 | 0 | 1 |
| Extends with local steps | 0 | 0 | 0 | 2 |
| Unclosed sequence | 1 | 1 | 1 | 3 |
| Empty file | 0 | 0 | 1 | 3 |

\* The original syntax checker raised a TypeError when PyYAML interpreted
the key as a boolean. The trigger produced a warning and exit 0. Check
[trigger shapes](https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/trigger?view=azure-pipelines)
and [task declarations](https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/steps-task?view=azure-pipelines)
separately. Preflight exit 2 means unresolved and 3 means invalid input.

## Reproduce the differences

Use an isolated environment with the versions above. Set `original` to
the [pinned validator](../../../../included/skills/by-category/cloud-azure-microsoft-sdks/latest-release-devops/azure-pipelines-validator) and
`overlay` to the [maintained preflight](../../../../included/repaired/skills/by-category/cloud-azure-microsoft-sdks/latest-release-devops/azure-pipelines-sequence-preflight).
Use an absolute path for `file`. For the numeric case, save these two
lines followed by a newline.

```yaml
steps:
  - task: 3
```

```sh
python -m yamllint -c "$original/assets/.yamllint" "$file"
python -m yamllint -c "$original/assets/.yamllint" --strict "$file"
python "$original/scripts/validate_syntax.py" "$file"
python "$overlay/preflight.py" "$file" --json
```

Run each command separately to retain all four outcomes. Replace the
list entry with `- echo hello` to reproduce the bare-step case. For the
duplicate case, repeat the entire mapping with different script commands.

The [lint configuration](https://yamllint.readthedocs.io/en/stable/configuration.html) determines warning
severity. The pinned rule file enables [duplicate key checks](https://yamllint.readthedocs.io/en/stable/rules.html).
The Linux wrappers preserved the direct exit codes for the ordinary
script, trailing space, duplicate key and parse error in disposable
copies with LF endings and filenames containing spaces. The lint wrapper
returned 1 for absent input and 3 without a linter. The Python wrapper
used its existing PyYAML branch. Its installation fallback was not run.

Compared with the [original commit](https://github.com/akin-ozer/cc-devops-skills/tree/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/azure-pipelines-validator),
the three scripts match the Git blobs exactly. The ignore and rule files
have an added final newline. The immutable mirror remains unchanged.
