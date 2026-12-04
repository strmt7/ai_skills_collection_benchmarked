"""Check exit propagation and stage prerequisites in the maintained examples."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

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
