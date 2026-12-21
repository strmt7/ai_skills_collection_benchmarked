# Azure Pipelines Tasks Reference

This document provides a reference for commonly used built-in Azure Pipelines tasks.

## How to Use This Reference

Use this deterministic flow:

1. Start from `Task Syntax`.
2. Jump to only the task family needed for the current pipeline.
3. Copy a minimal example and adjust inputs.
4. Keep task major versions pinned (`Task@N`).
5. Validate with `azure-pipelines-validator` after editing.

Fallback behavior:

- If a required task is not listed here, look up official docs (Microsoft Learn) and note the source.
- If external lookup is unavailable, keep the nearest known task pattern and mark uncertainty in assumptions.
- If input compatibility is unclear, prefer the latest documented stable major and avoid undocumented inputs.

## Task Syntax

```yaml
- task: TaskName@MajorVersion
  displayName: 'Human Readable Name'
  inputs:
    inputName: value
    anotherInput: value
  condition: succeeded()
  continueOnError: false
  enabled: true
  env:
    ENV_VAR: value
  timeoutInMinutes: 0
```

## .NET/C# Tasks

### DotNetCoreCLI@2

Use the [complete .NET pipeline](../examples/dotnet-cicd.yml) for explicit
TRX and Cobertura publication. The shorter example here uses the .NET
task's automatic test publisher. Do not add a second TRX publisher to it.

```yaml
- task: DotNetCoreCLI@2
  inputs:
    command: restore
    projects: App.slnx
- task: DotNetCoreCLI@2
  inputs:
    command: build
    projects: App.slnx
    arguments: '--configuration Release --no-restore'
- task: DotNetCoreCLI@2
  inputs:
    command: test
    projects: tests/App.Tests/App.Tests.csproj
    publishTestResults: true
    arguments: '--configuration Release --no-build'
- task: DotNetCoreCLI@2
  inputs:
    command: publish
    publishWebProjects: false
    projects: src/App/App.csproj
    arguments: '--configuration Release --no-build --output "$(Build.ArtifactStagingDirectory)/app"'
    zipAfterPublish: false
    modifyOutputPath: false
```

Set `publishWebProjects: false` to select the project in `projects` explicitly.
[.NET task inputs](provider-sources.md#dotnetcorecli-task)

### NuGetCommand@2

Restore, pack, or push NuGet packages.

```yaml
- task: NuGetCommand@2
  displayName: 'NuGet restore'
  inputs:
    command: 'restore'
    restoreSolution: '**/*.sln'

- task: NuGetCommand@2
  displayName: 'NuGet pack'
  inputs:
    command: 'pack'
    packagesToPack: '**/*.nuspec'
    versioningScheme: 'byBuildNumber'
```

## Node.js/JavaScript Tasks

### UseNode@1

Install a specific Node.js version.

```yaml
- task: UseNode@1
  displayName: 'Use Node.js 26.x'
  inputs:
    versionSource: spec
    version: '26.x'
```

### Npm@1

Run npm commands.

```yaml
- task: Npm@1
  displayName: 'npm install'
  inputs:
    command: 'install'

- task: Npm@1
  displayName: 'npm run build'
  inputs:
    command: 'custom'
    customCommand: 'run build'

- task: Npm@1
  displayName: 'npm test'
  inputs:
    command: 'custom'
    customCommand: 'run test'
```

## Python Tasks

### UsePythonVersion@0

Select a Python version to run on an agent.

```yaml
- task: UsePythonVersion@0
  displayName: 'Use Python 3.11'
  inputs:
    version: '3.11'
    addToPath: true
    architecture: 'x64'
```

### Python dependency and test commands

Run pip and Pytest with the interpreter selected by `UsePythonVersion@0`.
This example assumes a src layout and pytest-cov in the test requirements.
Use the two report tasks below in the same job with a clean checkout.

```yaml
- script: python -m pip install -r requirements.txt
  displayName: 'Install dependencies'

- script: python -m pytest tests/ --junitxml=junit/test-results.xml --cov=src --cov-report=xml:coverage.xml
  displayName: 'Run tests'
```

## Docker Tasks

### Docker@2

Build, push, or run Docker images.

```yaml
# Login to registry
- task: Docker@2
  displayName: 'Docker Login'
  inputs:
    command: 'login'
    containerRegistry: 'myDockerRegistryServiceConnection'

# Build image
- task: Docker@2
  displayName: 'Build Docker image'
  inputs:
    command: 'build'
    repository: 'myrepo/myimage'
    dockerfile: '$(Build.SourcesDirectory)/Dockerfile'
    tags: |
      $(Build.BuildId)
      $(Build.SourceVersion)

# Push image
- task: Docker@2
  displayName: 'Push Docker image'
  inputs:
    command: 'push'
    repository: 'myrepo/myimage'
    tags: |
      $(Build.BuildId)
      $(Build.SourceVersion)

# Build and push (combined)
- task: Docker@2
  displayName: 'Build and Push'
  inputs:
    command: 'buildAndPush'
    repository: 'myrepo/myimage'
    dockerfile: '$(Build.SourcesDirectory)/Dockerfile'
    containerRegistry: 'myDockerRegistryServiceConnection'
    tags: |
      $(Build.BuildId)
      $(Build.SourceVersion)
```

### DockerCompose@0

Build, push, or run multi-container Docker applications.

```yaml
- task: DockerCompose@0
  displayName: 'Run Docker Compose'
  inputs:
    action: 'Run services'
    dockerComposeFile: 'docker-compose.yml'
    projectName: '$(Build.Repository.Name)'
    qualifyImageNames: true
    buildImages: true
```

## Kubernetes Tasks

### Kubernetes@1

Deploy, configure, or update a Kubernetes cluster.

```yaml
- task: Kubernetes@1
  displayName: 'kubectl apply'
  inputs:
    connectionType: 'Kubernetes Service Connection'
    kubernetesServiceEndpoint: 'myK8sConnection'
    command: 'apply'
    arguments: '-f manifests/'

- task: Kubernetes@1
  displayName: 'kubectl set image'
  inputs:
    connectionType: 'Kubernetes Service Connection'
    kubernetesServiceEndpoint: 'myK8sConnection'
    command: 'set'
    arguments: 'image deployment/myapp myapp=$(containerRegistry)/myimage:$(Build.BuildId)'
```

### KubernetesManifest@0

Bake and deploy Kubernetes manifests.

```yaml
- task: KubernetesManifest@0
  displayName: 'Deploy to Kubernetes'
  inputs:
    action: 'deploy'
    kubernetesServiceConnection: 'myK8sConnection'
    namespace: 'production'
    manifests: |
      manifests/deployment.yml
      manifests/service.yml
    containers: '$(containerRegistry)/myimage:$(Build.BuildId)'
```

### HelmDeploy@0

Deploy using Helm charts.

```yaml
- task: HelmDeploy@0
  displayName: 'Helm deploy'
  inputs:
    connectionType: 'Kubernetes Service Connection'
    kubernetesServiceConnection: 'myK8sConnection'
    namespace: 'production'
    command: 'upgrade'
    chartType: 'FilePath'
    chartPath: '$(Build.SourcesDirectory)/charts/myapp'
    releaseName: 'myapp'
    arguments: '--set image.tag=$(Build.BuildId)'
```

## Azure Tasks

### AzureCLI@2

Run Azure CLI commands.

```yaml
- task: AzureCLI@2
  displayName: 'Azure CLI'
  inputs:
    azureSubscription: 'myAzureServiceConnection'
    scriptType: 'bash'
    scriptLocation: 'inlineScript'
    inlineScript: |
      az --version
      az account show
```

### AzurePowerShell@5

Run Azure PowerShell commands.

```yaml
- task: AzurePowerShell@5
  displayName: 'Azure PowerShell'
  inputs:
    azureSubscription: 'myAzureServiceConnection'
    scriptType: 'inlineScript'
    inline: |
      Get-AzResourceGroup
    azurePowerShellVersion: 'LatestVersion'
```

### AzureWebApp@1

Deploy to Azure App Service.

```yaml
- task: AzureWebApp@1
  displayName: 'Deploy to Azure Web App'
  inputs:
    azureSubscription: 'myAzureServiceConnection'
    appType: 'webAppLinux'
    appName: 'mywebapp'
    package: '$(Build.ArtifactStagingDirectory)/**/*.zip'
```

### AzureFunctionApp@1

Deploy to Azure Functions.

```yaml
- task: AzureFunctionApp@1
  displayName: 'Deploy Azure Function'
  inputs:
    azureSubscription: 'myAzureServiceConnection'
    appType: 'functionAppLinux'
    appName: 'myfunctionapp'
    package: '$(Build.ArtifactStagingDirectory)/**/*.zip'
```

### AzureRmWebAppDeployment@4

Advanced Azure App Service deployment.

```yaml
- task: AzureRmWebAppDeployment@4
  displayName: 'Azure App Service Deploy'
  inputs:
    azureSubscription: 'myAzureServiceConnection'
    appType: 'webAppLinux'
    WebAppName: 'mywebapp'
    packageForLinux: '$(Build.ArtifactStagingDirectory)/**/*.zip'
    RuntimeStack: 'NODE|20-lts'
```

## Build and Artifact Tasks

### PublishBuildArtifacts@1

Publish build artifacts to Azure Pipelines.

```yaml
- task: PublishBuildArtifacts@1
  displayName: 'Publish Artifact: drop'
  inputs:
    PathtoPublish: '$(Build.ArtifactStagingDirectory)'
    ArtifactName: 'drop'
    publishLocation: 'Container'
```

### DownloadBuildArtifacts@1

Download build artifacts.

```yaml
- task: DownloadBuildArtifacts@1
  displayName: 'Download Build Artifacts'
  inputs:
    buildType: 'current'
    downloadType: 'single'
    artifactName: 'drop'
    downloadPath: '$(System.ArtifactsDirectory)'
```

### PublishPipelineArtifact@1

Publish pipeline artifacts on Azure DevOps Services. Use `PublishBuildArtifacts@1`
for Azure DevOps Server. [Publish Pipeline Artifact](provider-sources.md#publish-pipeline-artifacts)

```yaml
- task: PublishPipelineArtifact@1
  displayName: 'Publish Pipeline Artifact'
  inputs:
    targetPath: '$(Build.ArtifactStagingDirectory)'
    artifact: 'drop'
    publishLocation: 'pipeline'
```

### DownloadPipelineArtifact@2

Download pipeline artifacts on Azure DevOps Services. Use `DownloadBuildArtifacts@1`
for Azure DevOps Server. [Download Pipeline Artifact](provider-sources.md#download-pipeline-artifacts)

```yaml
- task: DownloadPipelineArtifact@2
  displayName: 'Download Pipeline Artifact'
  inputs:
    buildType: 'current'
    artifactName: 'drop'
    targetPath: '$(Pipeline.Workspace)'
```

## Test and Code Coverage Tasks

### PublishTestResults@2

Match the result format and file glob to the test command. Publish available
results when tests fail. [Test results task](provider-sources.md#publish-test-results)

```yaml
- task: PublishTestResults@2
  displayName: 'Publish Test Results'
  condition: succeededOrFailed()
  inputs:
    testResultsFormat: 'JUnit'
    testResultsFiles: 'junit/test-results.xml'
    searchFolder: '$(System.DefaultWorkingDirectory)'
    mergeTestResults: true
    failTaskOnFailedTests: true
    failTaskOnFailureToPublishResults: true
    failTaskOnMissingResultsFile: true
```

### PublishCodeCoverageResults@2

Point to the XML produced by the coverage tool. Set `pathToSources` when the
coverage report stores relative source paths. Run `UseDotNet@2` earlier in the
pipeline with the SDK version selected by the project.

```yaml
- task: PublishCodeCoverageResults@2
  displayName: Publish code coverage
  condition: succeededOrFailed()
  inputs:
    summaryFileLocation: '$(System.DefaultWorkingDirectory)/coverage.xml'
    failIfCoverageEmpty: true
    pathToSources: '$(Build.SourcesDirectory)'
```

[Code coverage task inputs and prerequisites](provider-sources.md#publish-code-coverage)

## Utility Tasks

### CopyFiles@2

Copy files to a target folder.

```yaml
- task: CopyFiles@2
  displayName: 'Copy Files'
  inputs:
    SourceFolder: '$(Build.SourcesDirectory)'
    Contents: |
      **/*.js
      **/*.json
      !node_modules/**
    TargetFolder: '$(Build.ArtifactStagingDirectory)'
    CleanTargetFolder: true
```

### DeleteFiles@1

Delete files from the agent.

```yaml
- task: DeleteFiles@1
  displayName: 'Delete Files'
  inputs:
    SourceFolder: '$(Build.SourcesDirectory)'
    Contents: |
      **/node_modules
      **/temp
```

### Cache@2

Cache files and restore them in future runs.

```yaml
- task: Cache@2
  displayName: 'Cache npm'
  inputs:
    key: 'npm | "$(Agent.OS)" | package-lock.json'
    restoreKeys: |
      npm | "$(Agent.OS)"
    path: $(Pipeline.Workspace)/.npm

- task: Cache@2
  displayName: 'Cache Maven'
  inputs:
    key: 'maven | "$(Agent.OS)" | **/pom.xml'
    restoreKeys: |
      maven | "$(Agent.OS)"
    path: $(Pipeline.Workspace)/.m2/repository
```

### PowerShell@2 / Bash@3

Run PowerShell or Bash scripts.

```yaml
- task: PowerShell@2
  displayName: 'Run PowerShell Script'
  inputs:
    targetType: 'inline'
    script: |
      Write-Host "Running PowerShell"
      Get-ChildItem -Path $(Build.SourcesDirectory)

- task: Bash@3
  displayName: 'Run Bash Script'
  inputs:
    targetType: 'inline'
    script: |
      echo "Running Bash"
      ls -la $(Build.SourcesDirectory)
```

## Security Tasks

### SonarCloudPrepare@1 / SonarCloudAnalyze@1

SonarCloud code analysis.

```yaml
- task: SonarCloudPrepare@1
  inputs:
    SonarCloud: 'SonarCloud'
    organization: 'myorg'
    scannerMode: 'CLI'
    configMode: 'manual'
    cliProjectKey: 'myproject'
    cliProjectName: 'My Project'

- task: SonarCloudAnalyze@1
  displayName: 'Run SonarCloud Analysis'

- task: SonarCloudPublish@1
  displayName: 'Publish SonarCloud Results'
  inputs:
    pollingTimeoutSec: '300'
```

### WhiteSource@21

WhiteSource security and license scanning.

```yaml
- task: WhiteSource@21
  inputs:
    cwd: '$(Build.SourcesDirectory)'
    projectName: 'MyProject'
```

## Version Control Tasks

### GitHubRelease@1

Create a GitHub release.

```yaml
- task: GitHubRelease@1
  displayName: 'Create GitHub Release'
  inputs:
    gitHubConnection: 'GitHubServiceConnection'
    repositoryName: '$(Build.Repository.Name)'
    action: 'create'
    target: '$(Build.SourceVersion)'
    tagSource: 'gitTag'
    tag: '$(Build.BuildNumber)'
    title: 'Release $(Build.BuildNumber)'
    releaseNotesSource: 'inline'
    releaseNotesInline: 'Release notes here'
    assets: '$(Build.ArtifactStagingDirectory)/**'
```

## Best Practices

1. **Pin task versions**: Always specify the task major version and use the latest supported major for that task (for example, `Docker@2`; `@0` is valid when that task only ships major `0`)
2. **Use displayName**: Add clear display names for all tasks
3. **Cache dependencies**: Use Cache@2 for package managers
4. **Use conditions**: Control task execution with conditions
5. **Set timeouts**: Prevent hung tasks with timeoutInMinutes
6. **Use service connections**: Store credentials in service connections, not in pipeline
7. **Publish test results**: Always publish test results for visibility
8. **Publish artifacts**: Select the artifact tasks for Azure DevOps Services or Server
9. **Error handling**: Use continueOnError for non-critical tasks
10. **Environment variables**: Pass sensitive data via env, not as task inputs

## Finding Task Documentation

Select the installed task major and the target Azure DevOps product. Verify
required inputs and defaults in the official reference, then inspect the
upstream task manifest when those details depend on the exact version.
[Task reference](https://learn.microsoft.com/en-us/azure/devops/pipelines/tasks/reference/) · [Task source](https://github.com/microsoft/azure-pipelines-tasks)

## Task Versioning

Tasks follow semantic versioning:

```yaml
# Major version (recommended)
- task: TaskName@2

# Full version (for specific fixes)
- task: TaskName@2.3.1
```

Pin a known-compatible major version for your environment. Upgrade deliberately after compatibility checks.

## Custom Tasks

Use the name or identifier and major version exposed by the installed
extension. Use a step template to reuse YAML steps. [Step template schema](provider-sources.md#step-templates)

## Done Criteria

Confirm task availability, required inputs, and output paths on the target
pipeline. Record the validation checks and any provider assumptions.
[Validation procedure](../SKILL.md#verify-and-return)
