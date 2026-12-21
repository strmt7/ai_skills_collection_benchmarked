"""Check exit propagation and stage prerequisites in the maintained examples."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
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
    assert hosted["pool"] == {"vmImage": "ubuntu-24.04"}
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


def test_hosted_matrix_selects_the_requested_system_and_installs_before_build() -> None:
    [example] = _examples_under("yaml-schema.md", "Regular Job")
    [job] = example["jobs"]
    assert job["pool"]["vmImage"] == "$(imageName)"
    matrix = job["strategy"]["matrix"]
    assert {row["imageName"].split("-")[0].lower() for row in matrix.values()} == {"ubuntu", "macos", "windows"}
    assert len({row["imageName"] for row in matrix.values()}) == len(matrix)
    select, install, build = job["steps"]
    assert select["task"] == "UseNode@1" and select["inputs"]["version"] == "24.x"
    assert install["script"] == "npm ci" and build["script"] == "npm run build"


def test_host_job_connects_to_the_published_service_port() -> None:
    [example] = _examples_under("yaml-schema.md", "Service Containers")
    [job] = example["jobs"]
    [db] = example["resources"]["containers"]
    assert "container" not in job
    [(alias, resource)] = job["services"].items()
    assert resource == db["container"]
    assert db["ports"] == ["127.0.0.1::5432"]
    assert "pg_isready -h 127.0.0.1" in db["options"]
    select, install, test = job["steps"]
    assert select["task"] == "UseNode@1"
    assert install["script"] == "npm ci" and test["script"] == "npm test"
    env = test["env"]
    assert env["PGHOST"] == "127.0.0.1"
    assert env["PGPORT"] == f"$(agent.services.{alias}.ports.5432)"
    for key in ("USER", "PASSWORD", "DATABASE"):
        assert env["PG" + key] == db["env"]["POSTGRES_" + ("DB" if key == "DATABASE" else key)]
    assert re.fullmatch(r"\$\([a-zA-Z0-9_]+\)", env["PGPASSWORD"])


def test_matrix_template_and_timeout_examples_include_work() -> None:
    [matrix] = _examples_under("best-practices.md", "5. Use Matrix for Parallel Execution")
    assert matrix["steps"][0]["inputs"]["version"] == "$(nodeVersion)"
    assert all(row["nodeVersion"] for row in matrix["strategy"]["matrix"].values())
    assert [step["script"] for step in matrix["steps"][1:]] == ["npm ci", "npm test"]
    [pipeline] = _examples_under("best-practices.md", "1. Set Timeouts")
    [job] = pipeline["jobs"]
    assert job["timeoutInMinutes"] > job["cancelTimeoutInMinutes"] > 0
    assert job["steps"]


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


def test_python_pipeline_publishes_only_the_tested_wheel_and_matching_reports() -> None:
    pipeline = yaml.safe_load((EXAMPLES / "python-cicd.yml").read_bytes())
    build, dev, prod = pipeline["stages"]
    assert build["stage"] == "Build"
    steps = build["jobs"][0]["steps"]
    named = {step["displayName"]: step for step in steps if "displayName" in step}
    tasks = {step["task"]: step for step in steps if "task" in step}
    lint = named["Lint Python"]
    package = named["Build and install wheel"]
    test = named["Test installed wheel"]
    report = tasks["PublishTestResults@2"]
    coverage = tasks["PublishCodeCoverageResults@2"]
    artifact = tasks["PublishPipelineArtifact@1"]
    assert not any(step.get("continueOnError") for step in steps)
    assert lint["bash"] == "python -m ruff check ."
    ordered = [lint, package, tasks["UseDotNet@2"], test, report, coverage, artifact]
    assert [step for step in steps if step in ordered] == ordered
    assert "python -I -m pytest" in test["bash"]
    assert "##vso[task.setvariable variable=testsStarted]true" in test["bash"]
    assert (
        report["condition"]
        == coverage["condition"]
        == "and(succeededOrFailed(), eq(variables['testsStarted'], 'true'))"
    )
    inputs = report["inputs"]
    assert inputs["searchFolder"] == test["env"]["REPORT_DIR"]
    assert inputs["testResultsFormat"] == "JUnit"
    assert inputs["testResultsFiles"] == "tests.xml" and '--junitxml="$REPORT_DIR/tests.xml"' in test["bash"]
    for key in ("failTaskOnFailedTests", "failTaskOnFailureToPublishResults", "failTaskOnMissingResultsFile"):
        assert inputs[key] is True
    assert coverage["inputs"] == {
        "summaryFileLocation": inputs["searchFolder"] + "/coverage.xml",
        "failIfCoverageEmpty": True,
    }
    assert '--cov-report="xml:$REPORT_DIR/coverage.xml"' in test["bash"]
    assert "condition" not in artifact
    assert artifact["inputs"]["targetPath"] == package["env"]["WHEEL_DIR"] == "$(Build.ArtifactStagingDirectory)/wheel"
    for stage, branch, environment in ((dev, "develop", "development"), (prod, "main", "production")):
        assert stage["dependsOn"] == "Build"
        assert stage["condition"] == f"and(succeeded(), eq(variables['Build.SourceBranch'], 'refs/heads/{branch}'))"
        (job,) = stage["jobs"]
        checkout, download, hook = job["strategy"]["runOnce"]["deploy"]["steps"]
        assert checkout == {"checkout": "self"}
        assert download == {"download": "current", "artifact": artifact["inputs"]["artifact"]}
        assert hook["env"]["WHEEL_DIR"] == "$(Pipeline.Workspace)/" + download["artifact"]
        assert hook["env"]["DESTINATION"] == job["environment"] == environment


@pytest.mark.skipif(sys.platform != "linux", reason="The Python deployment jobs use Linux Bash")
@pytest.mark.parametrize("stage", [1, 2])
def test_python_deployment_requires_one_wheel_and_propagates_project_status(tmp_path: Path, stage: int) -> None:
    pipeline = yaml.safe_load((EXAMPLES / "python-cicd.yml").read_bytes())
    job = pipeline["stages"][stage]["jobs"][0]
    hook = job["strategy"]["runOnce"]["deploy"]["steps"][-1]
    folder = tmp_path / "downloaded wheels"
    folder.mkdir()
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    env = {"PATH": os.defpath, "WHEEL_DIR": str(folder), "DESTINATION": job["environment"]}

    def run() -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            ["bash", "-c", hook["bash"]], env=env, cwd=tmp_path, capture_output=True, timeout=10, check=False
        )

    assert run().returncode != 0
    (folder / "package.whl").write_bytes(b"wheel bytes")
    assert run().returncode != 0
    (scripts / "deploy.sh").write_text('printf "%s:" "$1"\ncat "$2"\nexit 23\n', encoding="utf-8")
    result = run()
    assert result.returncode == 23
    assert result.stdout == job["environment"].encode() + b":wheel bytes"
    (folder / "other.whl").write_bytes(b"another build")
    result = run()
    assert result.returncode == 1 and not result.stdout


def test_node_pipelines_share_one_report_contract() -> None:
    def load(name: str) -> dict[str, Any]:
        return yaml.safe_load((EXAMPLES / name).read_bytes())

    basic = load("basic-ci.yml")
    multi = load("multi-stage-cicd.yml")
    reusable = load("templates/build-template.yml")
    consumer = load("template-usage.yml")["stages"][0]["jobs"][0]["steps"][0]
    assert consumer["template"] == "templates/build-template.yml"
    assert consumer["parameters"]["runTests"] is True
    defaults = {row["name"]: row["default"] for row in reusable["parameters"]}
    assert consumer["parameters"]["nodeVersion"] == defaults["nodeVersion"] == "26.x"
    assert all(p["variables"]["nodeVersion"] == defaults["nodeVersion"] for p in (basic, multi))
    assert not any(step.get("continueOnError") for step in basic["steps"])
    for steps in (basic["steps"], multi["stages"][1]["jobs"][0]["steps"]):
        includes = [s for s in steps if "template" in s]
        assert includes == [{"template": "templates/node-tests.yml"}]
    (branch,) = [s for s in reusable["steps"] if "${{ if eq(parameters.runTests, true) }}" in s]
    (include,) = branch["${{ if eq(parameters.runTests, true) }}"]
    assert include == {
        "template": "node-tests.yml",
        "parameters": {"workingDirectory": "${{ parameters.workingDirectory }}"},
    }
    sdk, test, junit, coverage = load("templates/node-tests.yml")["steps"]
    assert sdk["task"] == "UseDotNet@2"
    assert test["workingDirectory"] == include["parameters"]["workingDirectory"]
    assert junit["task"] == "PublishTestResults@2" and coverage["task"] == "PublishCodeCoverageResults@2"
    assert junit["condition"] == coverage["condition"] == "and(succeededOrFailed(), ne(variables['jestReports'], ''))"
    assert junit["inputs"]["searchFolder"] == "$(jestReports)"
    assert junit["inputs"]["testResultsFiles"] == "tests.xml"
    assert junit["inputs"]["failTaskOnMissingResultsFile"] is True
    assert coverage["inputs"]["summaryFileLocation"] == "$(jestReports)/cobertura-coverage.xml"
    assert coverage["inputs"]["failIfCoverageEmpty"] is True


@pytest.mark.skipif(sys.platform != "linux", reason="The Jest job uses Linux Bash")
@pytest.mark.parametrize(("exit_code", "reports"), [(0, True), (37, True), (0, False), (0, None)])
def test_node_reporting_rejects_stale_or_missing_outputs(tmp_path: Path, exit_code: int, reports: bool | None) -> None:
    workflow = yaml.safe_load((EXAMPLES / "templates/node-tests.yml").read_bytes())
    script = workflow["steps"][1]["bash"]
    binary = tmp_path / "npm"
    binary.write_text(
        "#!/bin/bash\nset -eu\n"
        '[[ "$*" == *"--coverageReporters=cobertura"* && "$*" == *"--reporters=jest-junit"* ]] || exit 47\n'
        'for arg in "$@"; do case "$arg" in --coverageDirectory=*) dest=${arg#*=} ;; esac; done\n'
        'if [[ "$REPORTS" != "None" ]]; then echo junit > "$JEST_JUNIT_OUTPUT_FILE"; fi\n'
        'if [[ "$REPORTS" == "True" ]]; then echo coverage > "$dest/cobertura-coverage.xml"; fi\n'
        'exit "$STATUS"\n',
        encoding="utf-8",
    )
    binary.chmod(0o755)
    temp = tmp_path / "report space"
    temp.mkdir()
    (tmp_path / "tests.xml").write_text("stale", encoding="utf-8")
    (tmp_path / "cobertura-coverage.xml").write_text("stale", encoding="utf-8")
    env = {
        "PATH": str(tmp_path) + os.pathsep + os.defpath,
        "AGENT_TEMPDIRECTORY": str(temp),
        "STATUS": str(exit_code),
        "REPORTS": str(reports),
    }
    result = subprocess.run(
        ["bash", "-c", script], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=10, check=False
    )
    assert result.returncode == (exit_code if reports else 1)
    (directory,) = temp.iterdir()
    assert result.stdout.strip() == f"##vso[task.setvariable variable=jestReports]{directory}"
    if reports:
        assert (directory / "tests.xml").read_text(encoding="utf-8").strip() == "junit"
        assert (directory / "cobertura-coverage.xml").read_text(encoding="utf-8").strip() == "coverage"


def test_deployment_hooks_and_health_template_paths() -> None:
    for name in ("best-practices.md", "yaml-schema.md"):
        guide = (EXAMPLES.parent / "docs" / name).read_text(encoding="utf-8")
        assert "postDeploy:" not in guide and "strategy.canary.increment" not in guide
        assert "$(strategy.increment)" in guide and "postRouteTraffic:" in guide

    health = EXAMPLES / "templates/check-health.yml"
    for filename, count in (("go-cicd.yml", 2), ("templates/deploy-template.yml", 1), ("multi-stage-cicd.yml", 2)):
        path = EXAMPLES / filename
        pipeline = yaml.safe_load(path.read_bytes())
        hooks = [
            job["strategy"]["runOnce"]
            for stage in pipeline["stages"]
            for job in stage.get("jobs", [])
            if "deployment" in job
        ]
        assert all("postDeploy" not in hook for hook in hooks)
        checks = [hook["postRouteTraffic"]["steps"] for hook in hooks if "postRouteTraffic" in hook]
        assert len(checks) == count
        for steps in checks:
            include = steps[-1]
            assert (path.parent / include["template"]).samefile(health)
            assert include["parameters"]["url"].endswith("/health")
    smoke = yaml.safe_load((EXAMPLES / "kubernetes-deploy.yml").read_bytes())["stages"][-1]
    assert (EXAMPLES / smoke["jobs"][0]["steps"][0]["template"]).samefile(health)
    (step,) = yaml.safe_load(health.read_bytes())["steps"]
    assert step["env"] == {"HEALTH_URL": "${{ parameters.url }}"}
    assert step["timeoutInMinutes"] == 1 and not step.get("continueOnError")
    assert "--connect-timeout 5" in step["bash"] and "--max-time 20" in step["bash"]


def test_both_environments_promote_the_same_build_and_check_the_deployed_app() -> None:
    pipeline = yaml.safe_load((EXAMPLES / "multi-stage-cicd.yml").read_bytes())
    build, tests, staging, production = pipeline["stages"]
    assert tests["dependsOn"] == build["stage"] and staging["dependsOn"] == tests["stage"]
    (publish,) = [step for step in build["jobs"][0]["steps"] if step.get("task") == "PublishPipelineArtifact@1"]
    assert publish["inputs"]["targetPath"] == "$(Build.SourcesDirectory)/dist"
    assert pipeline["variables"]["stagingApp"] != pipeline["variables"]["productionApp"]
    for stage, environment in ((staging, "staging"), (production, "production")):
        (job,) = stage["jobs"]
        assert job["environment"] == environment
        hooks = job["strategy"]["runOnce"]
        download, deploy = hooks["deploy"]["steps"]
        assert download["download"] == "current" and download["artifact"] == publish["inputs"]["artifact"]
        assert deploy["task"] == "AzureWebApp@1" and not deploy.get("continueOnError")
        inputs = deploy["inputs"]
        assert inputs["package"] == "$(Pipeline.Workspace)/" + download["artifact"]
        assert inputs["appName"] == f"$({environment}App)"
        (check,) = hooks["postRouteTraffic"]["steps"]
        assert check["parameters"]["url"] == f"https://$({environment}Host)/health"


def test_deployment_predicates_cannot_replace_the_success_gate() -> None:
    template = yaml.safe_load((EXAMPLES / "templates/deploy-template.yml").read_bytes())
    (stage,) = template["stages"]
    defaults = {row["name"]: row.get("default") for row in template["parameters"]}
    predicate = "${{ parameters.stageCondition }}"
    assert stage["condition"] == f"and(succeeded(), {predicate})"
    assert defaults["stageCondition"] == "true"
    assert defaults["dependsOn"] == [] and "dependsOn" not in stage
    assert stage["${{ if gt(length(parameters.dependsOn), 0) }}"]["dependsOn"] == "${{ parameters.dependsOn }}"
    hooks = stage["jobs"][0]["strategy"]["runOnce"]
    assert "preDeploy" not in hooks
    assert any("preDeploy" in row for key, row in hooks.items() if isinstance(key, str) and key.startswith("${{ if "))
    build, staging, production = yaml.safe_load((EXAMPLES / "template-usage.yml").read_bytes())["stages"]
    assert build["stage"] == "Build" and "dependsOn" not in staging["parameters"]
    assert production["parameters"]["dependsOn"] == ["Deploy_" + staging["parameters"]["environment"]]
    branch = "variables['Build.SourceBranch']"
    assert staging["parameters"]["stageCondition"] == f"in({branch}, 'refs/heads/main', 'refs/heads/develop')"
    assert production["parameters"]["stageCondition"] == f"eq({branch}, 'refs/heads/main')"


def test_template_guide_examples_and_stage_inputs() -> None:
    guide = (EXAMPLES.parent / "docs/templates-guide.md").read_text(encoding="utf-8")
    blocks = re.findall(r"^```yaml\n(.*?)^```", guide, re.MULTILINE | re.DOTALL)
    assert blocks and all(isinstance(yaml.safe_load(block), dict) for block in blocks)
    template, consumer = _examples_under("templates-guide.md", "3. Stage Templates")
    params = template["parameters"]
    required = {item["name"] for item in params if "default" not in item}
    allowed = {item["name"] for item in params}
    build, staging, production = consumer["stages"]
    assert staging["parameters"]["dependsOn"] == [build["stage"]]
    for entry in (staging, production):
        assert required <= entry["parameters"].keys() <= allowed
    (stage,) = template["stages"]
    assert stage["condition"].startswith("and(succeeded(),")
    hooks = stage["jobs"][0]["strategy"]["runOnce"]
    download, deploy = hooks["deploy"]["steps"]
    assert deploy["task"] == "AzureWebApp@1"
    assert deploy["inputs"]["package"] == "$(Pipeline.Workspace)/" + download["artifact"]
    (check,) = hooks["postRouteTraffic"]["steps"]
    assert check["template"] == "check-health.yml"
    assert deploy["inputs"]["appName"] == "${{ parameters.appName }}"
    assert check["parameters"]["url"] == "https://${{ parameters.healthHost }}/health"
    assert "healthHost" in required
    for entry, target in ((staging, "staging"), (production, "production")):
        assert entry["parameters"]["healthHost"] == f"{target}.example.invalid"
        assert entry["parameters"]["appName"] == f"REPLACE_WITH_{target.upper()}_APP"


def test_dotnet_reports_have_a_single_owner_and_match_the_runner() -> None:
    pipeline = yaml.safe_load((EXAMPLES / "dotnet-cicd.yml").read_bytes())
    build, staging, production = pipeline["stages"]
    steps = build["jobs"][0]["steps"]
    (runner,) = [step["inputs"] for step in steps if step["inputs"].get("command") == "test"]
    assert runner["publishTestResults"] is False
    (trx,) = [step for step in steps if step["task"].startswith("PublishTestResults@")]
    (coverage,) = [step for step in steps if step["task"].startswith("PublishCodeCoverageResults@")]
    assert trx["task"] == "PublishTestResults@2" and coverage["task"] == "PublishCodeCoverageResults@2"
    assert trx["condition"] == coverage["condition"] == "succeededOrFailed()"
    assert not any(step.get("continueOnError") for step in steps)
    folder = trx["inputs"]["searchFolder"]
    assert f'--results-directory "{folder}"' in runner["arguments"]
    assert f'--logger "trx;LogFileName={trx["inputs"]["testResultsFiles"]}"' in runner["arguments"]
    assert "RunConfiguration.TreatNoTestsAsError=true" in runner["arguments"]
    assert '--collect:"XPlat Code Coverage"' in runner["arguments"]
    assert coverage["inputs"]["summaryFileLocation"] == folder + "/*/coverage.cobertura.xml"
    assert coverage["inputs"]["failIfCoverageEmpty"] is True
    [tasks] = _examples_under("tasks-reference.md", "PublishTestResults@2")
    for inputs in (trx["inputs"], tasks[0]["inputs"]):
        assert inputs["failTaskOnMissingResultsFile"] is True
        assert inputs["failTaskOnFailureToPublishResults"] is True
        assert inputs["failTaskOnFailedTests"] is True
    publish, artifact = (step["inputs"] for step in steps[-2:])
    assert publish["publishWebProjects"] is publish["zipAfterPublish"] is publish["modifyOutputPath"] is False
    assert publish["projects"] == "src/App/App.csproj"
    assert f'--output "{artifact["targetPath"]}"' in publish["arguments"]
    for stage in (staging, production):
        hooks = stage["jobs"][0]["strategy"]["runOnce"]
        download, task = hooks["deploy"]["steps"]
        assert download["artifact"] == artifact["artifact"]
        assert task["inputs"]["package"] == "$(Pipeline.Workspace)/" + artifact["artifact"]
        (health,) = hooks["postRouteTraffic"]["steps"]
        assert health["template"] == "templates/check-health.yml"
        environment = stage["jobs"][0]["environment"]
        assert task["inputs"]["appName"] == f"$({environment}App)"
        assert health["parameters"]["url"] == f"https://$({environment}Host)/health"


def test_documented_checks_keep_failure_and_use_published_artifacts() -> None:
    (pipeline,) = _examples_under("best-practices.md", "1. Multi-Environment Deployment")
    build, *deployments = pipeline["stages"]
    command, publish = build["jobs"][0]["steps"]
    assert command["bash"] == "bash scripts/build-and-test.sh"
    for stage in deployments:
        job = stage["jobs"][0]
        (step,) = job["strategy"]["runOnce"]["deploy"]["steps"]
        assert step["bash"] == f'bash "$(Pipeline.Workspace)/{publish["artifact"]}/deploy.sh" {job["environment"]}'
    for name in ("best-practices", "tasks-reference", "yaml-schema"):
        text = (EXAMPLES.parent / "docs" / f"{name}.md").read_text(encoding="utf-8")
        blocks = re.findall(r"^```yaml\n(.*?)^```", text, re.MULTILINE | re.DOTALL)
        assert blocks and all(yaml.safe_load(block) is not None for block in blocks)
        assert "continueOnError: true" not in text


@pytest.mark.parametrize("filename", ["multi-stage-cicd.yml", "dotnet-cicd.yml", "template-usage.yml"])
def test_web_app_targets_have_separate_resource_and_host_inputs(filename: str) -> None:
    pipeline = yaml.safe_load((EXAMPLES / filename).read_bytes())
    for target in ("staging", "production"):
        assert pipeline["variables"][target + "App"] == f"REPLACE_WITH_{target.upper()}_APP"
        assert pipeline["variables"][target + "Host"] == f"{target}.example.invalid"


def test_reusable_web_app_binds_the_health_host_to_each_environment() -> None:
    template = yaml.safe_load((EXAMPLES / "templates/deploy-template.yml").read_bytes())
    (host,) = (param for param in template["parameters"] if param["name"] == "healthHost")
    assert host["type"] == "string" and "default" not in host
    hooks = template["stages"][0]["jobs"][0]["strategy"]["runOnce"]
    assert hooks["deploy"]["steps"][-1]["inputs"]["appName"] == "${{ parameters.appName }}"
    (check,) = hooks["postRouteTraffic"]["steps"]
    assert check["parameters"]["url"] == "https://${{ parameters.healthHost }}/health"
    _, staging, production = yaml.safe_load((EXAMPLES / "template-usage.yml").read_bytes())["stages"]
    for entry, target in ((staging, "staging"), (production, "production")):
        assert entry["template"] == "templates/deploy-template.yml"
        args = entry["parameters"]
        assert args["environment"] == target
        assert args["appName"] == f"$({target}App)"
        assert args["healthHost"] == f"$({target}Host)"


def test_web_app_consumes_published_directory() -> None:
    build = yaml.safe_load((EXAMPLES / "templates/build-template.yml").read_bytes())
    (published,) = build["steps"][-1]["${{ if eq(parameters.publishArtifacts, true) }}"]
    assert published["inputs"]["targetPath"] == "${{ parameters.workingDirectory }}/dist"
    deploy = yaml.safe_load((EXAMPLES / "templates/deploy-template.yml").read_bytes())
    download, task = deploy["stages"][0]["jobs"][0]["strategy"]["runOnce"]["deploy"]["steps"]
    assert download["download"] == "current" and download["artifact"] == "${{ parameters.artifactName }}"
    assert task["inputs"]["package"] == "$(Pipeline.Workspace)/" + download["artifact"]
    consumer = yaml.safe_load((EXAMPLES / "template-usage.yml").read_bytes())
    build_stage, staging, production = consumer["stages"]
    assert build_stage["jobs"][0]["steps"][0]["parameters"]["publishArtifacts"] is True
    assert {stage["parameters"]["artifactName"] for stage in (staging, production)} == {published["inputs"]["artifact"]}


@pytest.mark.skipif(sys.platform != "linux", reason="The health check runs on a Linux agent")
@pytest.mark.parametrize("status", [200, 204, 302, 404, 503])
def test_health_step_requires_direct_success(status: int) -> None:
    bash = shutil.which("bash")
    if bash is None or shutil.which("curl") is None:
        pytest.skip("Install Bash and curl to exercise the Linux deployment step")
    (step,) = yaml.safe_load((EXAMPLES / "templates/check-health.yml").read_bytes())["steps"]

    class Response(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(status)
            if status == 302:
                self.send_header("Location", "/login")
            self.end_headers()

    with HTTPServer(("127.0.0.1", 0), Response) as server:
        server.timeout = 5
        url = f"http://127.0.0.1:{server.server_port}/health"
        with subprocess.Popen(
            [bash, "-c", step["bash"]],
            env={"PATH": os.environ["PATH"], "HEALTH_URL": url},
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ) as process:
            try:
                server.handle_request()
                stdout, stderr = process.communicate(timeout=5)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
    assert process.returncode == (0 if status in {200, 204} else 1), (stdout, stderr)
    assert f"HTTP {status}".encode() in stdout + stderr
