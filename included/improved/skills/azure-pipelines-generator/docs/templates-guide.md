# Azure Pipelines templates

Start with the [working layout](../examples/template-usage.yml) and keep the
[templates directory](../examples/templates/build-template.yml) beside it.
Use the smallest reusable unit that preserves the build and deployment order.

| Repeated work | Where to include it | What the caller controls |
| --- | --- | --- |
| Commands on one agent | steps | Working directory, runtime and reports |
| Work on its own agent | jobs | Job ID, image and dependencies |
| Release gate or group of jobs | stages | Stage ID, environment and promotion rules |
| Shared values | variables | Names and scope |
| Whole pipeline structure | extends | The parameters the base pipeline exposes |

## Choose the template level

### 1. Step Templates

The [build template](../examples/templates/build-template.yml) expects an npm
lockfile, a build that produces dist and a Jest project configured for the
[test steps](../examples/templates/node-tests.yml). A project with different
commands should supply its own steps. Keep the report paths consistent with
the working directory. Publishing the webapp artifact requires a successful
build and any enabled tests.

### 2. Job Templates

Pass the job identifier independently of the Node version, which may contain
periods. Save the job as `templates/test-job.yml`.

```yaml
parameters:
- name: jobName
  type: string
- name: nodeVersion
  type: string
  default: '24.x'
- name: osImage
  type: string
  default: ubuntu-24.04

jobs:
- job: ${{ parameters.jobName }}
  displayName: Test on Node ${{ parameters.nodeVersion }}
  pool:
    vmImage: ${{ parameters.osImage }}
  steps:
  - task: UseNode@1
    inputs:
      version: ${{ parameters.nodeVersion }}
  - script: npm ci
  - script: npm test
```

Supply a distinct job name for each inclusion.

```yaml
jobs:
- template: templates/test-job.yml
  parameters:
    jobName: TestNode24Linux
- template: templates/test-job.yml
  parameters:
    jobName: TestNode24Windows
    osImage: windows-2022
```

[Job schema](provider-sources.md#jobs)

### 3. Stage Templates

Use the [deployment template](../examples/templates/deploy-template.yml) when
the environment name is a valid stage suffix. Its stageCondition parameter
adds a runtime predicate. The template owns the success check. Omitting
dependsOn or passing an empty list keeps normal stage ordering here because
the template omits the key. An explicit dependsOn: [] on a raw stage instead
removes its dependencies.

If environment names contain spaces or punctuation, use a separate stage ID.
Save the following as templates/deploy-stage.yml beside check-health.yml.
Configure approvals on the Azure DevOps environments. A reminder printed by
a job cannot enforce an approval.

```yaml
parameters:
- name: stageName
  type: string
- name: environment
  type: string
- name: dependsOn
  type: object
- name: appName
  type: string
- name: healthHost
  type: string
- name: serviceConnection
  type: string
- name: branch
  type: string
  default: refs/heads/main

stages:
- stage: ${{ parameters.stageName }}
  dependsOn: ${{ parameters.dependsOn }}
  condition: and(succeeded(), eq(variables['Build.SourceBranch'], '${{ parameters.branch }}'))
  jobs:
  - deployment: Deploy
    pool:
      vmImage: ubuntu-24.04
    environment: ${{ parameters.environment }}
    strategy:
      runOnce:
        deploy:
          steps:
          - download: current
            artifact: webapp
          - task: AzureWebApp@1
            inputs:
              azureSubscription: ${{ parameters.serviceConnection }}
              appType: webAppLinux
              appName: ${{ parameters.appName }}
              package: '$(Pipeline.Workspace)/webapp'
        postRouteTraffic:
          steps:
          - template: check-health.yml
            parameters:
              url: 'https://${{ parameters.healthHost }}/health'
```

In the root file, supply an authorized service connection and two distinct
Linux Web Apps. Each must serve the unpacked webapp directory and respond
directly with HTTP 2xx at /health. Both stages below run only on main.

Replace each example host with that app's defaultHostName or its configured
custom domain. Pass only the hostname, without https:// or a path. Copy it
from the deployed resource. A generated hostname can include a unique suffix.
Confirm that the two hosts route to the intended environments before promotion.
If you already use deploy-template.yml, add healthHost to every caller.

```yaml
trigger: [main]
pool:
  vmImage: ubuntu-24.04
stages:
- stage: Build
  jobs:
  - job: Package
    steps:
    - template: templates/build-template.yml
- template: templates/deploy-stage.yml
  parameters:
    stageName: Deploy_staging
    environment: 'Web staging'
    dependsOn: [Build]
    serviceConnection: REPLACE_WITH_SERVICE_CONNECTION
    appName: REPLACE_WITH_STAGING_APP
    healthHost: staging.example.invalid
- template: templates/deploy-stage.yml
  parameters:
    stageName: Deploy_production
    environment: 'Web production'
    dependsOn: [Deploy_staging]
    serviceConnection: REPLACE_WITH_SERVICE_CONNECTION
    appName: REPLACE_WITH_PRODUCTION_APP
    healthHost: production.example.invalid
```

### 4. Variable Templates

Reusable variable definitions.

**templates/variables-common.yml**
```yaml
variables:
  nodeVersion: '26.x'
  buildConfiguration: 'Release'
  artifactName: 'drop'
```

**Usage:**
```yaml
variables:
- template: templates/variables-common.yml
- name: customVariable
  value: 'customValue'
```

## Parameters and expansion

[Template expressions](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/template-expressions?view=azure-devops)
expand early. Use a typed boolean for a switch, a string with allowed values
for a fixed choice and an object for a mapping or list. Require a deployment
target explicitly. A default is appropriate only when the caller can safely
omit the value.

Use if to insert a step or mapping key. Use each to generate entries from a
sequence or mapping. For example, save this job template alongside test-job.yml
from section 2. Each key supplies a stable job ID.

```yaml
parameters:
- name: runtimes
  type: object
  default:
    TestNode24: '24.x'
    TestNode26: '26.x'
jobs:
- ${{ each runtime in parameters.runtimes }}:
  - template: test-job.yml
    parameters:
      jobName: ${{ runtime.key }}
      nodeVersion: ${{ runtime.value }}
```

Use a runtime [condition](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/conditions?view=azure-devops)
for results from earlier stages. A custom condition replaces the default.
Combine the branch predicate with succeeded() to prevent promotion after
failure or cancellation. Keep dependencies aligned when a compile-time
switch removes a stage entirely.

## Includes and extends

[Include a template](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/templates?view=azure-devops)
at its matching level. Relative paths start at the including file. A leading
slash starts at the repository root. For example, the root pipeline uses
templates/deploy-stage.yml while that template uses check-health.yml.

Use extends when a shared base should define the whole pipeline. This
example gives callers one optional list of steps after the required tests.
Save it as templates/base.yml.

```yaml
parameters:
- name: afterTests
  type: stepList
  default: []
pool:
  vmImage: ubuntu-24.04
steps:
- template: build-template.yml
  parameters:
    publishArtifacts: false
- ${{ parameters.afterTests }}
```

The root pipeline can then inspect the build output.

```yaml
extends:
  template: templates/base.yml
  parameters:
    afterTests:
    - bash: test -d dist
```

For a shared repository, declare an alias under resources.repositories,
configure the provider connection and reference the file as path@alias.
Pin a reviewed revision for reproducible expansion. Verify that scripts
called by the template are present on the agent.

## Matrix Build Template

Name matrix entries with letters, digits, and underscores. Start each name
with a letter and keep it within 100 characters. Retain the agent image and Node
version as values in the matrix entry.

```yaml
parameters:
- name: matrix
  type: object
  default:
    Linux_Node24:
      imageName: ubuntu-24.04
      nodeVersion: '24.x'
    Windows_Node24:
      imageName: windows-2022
      nodeVersion: '24.x'

jobs:
- job: Test
  strategy:
    matrix: ${{ parameters.matrix }}
  pool:
    vmImage: $(imageName)
  steps:
  - task: UseNode@1
    inputs:
      version: $(nodeVersion)
  - script: npm ci
  - script: npm test
```

[Matrix schema](provider-sources.md#matrix-names)

## Debugging

### Template Syntax Validation

Declare the parameter in the template. Pass it to the script as an environment
value so the example can display the selected environment.

```yaml
parameters:
- name: environment
  type: string
  default: staging

steps:
- bash: |
    printf 'Environment: %s\n' "$TARGET_ENVIRONMENT"
  displayName: Show environment
  env:
    TARGET_ENVIRONMENT: ${{ parameters.environment }}
```

[Step template schema](provider-sources.md#step-templates)

## Before using a template

Inspect the expanded YAML in Azure DevOps. Check required inputs, duplicate
IDs, relative paths and artifact names. Exercise the permitted branch, a
different branch, a failed staging check and a canceled run against disposable
targets. Only the successful permitted run should reach production.
