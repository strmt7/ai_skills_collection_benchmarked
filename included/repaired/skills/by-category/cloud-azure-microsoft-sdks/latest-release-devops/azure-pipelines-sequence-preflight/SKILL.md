---
name: azure-pipelines-sequence-preflight
description: Check Azure Pipelines stage, job and step lists, deployment hooks and optional task manifest input names.
license: Apache-2.0
---

# Check an Azure Pipelines file

Use this check when an Azure pipeline has a missing mapping or a misplaced
list entry. Run it on the pipeline and each changed template separately.
It reads one UTF-8 YAML document and does not execute pipeline commands.

From this directory, install the pinned dependency in an isolated Python
environment and run the check.

```sh
python -m pip install --require-hashes -r requirements.txt
python preflight.py path/to/azure-pipelines.yml --json
```

Start at the reported line and column. For example, a bare command under
`steps` needs a step type such as `bash`. Check the shell and intended working
directory before choosing a type. Rerun after correcting the structure.

Check duplicate keys separately with the project's YAML linter. If using
`yamllint`, pass the chosen rules explicitly with `-c`. With `--strict`,
exit 2 means warnings only. The original lint wrapper runs without strict
mode and returns 3 when the linter is unavailable. Record that check as
skipped. The table below applies only to `preflight.py`.

| Exit | Result | What to do |
| --- | --- | --- |
| 0 | no_shape_issues | Continue to Azure validation. Only visible list shapes were checked. |
| 1 | issues | Fix each literal shape error. Review the deferred list too. |
| 2 | indeterminate | Resolve includes, expressions or unsupported forms in Azure. |
| 3 | invalid_input | Check file access, UTF-8 encoding, YAML syntax and nesting. |

The check follows literal stages, jobs and steps. For runOnce, rolling and
canary deployments it also follows preDeploy, deploy, routeTraffic,
postRouteTraffic, on.success and on.failure. Inspect failure hooks as carefully
as the normal path. A template can add steps that are invisible locally.

For a standalone `if`, `elseif`, `else` or `each` insertion, the tool checks
the visible list as part of its enclosing steps, jobs or stages. A path
ending in `.insertion[0]` points to the first item in that list. An issue
can occur in a branch the current run skips. Preview each relevant parameter
combination before promotion. Repeated YAML aliases are deferred after the
first visit in each list context.

## Check task input names

To check literal inputs, supply a local task.json from the publisher for
each task and major version. Repeat `--task-manifest` for additional files.
The tool reads the declarations offline. For example, from this directory
with a checkout of [Microsoft's tasks](https://github.com/microsoft/azure-pipelines-tasks)
beside it, run the following command.

```sh
python preflight.py pipeline.yml --json --task-manifest ../azure-pipelines-tasks/Tasks/PublishCodeCoverageResultsV2/task.json
```

Check the exact task version available to the target organization. For
example, PublishCodeCoverageResults@1 accepts codeCoverageTool. Version
2 omits that input. Use summaryFileLocation to select the actual report.
An unknown name or a name supplied twice through aliases produces an issue.
Compare the reported line with the publisher's declaration before editing.

With manifests, `tasks_checked` counts matched task steps. An unmatched
task, a computed reference or a dynamic input key remains deferred. Without
manifests, the tool checks sequence shapes only. It never validates input
values, required inputs, expressions, rollout settings or service behavior.
Check the task name and version even after a clean run. For example,
`task: 3` can pass lint, the original syntax validator and this check
without a manifest. Check triggers too. In the Azure Pipelines editor,
choose **More actions → Validate** and **Download full YAML** to inspect
the expanded plan before running it. Test with disposable targets.
The JSON field `azure_schema_validated` is always false. Diagnostics omit
local filenames and document excerpts.

Original instructions and the syntax component are in `provenance/`.
