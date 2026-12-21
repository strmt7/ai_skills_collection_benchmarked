# Azure Pipelines task inputs

The [upstream task guide](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/azure-pipelines-generator/docs/tasks-reference.md)
at v1.0.0 had the same Git blob at revision 276af751e659315aaf56d3ad13d7c26f4e72e28a.
The maintained guide previously passed version to UsePythonVersion@0.
That task reads versionSpec. The DockerCompose@0 and KubernetesManifest@0
manifests also marked both versions deprecated.

Run `python -m pytest -q tests/test_azure_task_inputs.py` from the repository root.
The check covers 97 uses of 29 built-in task versions in maintained examples
and YAML documentation blocks. It accounts separately for four syntax
placeholders and four third-party examples. The previous package reproduced
the Python input mismatch. No unknown built-in input names remained after revision.

To audit [inputs.json](inputs.json), use the raw files in
[Microsoft's v284 Tasks directory](https://github.com/microsoft/azure-pipelines-tasks/tree/cb06f28c1c42e5b8649e3d05393d72432f6ee737/Tasks).
For each Name@Major, compare the SHA-256 of NameVMajor/task.json before
newline conversion. Check name, version.Major and preview, reject deprecated
versions, then compare the sorted union of input names and aliases.
UseNode@1 is marked preview. Recheck availability on the target installation.

Input matching ignores case. It does not evaluate conditions, service-populated
choices, task availability, cluster permissions or live deployments. Provision
the target namespace before running the deployment examples.
