# Azure Pipelines YAML Schema Reference

Use these fragments to assemble a pipeline. The linked jobs assume a project with an npm lockfile and the indicated scripts.

## How to Use This Reference

Choose a `steps`, `jobs`, or `stages` root. Add the triggers, pool, variables,
and resources the pipeline uses. Verify dependencies, conditions, and
environments before validating the file against the linked official schema.

## Pipeline Structure

Azure Pipelines follow a hierarchical structure:

```
Pipeline
└── Stages
    └── Jobs
        └── Steps
```

### Basic Pipeline

```yaml
# Minimal pipeline with implicit stage
trigger:
  - main

pool:
  vmImage: 'ubuntu-24.04'

steps:
- script: echo "Hello World"
  displayName: 'Run a one-line script'
```

### Multi-Stage Pipeline

See the [complete build, test and promotion pipeline](../examples/multi-stage-cicd.yml).
A stage dependency orders jobs. Publish and download the artifact explicitly
to transfer files between agents.

## Root-Level Keywords

### trigger

Use a branch list for branch-only CI. Use one mapping when you need branch,
path, or tag filters. Match the root schema for the target repository provider.

```yaml
trigger:
  branches:
    include: [main, release/*]
    exclude: [feature/*]
  paths:
    include: [src/**]
    exclude: [docs/**]
  tags:
    include: [v*]
```

### pr

YAML `pr` configures pull-request validation for GitHub and Bitbucket Cloud.
Use an Azure Repos Git build-validation branch policy for the target branch.

```yaml
pr:
  branches:
    include: [main]
  paths:
    exclude: [docs/**]
```

[PR trigger schema](provider-sources.md#pull-request-triggers)

### schedules

Defines scheduled triggers (cron syntax).

```yaml
schedules:
- cron: "0 0 * * *"
  displayName: Daily midnight build
  branches:
    include:
    - main
  always: true
```

### resources

Defines external resources used by the pipeline.

```yaml
resources:
  repositories:
  - repository: templates
    type: github
    endpoint: githubConnection
    name: org/repo
    ref: refs/heads/main

  pipelines:
  - pipeline: upstream
    source: 'Upstream Pipeline'
    trigger:
      branches:
      - main

  containers:
  - container: linux
    image: ubuntu:22.04

  packages:
  - package: mypackage
    type: npm
    connection: npmConnection
    name: '@scope/package'
    version: '1.0.0'
```

### pool

Microsoft-hosted jobs select an image.

```yaml
pool:
  vmImage: ubuntu-24.04
```

Self-hosted jobs name the pool and can request agent capabilities.

```yaml
pool:
  name: MyAgentPool
  demands:
  - agent.os -equals Linux
```

### variables

Use a mapping for simple variables. Use a single list to combine variables,
groups, and template references.

```yaml
variables:
- name: buildConfiguration
  value: Release
- group: build-settings
- template: variables-template.yml
```

[Variables](provider-sources.md#variables)

### parameters

Defines runtime parameters (user input when pipeline runs).

```yaml
parameters:
- name: environment
  displayName: 'Target Environment'
  type: string
  default: 'staging'
  values:
  - dev
  - staging
  - production

- name: runTests
  displayName: 'Run Tests'
  type: boolean
  default: true

- name: regions
  displayName: 'Deployment Regions'
  type: object
  default:
    - westus
    - eastus
```

## Stages

Stages represent major divisions in your pipeline (e.g., Build, Test, Deploy).

```yaml
stages:
- stage: Build
  displayName: 'Build Stage'

  # Stage condition
  condition: and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/main'))

  # Stage dependencies
  dependsOn: []  # No dependencies, can run immediately

  # Stage variables
  variables:
    stageVar: 'value'

  jobs:
  - job: BuildJob
    steps:
    - script: npm ci
    - script: npm run build
```

### Stage Properties

- `stage`: Unique identifier
- `displayName`: Human-readable name
- `dependsOn`: List of stages to wait for
- `condition`: Condition to run the stage
- `variables`: Stage-specific variables
- `jobs`: Jobs to run in this stage

## Jobs

Jobs represent a series of steps that run sequentially on the same agent.

### Regular Job

```yaml
jobs:
- job: BuildJob
  displayName: 'Build Application'

  # Job timeout (default: 60 minutes)
  timeoutInMinutes: 30

  # Job cancellation timeout
  cancelTimeoutInMinutes: 5

  # Pool for this job
  pool:
    vmImage: $(imageName)

  # Job dependencies
  dependsOn: []

  # Job condition
  condition: succeeded()

  # Continue on error
  continueOnError: false

  # Job variables
  variables:
    jobVar: 'value'

  # Job strategy (matrix, parallel)
  strategy:
    matrix:
      linux:
        imageName: 'ubuntu-24.04'
      mac:
        imageName: 'macOS-15'
      windows:
        imageName: 'windows-2025'

  steps:
  - task: UseNode@1
    inputs:
      version: '24.x'
  - script: npm ci
  - script: npm run build
```

### Deployment Job

Use a deployment job when you need an environment and a deployment history.
The [Web App example](../examples/dotnet-cicd.yml) uses runOnce. The
[deployment template](../examples/templates/deploy-template.yml) adds
a postRouteTraffic check. For a rolling deployment choose compatible
virtual machine resources and set maxParallel for the target fleet.

### Canary strategy

This fragment assumes an earlier stage published a pipeline artifact
named rollout containing deploy.sh and verify.sh. Each hook downloads
its own copy because hooks can run on different agents. The project scripts
must change the traffic allocation and verify the current increment.
An increment value by itself does neither. Configure the target environment
and a Linux agent in the enclosing deployment job.

```yaml
strategy:
  canary:
    increments: [10, 25, 50]
    deploy:
      steps:
      - download: current
        artifact: rollout
      - bash: bash "$(Pipeline.Workspace)/rollout/deploy.sh" "$(strategy.increment)"
    postRouteTraffic:
      steps:
      - download: current
        artifact: rollout
      - bash: bash "$(Pipeline.Workspace)/rollout/verify.sh" "$(strategy.increment)"
```

[Deployment strategies](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/deployment-jobs?view=azure-devops)

## Steps

Steps are the individual tasks that run in a job.

### Shell Steps

Select the shell available on the target agent. Set `workingDirectory` and
`env` on the step that needs them.

```yaml
steps:
- script: echo "Run the project check"
  workingDirectory: $(Build.SourcesDirectory)
  env:
    BUILD_VARIANT: development
- bash: printf 'Bash check\n'
- powershell: Write-Host "PowerShell check"
```

### Task Step

```yaml
steps:
- task: TaskName@version
  displayName: 'Task Display Name'
  inputs:
    inputName: value
  condition: succeeded()
  continueOnError: false
  enabled: true
  env:
    VARIABLE: value
  timeoutInMinutes: 0
```

### Checkout Step

```yaml
steps:
- checkout: self
  clean: true
  fetchDepth: 1
  lfs: false
  submodules: false
  persistCredentials: false
```

### Download Step

```yaml
steps:
- download: current
  artifact: artifactName
  patterns: '**/*.zip'

- download: upstream
  artifact: artifactName
```

### Publish Step

```yaml
steps:
- publish: $(Build.ArtifactStagingDirectory)
  artifact: drop
  displayName: 'Publish Artifact'
```

## Conditions

Declare a condition on the stage, job, or step that should use it. A custom
condition replaces the default. Keep `succeeded()` in the expression when it
must also require successful dependencies.

| Function | Use |
| --- | --- |
| `succeeded()` | Proceed after success. |
| `failed()` | Run on a failure path. |
| `succeededOrFailed()` | Run after success or failure while the pipeline is active. |
| `always()` | Attempt cleanup even when canceled, subject to the parent scope and cancellation timeout. |
| `canceled()` | Match a canceled pipeline state. |

```yaml
condition: and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/main'))
```

[Conditions](provider-sources.md#pipeline-conditions) · [Expressions](provider-sources.md#expressions)

## Expressions and Variables

| Syntax | Timing and use |
| --- | --- |
| `$(name)` | Macro syntax expands at runtime before each task. Use it in task inputs and variable values. |
| `${{ variables.name }}` | Template expressions expand while Azure compiles the plan. Use them for supported predefined variables and statically available values. |
| `$[variables.name]` | Runtime expressions can use runtime variables. An expression used as a value occupies the entire right-hand side. |

Common predefined variables include `Build.BuildId`, `Build.BuildNumber`,
`Build.SourceBranch`, `Build.SourceVersion`, `Build.Reason`,
`Build.ArtifactStagingDirectory`, `Build.SourcesDirectory`, `Agent.OS`,
`System.StageName`, `System.JobName`, and `Pipeline.Workspace`.

### Accessing Job Outputs

Name the producer step and set the variable with `isOutput=true`. Declare the
dependent job or stage explicitly. Map a same-stage output inside the dependent job.

```yaml
variables:
  artifactName: $[ dependencies.Build.outputs['publish.artifactName'] ]
```

Map a previous stage's job output in the dependent stage or job.

```yaml
variables:
  artifactName: $[ stageDependencies.BuildStage.Build.outputs['publish.artifactName'] ]
```

[Output variables](provider-sources.md#output-variables)

## Template Syntax

### Template Reference

Include a step template inside a `steps` list.

```yaml
steps:
- template: templates/build.yml
  parameters:
    configuration: Release
```

Use `extends` at the pipeline root to inherit the selected pipeline template.

```yaml
extends:
  template: templates/pipeline.yml
  parameters:
    configuration: Release
```

[Step template schema](provider-sources.md#step-templates)

### Template Parameters

```yaml
# In template file
parameters:
- name: paramName
  type: string
  default: defaultValue
- name: paramList
  type: object
  default: []

# Use parameters
steps:
- script: echo ${{ parameters.paramName }}
```

### Template Iteration

```yaml
# Iterate over parameters
parameters:
- name: environments
  type: object
  default:
  - dev
  - staging
  - prod

stages:
- ${{ each env in parameters.environments }}:
  - stage: Validate_${{ env }}
    jobs:
    - job: CheckConfig
      steps:
      - bash: test -s "config/$TARGET.json"
        env:
          TARGET: ${{ env }}
```

## Container Jobs

Run jobs in Docker containers.

```yaml
resources:
  containers:
  - container: node
    image: node:26.15.1-bookworm

jobs:
- job: BuildInContainer
  container: node
  steps:
  - script: npm ci
  - script: npm test
```

## Service Containers

This job runs on the Linux host. Docker assigns a free loopback port to the
database. Azure publishes it under the service alias (db), which can differ
from the resource name (postgres). A job running inside a container would
instead connect to db on port 5432 over the shared network.

Define testDatabasePassword as a secret pipeline variable for this disposable
database. The project needs a lockfile and an npm test script that reads the
PostgreSQL environment variables, applies the test schema and fails on a
connection error. The health check waits for TCP before tests start. It does
not verify credentials, migrations or application readiness.

```yaml
resources:
  containers:
  - container: postgres
    image: postgres:19.0-alpine3.25
    env:
      POSTGRES_DB: app_test
      POSTGRES_USER: app_test
      POSTGRES_PASSWORD: $(testDatabasePassword)
    ports:
    - '127.0.0.1::5432'
    options: >-
      --health-cmd "pg_isready -h 127.0.0.1 -U app_test -d app_test"
      --health-interval 2s --health-timeout 3s --health-retries 20

jobs:
- job: Test
  pool:
    vmImage: ubuntu-24.04
  services:
    db: postgres
  steps:
  - task: UseNode@1
    inputs:
      version: '24.x'
  - script: npm ci
  - script: npm test
    env:
      PGHOST: '127.0.0.1'
      PGPORT: $(agent.services.db.ports.5432)
      PGDATABASE: app_test
      PGUSER: app_test
      PGPASSWORD: $(testDatabasePassword)
```

## Matrix Strategy

Run the same job with different variable combinations.

```yaml
strategy:
  matrix:
    linux_node24:
      imageName: 'ubuntu-24.04'
      nodeVersion: '24'
    linux_node26:
      imageName: 'ubuntu-24.04'
      nodeVersion: '26'
    mac_node24:
      imageName: 'macOS-15'
      nodeVersion: '24'
  maxParallel: 3

pool:
  vmImage: $(imageName)

steps:
- task: UseNode@1
  inputs:
    versionSource: spec
    version: $(nodeVersion)
- script: npm ci
- script: npm test
```

## Environment and Approvals

Configure approvals on the environment in Azure DevOps. Use the same
environment name in the deployment job. A YAML parameter or a reminder
does not enforce an approval. Check the [template example](templates-guide.md)
for distinct stage IDs and environment names.

## Best Practices Summary

Select compatible image and task versions. Name jobs and steps, set timeouts,
and cache repeatable inputs. Use templates and parameters for reusable stages.
Declare dependencies, conditions, and environments where stages need them.

## Official Documentation

- [YAML Schema Reference](https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/)
- [Pipeline Definition](https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/pipeline)
- [Stages](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/stages)
- [Jobs](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/phases)
- [Steps](https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/steps)
- [Templates](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/templates)
- [Expressions](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/expressions)
- [Predefined Variables](https://learn.microsoft.com/en-us/azure/devops/pipelines/build/variables)

## Done Criteria

Schema usage is complete when:

- Pipeline hierarchy is internally consistent (`stages/jobs/steps` are not mixed incorrectly).
- Runtime conditions and dependencies are explicit for non-trivial flow.
- Deployment stages use `deployment` jobs and `environment` where applicable.
- Validation output or documented manual fallback confirms structural correctness.
