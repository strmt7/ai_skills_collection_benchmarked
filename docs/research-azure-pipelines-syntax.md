# Azure Pipelines sequence preflight

The pinned Azure Pipelines validator's syntax component accepted four tested
bare scalar entries at the step, job and stage levels. Microsoft documents
[step](https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/steps?view=azure-pipelines),
[job](https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/jobs?view=azure-pipelines)
and [stage](https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/stages?view=azure-pipelines)
sequences. Template expansion also permits [step-list insertion](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/template-expressions?view=azure-devops),
so a scalar template expression cannot be treated as an ordinary bare literal.

The optional [sequence preflight](../included/repaired/skills/by-category/cloud-azure-microsoft-sdks/latest-release-devops/azure-pipelines-sequence-preflight/SKILL.md)
checks a narrow set of statically visible literal shapes and reports unresolved
template forms separately. It is not Azure schema validation: for instance, it
does not check task versions, although the original component caught a missing
version in the control. A zero exit status is not a pipeline validity claim.
Validate and run the result in the intended Azure service.

In the first revision, nine independent local YAML controls were run against the pinned original and
the preflight on Windows and Linux. The original accepted all four bare
entries, while the preflight reported them; both accepted the ordinary case,
and the preflight marked the two template cases indeterminate. An explicit
CP1252 stdout control caused the original to raise `UnicodeEncodeError`; the
preflight produced ASCII JSON. Ordinary controls used UTF-8 mode. These results
do not establish how every Windows environment is configured. Raw streams are
retained outside the repository; [result digests and reproduction](../artifacts/repaired-skill-readiness/azure-pipeline-sequence-preflight-v1/qualification.json)
describe that revision. No Azure service or coding-agent benchmark was run.

The pinned and observed upstream versions have identical `SKILL.md` and syntax
component blobs, but other files in that upstream skill changed. The original
mirror remains unchanged, and its other components were not assessed here.

## Deployment hooks

The [Microsoft editor schema](https://github.com/microsoft/azure-pipelines-vscode/blob/e8090fd525cd6ba47d7685c698f3f51983e298c6/service-schema.json)
defines preDeploy, deploy, routeTraffic, postRouteTraffic and both outcomes
under on for runOnce, rolling and canary. The local preflight now follows
their literal step lists. It reports nested template references separately.
YAML errors retain available line and column numbers without copying source
text or local file paths into diagnostics.

In the [second revision](../artifacts/repaired-skill-readiness/azure-pipeline-sequence-preflight-v2/qualification.json),
each of 18 strategy and hook pairs had two controls. Both tools accepted
every mapped Bash step. The pinned syntax component also accepted all 18
bare commands. The preflight identified the exact step in all 18. Both
platforms replayed the same fixtures, so this is one set of 36 controls.
These controls isolate step shape. They do not measure deployment success.

The [pinned validator](https://github.com/akin-ozer/cc-devops-skills/tree/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/azure-pipelines-validator)
and revision 276af751e659315aaf56d3ad13d7c26f4e72e28a each contained
22 files. Only .gitignore, examples/basic-pipeline.yml and
scripts/test_regressions.py differed. The deployment and failure-hook
examples matched the mirror after newline normalization. Both syntax
tools accepted those two files locally. No pipeline commands were run.

To reproduce from the repository root, install the preflight requirements
in an isolated environment. Run
`python artifacts/repaired-skill-readiness/azure-pipeline-sequence-preflight-v2/compare_hooks.py`.
For the nine original controls use the first revision's reproduce.py with
the preserved syntax file as --validator, the current preflight.py as
--preflight and a new private directory as --output. Keep raw logs local.

## Conditional list insertions

The [Microsoft editor parser](https://github.com/microsoft/azure-pipelines-language-server/blob/df57853f43d58db42253476fffacb745553f56f7/language-service/src/parser/yamlParser.ts#L212-L245)
visits sequence items inside compile-time expressions. The preflight checks
literal lists under standalone if, elseif, else and each directives. It keeps
the surrounding list type, records the source location and defers the actual
expansion. An expression used as a dynamic field name does not establish a
list of steps. Repeated aliases are checked once per list type.

The [third revision](../artifacts/repaired-skill-readiness/azure-pipeline-sequence-preflight-v3/qualification.json)
adds 24 comparisons to the earlier 45. Each directive appears at each of
three levels with a mapped entry and a bare scalar. The source syntax
component exited successfully for all 24. The preflight flagged all 12 bare
entries and deferred the 12 mapped cases without reporting a shape issue.
Windows and Linux agreed. These comparisons do not predict which branches
run or how often a model produces correct pipelines.

Run `python artifacts/repaired-skill-readiness/azure-pipeline-sequence-preflight-v3/compare_insertions.py`
from the repository root in the same isolated environment. The earlier runners
also work with the current preflight. Compare results with the matching
revision and interpreter. Historical digests refer to the earlier tool bytes.

The upstream step walker enumerates mapped steps for later checks. It
returned the expected mapped steps across these 24 inputs and omitted the
bare entries. Its enumeration alone cannot establish that the input was
well formed. The three upstream template examples remained indeterminate in
the preflight because their expansion or includes depend on Azure.

## Offline task input checks

The [fourth revision](../artifacts/repaired-skill-readiness/azure-pipeline-sequence-preflight-v4/qualification.json)
adds an optional task manifest check. The pinned basic and multi-platform
examples both supply codeCoverageTool to PublishCodeCoverageResults@2.
That key appears in the [v1 declaration](https://github.com/microsoft/azure-pipelines-tasks/blob/cb06f28c1c42e5b8649e3d05393d72432f6ee737/Tasks/PublishCodeCoverageResultsV1/task.json)
and is absent from [v2](https://github.com/microsoft/azure-pipelines-tasks/blob/cb06f28c1c42e5b8649e3d05393d72432f6ee737/Tasks/PublishCodeCoverageResultsV2/task.json).
The newer upstream basic example at 276af751e659315aaf56d3ad13d7c26f4e72e28a
adds NuGet caching and still uses that key. The preflight reported it in
all three inputs. The multi-platform job also requires Azure matrix expansion.

To reproduce the eight new comparisons, use a checkout of Microsoft's
azure-pipelines-tasks at the linked revision with unmodified file bytes.
From this repository root, run the command below with its Tasks directory.

```sh
python artifacts/repaired-skill-readiness/azure-pipeline-sequence-preflight-v4/compare_inputs.py ../azure-pipelines-tasks/Tasks
```

Each of four task versions received one declared key and one taken from
a different version or task. The source syntax component accepted all eight.
The manifest check accepted four declared keys and reported the other four
on Windows and Linux. Both platforms also replayed the previous 69 cases.
These are key membership checks. The placeholder values are never executed.
The results say nothing about required inputs, value compatibility or the
versions installed in an Azure organization.
