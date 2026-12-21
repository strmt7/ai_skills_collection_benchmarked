# Source and attribution

The Azure Pipelines examples, reference files, and original guide come from
`akin-ozer/cc-devops-skills` v1.0.0 at `7fe7595e4512f8ce43dcf956aa5190b96d627dd1`.
The included Apache License 2.0 applies to the upstream material.
[Publisher release](https://github.com/akin-ozer/cc-devops-skills/releases/tag/v1.0.0) · [Publisher license](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/LICENSE)

The collection rewrote the entry guide for repository-aware triggers and
on-demand reference loading. The maintained Go example propagates test failures
and publishes the raw results and available coverage files. The multi-stage
example runs staging on the production branch so production can require it in
the same run. The upstream files remain available in [guide provenance](provenance/original.SKILL.md),
[Go example provenance](provenance/original-go-cicd.yml), and
[multi-stage example provenance](provenance/original-multi-stage-cicd.yml).

The collection separates alternative YAML examples, distinguishes macro and
template evaluation, and declares the inputs used by the Node step template.
The pinned collection reference bytes are retained alongside the updates.
[YAML schema](provenance/original-yaml-schema.md) · [Templates guide](provenance/original-templates-guide.md) · [Best practices](provenance/original-best-practices.md)

The collection documents platform-specific artifact tasks and real task inputs. [Task reference provenance](provenance/original-tasks-reference.md)

The collection revised the Python pipeline to test a built wheel and pass it
to a project deployment script. The [original Python example](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/azure-pipelines-generator/examples/python-cicd.yml)
remains unchanged upstream at the pinned revision.

The collection updated the Node CI examples and task references. The basic,
multi-stage and reusable builds share explicit Jest reporting steps.
The original examples remain in the pinned source mirror.

The collection corrected deployment lifecycle hooks and canary increments,
aligned the Web App task with the published directory and added a shared
Linux health check. Failure notifications describe reporting only.

The collection updated task versions and input names against Microsoft's
v284 manifests. The Kubernetes deployment assumes an existing namespace.

Web App examples now take the health check hostname separately from the
resource name. Existing deployment template callers must pass healthHost.

The collection revised the matrix, timeout and PostgreSQL host job examples
to consume runtime selections and the assigned service port.
