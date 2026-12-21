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

The multi-stage example publishes a deployable dist directory once. Configure separate staging and production Linux Web Apps, a service connection and a direct HTTP 2xx health endpoint on each app. Check that the release branch can reach staging and that production requires successful staging on that same run. A [custom condition](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/conditions?view=azure-devops) replaces the default success check. Keep succeeded() alongside the branch test. Verify a failed health check blocks promotion in a test environment before enabling production.

## Verify delivery

Trace one artifact from publication through download to the deploy task.
The reusable build publishes the contents of the dist directory. The web
app template consumes that directory. If the project needs a ZIP, build
and test that archive explicitly.

Use [postRouteTraffic](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/deployment-jobs?view=azure-devops)
for health checks after routing traffic. Copy the [shared health step](examples/templates/check-health.yml)
with the .NET, Go, Kubernetes and web app examples. It requires Bash and curl
on Linux. For Web Apps, set stagingHost and productionHost
to each app's actual hostname. Use the defaultHostName returned by Azure or
a configured custom domain. The reusable template requires healthHost.
Never construct a hostname from the resource name. Verify the responding
environment and build identity when a shared route could serve an older build.
The example checks availability only. It expects a direct HTTP 2xx
within 20 seconds. A redirect to a sign-in page must fail. If readiness
requires a particular response body, check that too. A failure message
does not roll back a deployment.

## Verify what runs on each agent

Trace each matrix value to the pool or task input that consumes it. Check
the selected OS and runtime in the job log. Install locked dependencies on
each fresh agent. For a database service, distinguish a [host job](docs/yaml-schema.md#service-containers)
using a published port from a container job using the service alias.
Run a real query before relying on database readiness.

## Check the deployment prerequisites

For the Go and Kubernetes examples, provision the target namespaces before
deployment. Confirm that the Kubernetes service connection can deploy there.
An ignored namespace creation failure can conceal a failed prerequisite.
Both examples use KubernetesManifest@1 with a Kubernetes service connection.

## Adapt the Node.js examples

The basic, multi-stage and reusable builds share [Jest reporting steps](examples/templates/node-tests.yml).
Copy that file with its callers or inline the steps at the same level.
Template paths are relative to the including file. Set workingDirectory
relative to the checkout for a nested package. Match the Node version
to the project and use its committed npm lockfile.

These Linux examples assume npm test forwards options to Jest and the
lockfile includes jest-junit. For other runners, choose equivalent report
writers and point both publishers at the actual files. Run one passing
and one deliberately failing test in a disposable copy. Verify the exit
codes, test counts and covered source paths. An old report in the checkout
must never satisfy a new run. See the [Jest CLI](https://jestjs.io/docs/cli#--reporters)
and [Node setup](docs/provider-sources.md#use-nodejs).

## Adapt the Python example

The example targets Azure DevOps Services and a single wheel from a src-layout
project. Supply a hash-locked requirements-ci.txt with the runtime dependencies,
build backend, build, Ruff, pytest and pytest-cov. Set the import package as
the coverage source in pyproject.toml. Adapt the interpreter and commands to
the repository. Verify that tests import the installed wheel and that the
coverage XML identifies the intended package.

Keep lint and test failures blocking. Publish the exact [test report](docs/provider-sources.md#publish-test-results)
and [coverage XML](docs/provider-sources.md#publish-code-coverage) even on test failure.
Publish only the tested wheel after success. The deployment jobs expect
scripts/deploy.sh to accept the destination and wheel path, perform the
deployment and return a failure if verification fails. For CI-only requests,
omit those stages. To qualify a draft, substitute a recording script in a
temporary copy and verify the wheel digest, destination and failure status
without contacting a deployment target.

## Verify and return

For a complete pipeline, run the installed validator, fix its findings, and rerun it. When only local checks are available, verify YAML, the stage and job hierarchy, local template paths, task input names, and requested build and deployment settings. State which checks ran. Label snippets and documentation examples by their actual validation scope.

Return the YAML or changed files, required project setup, validation result, assumptions, and references that affected the output. Use the [official YAML schema](https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/?view=azure-pipelines) when the local guidance leaves a provider or task-version question open.

## .NET reports and deployment

The [.NET example](examples/dotnet-cicd.yml) uses one single-target VSTest
project and one web project in the same solution. Match the SDK, paths and
Web App runtime to the repository. Keep one publisher for each report.
For multiple frameworks or test projects, isolate each results directory
and verify all expected reports. A single fixed TRX name can overwrite an
earlier run. Recheck the runner options before using Microsoft.Testing.Platform.
This example deploys develop and main independently. For promotion of the
same build through staging, use the [multi-stage layout](examples/multi-stage-cicd.yml).
