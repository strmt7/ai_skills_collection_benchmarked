# Azure Pipelines Best Practices

This document outlines best practices for creating maintainable, secure, and efficient Azure Pipelines.

## How to Apply This Document

Start with the listed safeguards, then set dependencies, timeouts, caching, and
artifact boundaries. Validate the structure and task inputs with the target
provider's available tooling. When only local checks are available, record the
checks run and any provider assumptions. [YAML schema](yaml-schema.md)

## Security Best Practices

### 1. Never Hardcode Secrets

❌ **Bad**:
```yaml
variables:
  API_KEY: '<EXAMPLE_CREDENTIAL>'
  PASSWORD: 'MyP@ssw0rd'
```

✅ **Good**:
```yaml
variables:
- group: 'my-secrets'  # From variable group
- name: API_KEY
  value: $(SecretApiKey)  # From pipeline variables marked as secret
```

### 2. Select an image and task major

Choose an image with the required toolchain. Pin the task major and use
the repository's Dockerfile and build context. This example builds a
local image on the agent without publishing it.

```yaml
pool:
  vmImage: ubuntu-24.04
steps:
- task: Docker@2
  inputs:
    command: build
    Dockerfile: Dockerfile
    buildContext: .
    repository: app
    tags: $(Build.BuildId)
```

### 3. Use Service Connections

Store credentials in service connections, not in pipeline variables.

```yaml
- task: Docker@2
  inputs:
    containerRegistry: 'myDockerRegistryServiceConnection'  # Service connection
    command: 'login'
```

### 4. Mark Sensitive Variables as Secret

```yaml
variables:
- name: API_TOKEN
  value: $(SecretToken)

# In Azure DevOps UI, mark variable as secret
```

### 5. Limit Permissions

Use the principle of least privilege for service connections and agent pools.

##  Performance Optimization

### 1. Use Caching

Cache dependencies to speed up builds.

```yaml
- task: Cache@2
  displayName: 'Cache npm packages'
  inputs:
    key: 'npm | "$(Agent.OS)" | package-lock.json'
    restoreKeys: |
      npm | "$(Agent.OS)"
    path: $(Pipeline.Workspace)/.npm

- script: npm ci --cache "$(Pipeline.Workspace)/.npm"
  displayName: 'Install dependencies'
```

### 2. Optimize Dependencies with `dependsOn` and `condition`

Jobs without dependencies can run concurrently within a stage. Here each
test job installs its own dependencies and tests the source. If tests need
the build output, publish it from Build and download it in Test. Stage
ordering alone does not transfer files.

```yaml
stages:
- stage: Build
  jobs:
  - job: BuildFrontend
    steps:
    - script: npm ci
    - script: npm run build:frontend

  - job: BuildBackend
    steps:
    - script: npm ci
    - script: npm run build:backend

- stage: Test
  dependsOn: Build
  jobs:
  - job: TestFrontend
    dependsOn: []  # Can start immediately after Build stage
    steps:
    - script: npm ci
    - script: npm run test:frontend

  - job: TestBackend
    dependsOn: []  # Can start immediately after Build stage
    steps:
    - script: npm ci
    - script: npm run test:backend
```

### 3. Use Shallow Clone

Reduce clone time by limiting git history.

```yaml
steps:
- checkout: self
  clean: true
  fetchDepth: 1  # Shallow clone
```

### 4. Use Artifacts Efficiently

Only publish what's needed and set expiration.

```yaml
- task: PublishPipelineArtifact@1
  inputs:
    targetPath: '$(Build.ArtifactStagingDirectory)/dist'  # Only dist folder
    artifact: 'webapp'
    publishLocation: 'pipeline'

# Set retention in Azure DevOps project settings
```

### 5. Use Matrix for Parallel Execution

Use a separate job for each runtime. maxParallel caps concurrency. Available
parallel jobs and agents determine how many runs can actually overlap.

```yaml
strategy:
  matrix:
    node22:
      nodeVersion: '22'
    node24:
      nodeVersion: '24'
    node26:
      nodeVersion: '26'
  maxParallel: 3
pool:
  vmImage: ubuntu-24.04
steps:
- task: UseNode@1
  inputs:
    version: $(nodeVersion)
- script: npm ci
- script: npm test
```

## Maintainability

### 1. Use displayName Everywhere

Use names that tell readers what each stage, job, or step does in the run log.

### 2. Organize with Stages

Separate build, test, and deployment stages so their dependencies are explicit.
[Stage schema](yaml-schema.md#stages)

### 3. Use Templates for Reusability

Place the reusable steps in `templates/npm-build.yml`. Declare the Node version
as a template parameter and select it through the task input.

```yaml
parameters:
- name: nodeVersion
  type: string
  default: '24.x'

steps:
- task: UseNode@1
  inputs:
    versionSource: spec
    version: ${{ parameters.nodeVersion }}
- task: Cache@2
  inputs:
    key: 'npm | "$(Agent.OS)" | package-lock.json'
    path: $(Pipeline.Workspace)/.npm
- script: npm ci --cache "$(Pipeline.Workspace)/.npm"
- script: npm run build
```

Reference the template from the pipeline as a separate YAML file.

```yaml
steps:
- template: templates/npm-build.yml
  parameters:
    nodeVersion: '24.x'
```

[Step template schema](provider-sources.md#step-templates) · [Use Node.js task](provider-sources.md#use-nodejs)

### 4. Use Variable Groups

Share environment-specific settings through declared groups. [Variable schema](yaml-schema.md#variables)

### 5. Document Your Pipeline

Explain choices that affect future changes, such as a tool version required by
the project or build dependencies that allow two jobs to run independently.

## Pipeline Structure

### 1. Naming Conventions

Use consistent stage and job identifiers such as `BuildAndTest` and
`BuildApplication`. Use sentence case for display names and a consistent
convention for variables such as `buildConfiguration`.

### 2. Logical Stage Organization

Run independent tests after the build and make deployment depend on every test
it needs. When production requires staging in the same run, ensure both stages
are eligible on the production branch. [Multi-stage example](../examples/multi-stage-cicd.yml)

### 3. Conditions and Triggers

Name the exact branches and paths that start CI. Keep pull-request validation
consistent with the repository provider. [Trigger schema](yaml-schema.md#trigger) · [Pull-request schema](yaml-schema.md#pr)

## Deployment Best Practices

### Use deployment jobs for environments

The [multi-stage example](../examples/multi-stage-cicd.yml) publishes one
directory, deploys to staging and checks the application before production.
Configure approvals on the production environment in Azure DevOps.

For a canary, pass $(strategy.increment) to the actual rollout operation.
Validate that increment in postRouteTraffic before allowing another.
See the [canary fragment](yaml-schema.md#canary-strategy). Verify the
previous artifact remains available and test the rollback command against
a disposable environment. A failure notification cannot restore a release.

For example, the following hook uses the rollout artifact from the canary
fragment. A nonzero verification exit stops a failed rollout.

```yaml
postRouteTraffic:
  steps:
  - download: current
    artifact: rollout
  - bash: bash "$(Pipeline.Workspace)/rollout/verify.sh" "$(strategy.increment)"
```

## Testing

### 1. Publish test results and coverage together

For Jest projects, use the [report steps](../examples/templates/node-tests.yml)
with the project's locked jest-junit dependency. Select the JUnit reporter
and Cobertura coverage writer explicitly. Publish the exact output files,
including after failed tests. Check that the coverage publisher resolves
source paths from the tested package directory.

### 2. Keep required checks blocking

Run the project's lint command after installing locked dependencies.
Keep a nonzero exit from lint or tests. Publish available reports even when
the tests fail. Check that empty suites and missing reports fail the run.

```yaml
steps:
- script: npm ci
- script: npm run lint
- script: npm test
```

## Error Handling

### 1. Set Timeouts

```yaml
jobs:
- job: Build
  timeoutInMinutes: 30  # Prevent hung jobs
  cancelTimeoutInMinutes: 5
  pool:
    vmImage: ubuntu-24.04
  steps:
  - script: npm ci
  - script: npm run build
```

### 2. Use Conditions Appropriately

```yaml
# Attempt cleanup even after failure or cancellation
- script: ./cleanup.sh
  displayName: 'Cleanup'
  condition: always()

# Only on failure
- script: ./send-alert.sh
  displayName: 'Send failure notification'
  condition: failed()

# Only on success
- script: ./deploy.sh
  displayName: 'Deploy'
  condition: succeeded()
```

### 3. Check failure paths

Exercise a failed build, a failed test and a missing report independently.
Confirm none publishes an application artifact or triggers deployment.
Use the [.NET example](../examples/dotnet-cicd.yml) for explicit report
locations and failure settings.

## CI/CD Patterns

### 1. Multi-Environment Deployment

Expand boolean parameters when the plan compiles and evaluate stage status at
runtime. Production requires both its parameter and a successful staging
deployment. Restrict production to the intended branch using environment
checks. The Linux build script must test the application and populate
release/ with the application and deploy.sh. The deployment job downloads
the current pipeline artifacts automatically. The script must verify the
target after deployment and return a nonzero status on failure.

```yaml
parameters:
- name: deployToStaging
  type: boolean
  default: true
- name: deployToProduction
  type: boolean
  default: false

pool:
  vmImage: ubuntu-24.04
stages:
- stage: Build
  jobs:
  - job: Package
    steps:
    - bash: bash scripts/build-and-test.sh
    - publish: release
      artifact: release

- stage: DeployStaging
  dependsOn: Build
  condition: and(succeeded(), ${{ eq(parameters.deployToStaging, true) }})
  jobs:
  - deployment: DeployStaging
    environment: staging
    strategy:
      runOnce:
        deploy:
          steps:
          - bash: bash "$(Pipeline.Workspace)/release/deploy.sh" staging

- stage: DeployProduction
  dependsOn: [Build, DeployStaging]
  condition: and(succeeded(), ${{ eq(parameters.deployToProduction, true) }})
  jobs:
  - deployment: DeployProduction
    environment: production
    strategy:
      runOnce:
        deploy:
          steps:
          - bash: bash "$(Pipeline.Workspace)/release/deploy.sh" production
```

[Parameters in conditions](provider-sources.md#parameters-in-conditions)

### 2. Feature Branch Builds

Build the candidate on feature branches and require both succeeded() and
a branch match on deployment stages. Check the [template consumer](../examples/template-usage.yml)
for the distinction between branch selection and dependency success.

### 3. Pull Request Validation

Use the following YAML for GitHub or Bitbucket Cloud repositories. For Azure
Repos Git, configure a build-validation branch policy for `main`.

```yaml
pr:
  branches:
    include:
    - main
  paths:
    include:
    - src/**

stages:
- stage: PRValidation
  jobs:
  - job: BuildAndTest
    steps:
    - script: npm ci
    - script: npm run build
    - script: npm test
    - script: npm run lint
```

## Common Anti-Patterns to Avoid

### ❌ Avoid

1. **Using `latest` tags for images or tasks**
2. **Hardcoding secrets in pipeline files**
3. **Not using caching for dependencies**
4. **Not publishing test results**
5. **Long-running jobs without timeouts**
6. **Mixing stages/jobs/steps at root level**
7. **Using unpinned or outdated task major versions**
8. **Not using displayName**
9. **Creating monolithic single-stage pipelines for complex workflows**
10. **Not using templates for repeated logic**

## Summary Checklist

Before committing your pipeline:

- [ ] All secrets are in variables/service connections, not hardcoded
- [ ] All images and tasks are pinned to specific versions
- [ ] displayName is used for all stages, jobs, and complex steps
- [ ] Caching is implemented for package managers
- [ ] Test results and coverage are published
- [ ] Timeout values are set for long-running jobs
- [ ] Deployment jobs use environments for tracking
- [ ] Templates are used for repeated logic
- [ ] Conditions are used to control deployment to production
- [ ] Pipeline is validated before committing

## Done Criteria

Best-practice application is complete when:

- All non-negotiable safeguards are present (no hardcoded secrets, pinned versions, immutable deploy tags).
- Reliability and observability controls are included for each build/deploy path.
- Any deviations from this guide are explicitly documented with rationale.
- Validation evidence is included (validator output or manual fallback checks).

## Further Reading

- [Azure Pipelines Best Practices - Microsoft Learn](https://learn.microsoft.com/en-us/azure/devops/pipelines/best-practices/)
- [Azure Pipelines Security](https://learn.microsoft.com/en-us/azure/devops/pipelines/security/overview)
- [Pipeline caching](https://learn.microsoft.com/en-us/azure/devops/pipelines/release/caching)
- [Pipeline runs](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/runs)
