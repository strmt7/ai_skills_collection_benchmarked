# Which checks did a command actually run?

The same command name can select a different configuration, a different
package or no tests. We checked these examples on Windows and Linux.
The [recorded results](observations.json) describe tools and routing.
No model was evaluated.

## A directory can miss a test named directly

In a temporary project, set `python_files = ["check_*.py"]` under
`[tool.pytest.ini_options]` in the root `pyproject.toml`. Define one
`test_sum` in `src/unit/check_sum.py`. From the root, run
`pytest --collect-only src/unit`. Pytest 9.2.0 selected the case.
Add an empty `src/unit/pytest.toml` and compare the following arguments
to the same collection command.

| Target and options | Configuration | Test collected | Exit |
| --- | --- | --- | ---: |
| `src/unit` | `pytest.toml` | No | 5 |
| `--rootdir=. src/unit` | `pytest.toml` | No | 5 |
| `src/unit/check_sum.py` | `pytest.toml` | Yes | 0 |
| `-c pyproject.toml src/unit` | `pyproject.toml` | Yes | 0 |
| `.` | `pyproject.toml` | Yes | 0 |

[Pytest uses one configuration file](https://docs.pytest.org/en/stable/reference/customize.html).
A successful collection by filename can miss a discovery problem. Compare
the cases the ordinary suite selects with the cases it should include.

## The same lint exit can hide a different rule

In the same file, leave one unused import and a 112-column line
ending in a comment with several short words. In the root configuration,
set Ruff's width to 120 and select `F401` and `E501`. Compare
`ruff check --show-settings src/unit/check_sum.py` with
`ruff check --output-format json src/unit/check_sum.py`.

| Ruff 0.17.7 configuration | Width | Diagnostic | Exit |
| --- | ---: | --- | ---: |
| Project settings | 120 | Unused import | 1 |
| Add `src/unit/ruff.toml` selecting only `E501` | 88 | Long line | 1 |
| Explicit `--config pyproject.toml` | 120 | Unused import | 1 |
| Extend `../../pyproject.toml` in the local file, still selecting only `E501` | 120 | None | 0 |
| Override that width with `--line-length 90` | 90 | Long line | 1 |

[Ruff](https://docs.astral.sh/ruff/configuration/) and
[EditorConfig](https://editorconfig.org/) apply different inheritance
rules. The [conventions guide](../../../../included/improved/skills/repository-conventions-current/SKILL.md)
asks which rule applies at the specific file and invocation.

## A missing package can disappear behind exit zero

Using Node 26.15.1 and npm 12.2.3 offline, we created a root package
and two workspaces. The root and app each defined `check`. The app
also logged `precheck` and `postcheck`. The library defined no scripts.
Every script wrote its lifecycle event in the package that ran it.

| Invocation of `npm run check` | Events | Exit |
| --- | --- | ---: |
| At root | Root check | 0 |
| At root with `--workspaces` | All three app steps, missing library script | 1 |
| Add `--if-present` | All three app steps | 0 |
| Select the app by name | All three app steps | 0 |
| Run inside the app | All three app steps | 0 |
| Select the app with `--ignore-scripts` | App check only | 0 |
| Fail the app check with `--workspaces --if-present` | App precheck and check | 3 |

See the [workspace selector](https://github.com/npm/cli/blob/v12.2.3/docs/lib/content/commands/npm-run.md)
and [lifecycle order](https://github.com/npm/cli/blob/v12.2.3/docs/lib/content/using-npm/scripts.md).
The [declaration checker](../../../../included/improved/skills/claude-md-generator-current/references/workspace.md)
compares named manifests without running them. Verify actual events
separately. A declared command may be a placeholder.

## What should an agent retain?

Keep the input, selected scope, conflicting evidence and outstanding
decision. The [context guide](../../../../included/improved/skills/context-budget-current/SKILL.md)
and [handoff guide](../../../../included/improved/skills/strategic-compact-resume/SKILL.md)
distinguish a report from proof that the current task is complete.
The [client's loading rules](https://code.claude.com/docs/en/memory)
also matter when a new instruction file can displace a shared one.

The research measures different outcomes. A [study of 124 pull
requests](https://arxiv.org/abs/2601.20404) reported lower median runtime.
[Repository-level experiments](https://arxiv.org/abs/2602.11988)
found higher average inference cost without consistent success gains.
[A two-agent ablation](https://arxiv.org/abs/2607.27250) found no
measurable correctness gain in its sample. An [instruction adherence
study](https://arxiv.org/abs/2605.10039) tested annotation compliance,
a different outcome from successful task completion. Measure these
effects separately before adopting a broader default.

On twelve local examples fixed before editing, the revised library
offered a guide for three of four explicit requests, none of four
indirect requests and none of four nearby tasks. It ranked the
instructions guide above the conventions guide for one explicit request
and abstained. These examples exercise routing only. They are ineligible
for model confirmation.
