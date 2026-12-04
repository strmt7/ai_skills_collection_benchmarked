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
