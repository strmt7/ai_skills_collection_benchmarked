"""Check exit propagation and stage prerequisites in the maintained examples."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "included/improved/skills/azure-pipelines-generator/examples"


@pytest.mark.skipif(sys.platform != "linux", reason="The example's Go matrix uses a Linux agent")
@pytest.mark.parametrize(("exit_code", "coverage_generated"), [(0, True), (42, True), (42, False)])
def test_go_example_preserves_test_exit_and_collects_available_reports(
    tmp_path: Path, exit_code: int, coverage_generated: bool
) -> None:
    bash = shutil.which("bash")
    if bash is None:
        pytest.skip("The Linux Go example requires Bash")

    workflow = yaml.safe_load((EXAMPLES / "go-cicd.yml").read_bytes())
    jobs = workflow["stages"][0]["jobs"]
    assert jobs[1]["dependsOn"] == "TestMatrix"
    steps = {step.get("displayName"): step for step in jobs[0]["steps"]}
    test_step = steps["Run Go tests with coverage"]
    collect_step = steps["Collect Go test and coverage reports"]
    publish_step = steps["Publish Go test and coverage artifacts"]
    assert collect_step["condition"] == publish_step["condition"] == "succeededOrFailed()"
    assert publish_step["inputs"]["targetPath"] == collect_step["env"]["GO_TEST_REPORT_DIR"]
    assert publish_step["inputs"]["artifact"] == "go-test-$(goTestVersion)"

    binaries = tmp_path / "tool bin"
    binaries.mkdir()
    go = binaries / "go"
    go.write_text(
        """#!/bin/sh
set -eu
if [ "$1" = test ]; then
    test "$2" = -json
    test "$3" = -race
    printf '{"Action":"%s","Package":"local-example"}\\n' "$FIXTURE_ACTION"
    if [ "$FIXTURE_COVERAGE" = yes ]; then
        printf 'mode: atomic\\n' > coverage.out
    fi
    exit "$FIXTURE_EXIT"
fi
test "$1" = tool
test "$2" = cover
test "$3" = -html=coverage.out
test "$4" = -o
printf '<html>coverage control</html>\\n' > "$5"
""",
        encoding="utf-8",
        newline="\n",
    )
    go.chmod(0o700)
    destination = tmp_path / "Reports é"
    env = {
        "PATH": os.pathsep.join((str(binaries), os.defpath)),
        "LC_ALL": "C.UTF-8",
        "FIXTURE_ACTION": "pass" if exit_code == 0 else "fail",
        "FIXTURE_COVERAGE": "yes" if coverage_generated else "no",
        "FIXTURE_EXIT": str(exit_code),
        "GO_TEST_REPORT_DIR": str(destination),
    }
    status = subprocess.run(
        [bash, "-c", test_step["bash"]], cwd=tmp_path, env=env, capture_output=True, timeout=15, check=False
    )
    assert status.returncode == exit_code
    subprocess.run(
        [bash, "-c", collect_step["bash"]], cwd=tmp_path, env=env, capture_output=True, timeout=15, check=True
    )
    log = destination / "test-output.jsonl"
    assert log.read_bytes() == status.stdout
    assert json.loads(log.read_bytes())["Action"] == env["FIXTURE_ACTION"]
    expected = {"test-output.jsonl", "coverage.out", "coverage.html"} if coverage_generated else {"test-output.jsonl"}
    assert {path.name for path in destination.iterdir()} == expected


def test_production_branch_can_run_its_staging_prerequisite() -> None:
    pipeline = yaml.safe_load((EXAMPLES / "multi-stage-cicd.yml").read_bytes())
    stages = {row["stage"]: row for row in pipeline["stages"]}
    staging, production = stages["DeployStaging"], stages["DeployProduction"]
    source_branch = r"eq\(variables\['Build\.SourceBranch'\], '(refs/heads/[^']+)'\)"
    assert re.findall(source_branch, production["condition"]) == ["refs/heads/main"]
    assert set(re.findall(source_branch, staging["condition"])) == {"refs/heads/main", "refs/heads/develop"}
    assert "or(" in staging["condition"]
    assert staging["condition"].startswith("and(succeeded(),")
    assert production["condition"].startswith("and(succeeded(),")
    assert production["dependsOn"] == ["Test", "DeployStaging"]


def _examples_under(document: str, heading: str) -> list[Any]:
    """Read the individual YAML documents under one heading."""
    text = (EXAMPLES.parent / "docs" / document).read_text(encoding="utf-8")
    tokens = re.compile(
        r"^```(?P<language>[^\n`]*)\n(?P<code>.*?)^```[ \t]*$|^#{1,6} (?P<title>[^\n]+)$",
        flags=re.DOTALL | re.MULTILINE,
    )
    active = False
    examples = []
    for token in tokens.finditer(text):
        if token["title"] is not None:
            if active:
                break
            active = token["title"] == heading
        elif active and token["language"] == "yaml":
            examples.append(yaml.safe_load(token["code"]))
    assert examples
    return examples


def test_yaml_reference_keeps_alternate_pools_and_provider_contract() -> None:
    hosted, self_hosted = _examples_under("yaml-schema.md", "pool")
    assert hosted["pool"] == {"vmImage": "ubuntu-22.04"}
    assert self_hosted["pool"] == {"name": "MyAgentPool", "demands": ["agent.os -equals Linux"]}
    [variables] = _examples_under("yaml-schema.md", "variables")
    assert variables["variables"] == [
        {"name": "buildConfiguration", "value": "Release"},
        {"group": "build-settings"},
        {"template": "variables-template.yml"},
    ]
    guides = EXAMPLES.parent / "docs"
    for name in ("yaml-schema.md", "best-practices.md"):
        text = (guides / name).read_text(encoding="utf-8")
        assert re.search(r"GitHub (and|or) Bitbucket Cloud", text)
        assert re.search(r"Azure\s+Repos Git", text)


def test_documented_node_template_consumes_its_declared_input() -> None:
    template, pipeline = _examples_under("best-practices.md", "3. Use Templates for Reusability")
    [version] = template["parameters"]
    [included] = pipeline["steps"]
    assert version["name"] == "nodeVersion" and version["type"] == "string"
    assert included["template"] == "templates/npm-build.yml"
    assert included["parameters"] == {"nodeVersion": version["default"]}
    node_task = template["steps"][0]
    assert node_task["task"] == "UseNode@1"
    assert node_task["inputs"] == {"versionSource": "spec", "version": "${{ parameters.nodeVersion }}"}


def test_documented_deployments_preserve_dependency_status() -> None:
    [pipeline] = _examples_under("best-practices.md", "1. Multi-Environment Deployment")
    build, staging, production = pipeline["stages"]
    assert staging["dependsOn"] == build["stage"]
    assert production["dependsOn"] == [build["stage"], staging["stage"]]
    for stage, environment in ((staging, "Staging"), (production, "Production")):
        assert stage["condition"] == f"and(succeeded(), ${{{{ eq(parameters.deployTo{environment}, true) }}}})"
        [deployment] = stage["jobs"]
        assert deployment["environment"] == environment.lower()
        assert "bash" in deployment["strategy"]["runOnce"]["deploy"]["steps"][0]


def test_template_debug_step_passes_the_value_as_environment() -> None:
    [template] = _examples_under("templates-guide.md", "Template Syntax Validation")
    [step] = template["steps"]
    assert step["env"] == {"TARGET_ENVIRONMENT": "${{ parameters.environment }}"}
    bash = shutil.which("bash")
    if sys.platform != "linux" or bash is None:
        return
    result = subprocess.run(
        [bash, "-c", step["bash"]],
        env={"TARGET_ENVIRONMENT": "staging é"},
        capture_output=True,
        timeout=15,
        check=True,
    )
    assert result.stdout == "Environment: staging é\n".encode()


def test_documented_matrix_names_do_not_depend_on_image_or_runtime_labels() -> None:
    [template] = _examples_under("templates-guide.md", "Matrix Build Template")
    [declared] = template["parameters"]
    cases = declared["default"]
    assert declared["name"] == "matrix" and len(cases) == 2
    assert all(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,99}", name) for name in cases)
    assert {row["nodeVersion"] for row in cases.values()} == {"24.x"}
    [job] = template["jobs"]
    assert job["strategy"]["matrix"] == "${{ parameters.matrix }}"
    assert job["pool"]["vmImage"] == "$(imageName)"
    assert job["steps"][0]["inputs"]["version"] == "$(nodeVersion)"


def test_documented_job_and_stage_ids_are_separate_from_display_values() -> None:
    job_template, job_consumer = _examples_under("templates-guide.md", "2. Job Templates")
    [job] = job_template["jobs"]
    assert job["job"] == "${{ parameters.jobName }}"
    names = [entry["parameters"]["jobName"] for entry in job_consumer["jobs"]]
    assert len(set(names)) == len(names)
    assert all(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name) for name in names)
    stage_template, stage_consumer = _examples_under("templates-guide.md", "3. Stage Templates")
    [stage] = stage_template["stages"]
    assert stage["stage"] == "${{ parameters.stageName }}"
    staging, production = stage_consumer["stages"][1:]
    assert production["parameters"]["dependsOn"] == [staging["parameters"]["stageName"]]


def test_documented_task_examples_keep_explicit_project_and_failed_reports() -> None:
    [dotnet_steps] = _examples_under("tasks-reference.md", "DotNetCoreCLI@2")
    publish = dotnet_steps[-1]["inputs"]
    assert publish["command"] == "publish"
    assert publish["publishWebProjects"] is False
    assert publish["projects"] == "src/App/App.csproj"
    [test_steps] = _examples_under("tasks-reference.md", "PublishTestResults@2")
    [coverage_steps] = _examples_under("tasks-reference.md", "PublishCodeCoverageResults@2")
    assert test_steps[0]["condition"] == coverage_steps[0]["condition"] == "succeededOrFailed()"
    assert test_steps[0]["inputs"]["failTaskOnFailedTests"] is True
    assert coverage_steps[0]["inputs"]["summaryFileLocation"].endswith("/coverage.xml")


def test_optional_reference_links_resolve_in_the_provider_index() -> None:
    docs = EXAMPLES.parent / "docs"
    index = (docs / "provider-sources.md").read_text(encoding="utf-8")
    headings = re.findall(r"^## (.+)$", index, flags=re.MULTILINE)
    anchors = {heading.lower().replace(".", "").replace(" ", "-") for heading in headings}
    for name in ("best-practices", "tasks-reference", "templates-guide", "yaml-schema"):
        source = (docs / f"{name}.md").read_text(encoding="utf-8")
        references = re.findall(r"\(provider-sources\.md#([a-z0-9-]+)\)", source)
        assert references and set(references) <= anchors
