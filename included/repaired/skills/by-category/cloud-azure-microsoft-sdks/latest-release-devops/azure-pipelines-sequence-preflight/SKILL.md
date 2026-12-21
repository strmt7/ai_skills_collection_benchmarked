---
name: azure-pipelines-sequence-preflight
description: Locate malformed Azure Pipelines stage, job and step lists, including deployment hooks, before service validation.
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

The check cannot verify task versions, expressions, rollout settings or
service behavior. For example, a missing task version can pass here and fail
the original syntax validator. Preview the expanded plan in Azure DevOps
and test it with disposable targets. The JSON field `azure_schema_validated`
is always false. Diagnostics omit local filenames and document excerpts.

Original instructions and the syntax component are in `provenance/`.
