---
name: azure-pipelines-generator
description: Generate or revise Azure Pipelines YAML for CI, deployment, or reusable templates. Select the repository provider, pipeline shape, and closest local example before writing.
license: Apache-2.0
---

# Azure Pipelines generator

Generate a pipeline or template for the requested repository. For a validation request, use the installed Azure Pipelines validator.

## Choose inputs and an example

Confirm the repository provider, target branches, language and package manager, existing build and test commands, and required reports or artifacts. For deployment, identify the requested environments, branch gates, service connection and variable names, and artifact passed between stages. Ask for details that change pipeline behavior. State any assumptions used for a draft.

| Request | Open the matching example |
| --- | --- |
| Basic CI | [Build and test](examples/basic-ci.yml) |
| Language-specific CI | [.NET](examples/dotnet-cicd.yml) · [Python](examples/python-cicd.yml) · [Go](examples/go-cicd.yml) |
| Build, publish, or deploy | [Multi-stage pipeline](examples/multi-stage-cicd.yml) · [Docker and Kubernetes](examples/kubernetes-deploy.yml) |
| Reusable templates | [Template consumer](examples/template-usage.yml) · [Build steps](examples/templates/build-template.yml) · [Deployment stages](examples/templates/deploy-template.yml) |

For a snippet, read the matching section and return the smallest usable YAML. Open the [schema](docs/yaml-schema.md) for unfamiliar structure, the [task reference](docs/tasks-reference.md) for task inputs, the [template guide](docs/templates-guide.md) for parameter or expansion questions, and [best practices](docs/best-practices.md) for broader design review.

## Write the pipeline

- Use YAML `pr` for GitHub and Bitbucket Cloud pull requests. Azure Repos Git uses a build validation branch policy for pull requests. Adapt the `pr` examples to the repository provider. [Pull request schema](https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/pr?view=azure-pipelines)
- Keep `stages`, `jobs`, and `steps` templates at the matching level. An omitted stage dependency keeps the default order. Use `dependsOn: []` for a stage with no stage prerequisites. [Templates](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/templates?view=azure-devops&pivots=templates-includes) · [Stage schema](https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/stages-stage?view=azure-pipelines)
- Pin a supported agent image and task major versions, name key steps, and set a timeout on long jobs. Match report formats and paths to the repository's test commands. Preserve failing test exits and retain the generated reports. Cache repeat installs when the lockfile identifies the inputs.
- Use deployment jobs with the declared environment, branch conditions, named service connections, variables, and immutable image tags. Environment approvals are configured in Azure DevOps. Use the deployment template's reminder to point to those settings.

Replace the sample deployment and smoke-test commands with those of the target application. Check that the release branch can satisfy every declared stage prerequisite.

## Verify and return

For a complete pipeline, run the installed validator, fix its findings, and rerun it. When only local checks are available, verify YAML, the stage and job hierarchy, local template paths, task input names, and requested build and deployment settings. State which checks ran. Label snippets and documentation examples by their actual validation scope.

Return the YAML or changed files, required project setup, validation result, assumptions, and references that affected the output. Use the [official YAML schema](https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/?view=azure-pipelines) when the local guidance leaves a provider or task-version question open.
