"""Independent command-line controls for literal pipeline sequence preflight."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BASE = Path("by-category/cloud-azure-microsoft-sdks/latest-release-devops")
SOURCE = ROOT / "included/skills" / BASE / "azure-pipelines-validator"
OVERLAY = ROOT / "included/repaired/skills" / BASE / "azure-pipelines-sequence-preflight"
HISTORY = ROOT / "artifacts/repaired-skill-readiness/azure-pipeline-sequence-preflight-v1"
HOOKS = HISTORY.with_name("azure-pipeline-sequence-preflight-v2")
INSERTIONS = HISTORY.with_name("azure-pipeline-sequence-preflight-v3")
EVIDENCE = HISTORY.with_name("azure-pipeline-sequence-preflight-v4")
PREFLIGHT = OVERLAY / "preflight.py"


def test_manifest_and_observed_source_bindings():
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    manifest = json.loads((OVERLAY / "repair.json").read_text(encoding="utf-8"))
    assert not manifest["azure_service_run"] and not manifest["model_performance_claim"]
    for original, saved in [
        ("SKILL.md", "original.SKILL.md"),
        ("scripts/validate_syntax.py", "original.validate_syntax.py"),
    ]:
        assert (SOURCE / original).read_bytes().replace(b"\r\n", b"\n") == (
            OVERLAY / "provenance" / saved
        ).read_bytes().replace(b"\r\n", b"\n")
    for base, key, ignore in [
        (OVERLAY, "overlay_sha256", {"repair.json"}),
        (EVIDENCE, "evidence_sha256", set()),
    ]:
        assert {
            p.relative_to(base).as_posix(): digest(p)
            for p in base.rglob("*")
            if p.is_file() and p.relative_to(base).as_posix() not in ignore
        } == manifest[key]
    assert manifest["historical_evidence_sha256"] == {
        base.name: {p.relative_to(base).as_posix(): digest(p) for p in base.rglob("*") if p.is_file()}
        for base in (HISTORY, HOOKS, INSERTIONS)
    }
    lock = (OVERLAY / "requirements.txt").read_bytes()
    assert lock.startswith(b"pyyaml==") and lock in (ROOT / "requirements-dev-lock.txt").read_bytes()
    assert manifest["readiness_evidence"] == (EVIDENCE / "qualification.json").relative_to(ROOT).as_posix()
    summary = json.loads((EVIDENCE / "qualification.json").read_bytes())
    assert summary["candidate_sha256"] == digest(PREFLIGHT)
    assert summary["source_sha256"] == digest(OVERLAY / "provenance/original.validate_syntax.py")
    assert summary["requirements_sha256"] == digest(OVERLAY / "requirements.txt")
    assert not summary["azure_service_run"] and not summary["agent_performance_tested"]

    for runner in ("baseline_runner", "hook_runner", "insertion_runner", "input_runner"):
        assert digest(ROOT / summary[runner]) == summary[runner + "_sha256"]
    assert summary["paired_cases_per_platform"] == 9 + 36 + 24 + 8


@pytest.mark.parametrize("platform_name", ["windows", "linux"])
def test_recorded_insertions(platform_name):
    result = json.loads((EVIDENCE / f"{platform_name}-insertions.json").read_bytes())
    assert result["platform"].lower() == platform_name
    assert result["sha256"] == {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (PREFLIGHT, OVERLAY / "provenance/original.validate_syntax.py", INSERTIONS / "compare_insertions.py")
    }
    assert (OVERLAY / "requirements.txt").read_text(encoding="utf-8").split()[0] == "pyyaml==" + result["pyyaml"]
    assert result["cases"] == [
        [kind, directive, bare, 0, 1 if bare else 2]
        for kind in ("steps", "jobs", "stages")
        for directive in ("if", "elseif", "else", "each")
        for bare in (False, True)
    ]


@pytest.mark.parametrize("platform_name", ["windows", "linux"])
def test_deployment_comparison_covers_each_hook_with_positive_and_negative_controls(platform_name):
    result = json.loads((EVIDENCE / f"{platform_name}-hooks.json").read_bytes())
    assert result["platform"].lower() == platform_name
    assert result["sha256"] == {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (PREFLIGHT, OVERLAY / "provenance/original.validate_syntax.py", HOOKS / "compare_hooks.py")
    }
    assert (OVERLAY / "requirements.txt").read_text(encoding="utf-8").split()[0] == "pyyaml==" + result["pyyaml"]
    assert result["cases"] == [
        [strategy, hook, bare, 0, int(bare)]
        for strategy in ("runOnce", "rolling", "canary")
        for hook in ("preDeploy", "deploy", "routeTraffic", "postRouteTraffic", "on.success", "on.failure")
        for bare in (False, True)
    ]


@pytest.mark.parametrize("platform_name", ["windows", "linux"])
def test_recorded_paired_controls(platform_name):
    result = json.loads((EVIDENCE / f"{platform_name}.json").read_text(encoding="utf-8"))
    assert result["platform"].lower() == platform_name
    assert result["preflight_sha256"] == hashlib.sha256(PREFLIGHT.read_bytes()).hexdigest()
    assert (
        result["source_sha256"]
        == hashlib.sha256((OVERLAY / "provenance/original.validate_syntax.py").read_bytes()).hexdigest()
    )
    assert (
        not result["azure_service_run"]
        and not result["other_validator_components_run"]
        and not result["agent_performance_tested"]
    )
    cases = {case["case"]: case for case in result["cases"]}
    assert len(cases) == 9
    for name in ("bare_step", "bare_job", "bare_stage", "nested_bare_step"):
        assert cases[name]["exit_code"] == 0 and cases[name]["preflight_exit_code"] == 1
    for name in ("conditional_mapping", "step_list_insertion"):
        assert cases[name]["preflight_status"] == "indeterminate"
    assert cases["missing_task_version"]["exit_code"] == 1
    assert cases["missing_task_version"]["preflight_status"] == "no_shape_issues"
    assert result["cp1252"]["unicode_encode_error"] and result["cp1252"]["preflight_exit_code"] == 0


def invoke(tmp_path: Path, content: bytes, *, cp1252: bool = False):
    fixture = tmp_path / "pipeline.yml"
    fixture.write_bytes(content)
    env = dict(os.environ)
    if cp1252:
        env.update(PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
    cmd = [sys.executable, "-X", "utf8=0"] if cp1252 else [sys.executable, "-I", "-X", "utf8"]
    result = subprocess.run([*cmd, str(PREFLIGHT), str(fixture), "--json"], env=env, capture_output=True, timeout=15)
    payload = json.loads(result.stdout)
    assert payload["azure_schema_validated"] is False
    return result, payload


@pytest.mark.parametrize(
    "content",
    [
        b"steps:\n  - script: echo hello\n",
        b"stages:\n  - stage: A\n    jobs:\n      - job: B\n        steps:\n          - bash: echo hello\n",
        b"steps:\n  - task: ExampleTask\n",  # Task-version validation is outside the preflight's scope.
    ],
)
def test_static_shapes(tmp_path, content):
    result, payload = invoke(tmp_path, content)
    assert (result.returncode, payload["status"]) == (0, "no_shape_issues")


@pytest.mark.parametrize(
    ("content", "path", "line", "column"),
    [
        (b"steps:\n  - echo hello\n", "$root.steps[0]", 2, 5),
        (b"jobs:\n  - build\n", "$root.jobs[0]", 2, 5),
        (b"stages:\n  - build\n", "$root.stages[0]", 2, 5),
        (b"jobs:\n  - job: A\n    steps:\n      - echo hello\n", "$root.jobs[0].steps[0]", 4, 9),
        (b"steps:\n  - null\n", "$root.steps[0]", 2, 5),
        (b"steps:\n  - 42\n", "$root.steps[0]", 2, 5),
        (b"steps:\n  - [one, two]\n", "$root.steps[0]", 2, 5),
    ],
)
def test_literal_shapes(tmp_path, content, path, line, column):
    result, payload = invoke(tmp_path, content)
    assert (result.returncode, payload["status"]) == (1, "issues")
    issue = payload["issues"][0]
    assert (issue["path"], issue["line"], issue["column"]) == (path, line, column)


@pytest.mark.parametrize(
    "content",
    [
        b"steps:\n  - ${{ parameters.preBuild }}\n",
        b"steps:\n  - ${{ if eq(parameters.run, true) }}:\n      - script: echo hello\n",
        b"steps:\n  - template: steps.yml\n",
        b"steps: ${{ parameters.steps }}\n",
        b"steps:\n  - unknown: value\n",
        b"jobs:\n  - deployment: A\n",
        b"jobs:\n  - job: A\n    strategy: {}\n    steps: []\n",
        b"steps: []\nsteps: []\n",
        b"steps: []\njobs: []\n",
        b"trigger: none\n",
    ],
)
def test_unresolved_forms_are_not_claimed_valid(tmp_path, content):
    result, payload = invoke(tmp_path, content)
    assert (result.returncode, payload["status"]) == (2, "indeterminate")
    assert payload["deferred"]
    assert not payload["issues"]


def test_conditional_and_mixed_findings(tmp_path):
    result, payload = invoke(tmp_path, b"steps:\n  - ${{ if eq(a, b) }}:\n      - script: x\n  - bare\n")
    assert (result.returncode, payload["status"]) == (1, "issues")
    assert len(payload["issues"]) == len(payload["deferred"]) == 1


@pytest.mark.parametrize("content", [b"steps: [\n", b"- item\n", b"steps: \xff\n"])
def test_invalid_input(tmp_path, content):
    result, payload = invoke(tmp_path, content)
    assert (result.returncode, payload["status"]) == (3, "invalid_input")
    assert payload["error"]


def test_missing_file(tmp_path):
    result = subprocess.run(
        [sys.executable, "-I", str(PREFLIGHT), str(tmp_path / "missing"), "--json"], capture_output=True, timeout=15
    )
    assert result.returncode == 3
    assert json.loads(result.stdout)["status"] == "invalid_input"


def test_explicit_cp1252_output(tmp_path):
    result, payload = invoke(tmp_path, "steps:\n  - script: echo café\n".encode(), cp1252=True)
    assert result.returncode == 0
    assert result.stdout.isascii()
    assert payload["status"] == "no_shape_issues"


@pytest.mark.parametrize("strategy", ["runOnce", "rolling", "canary"])
@pytest.mark.parametrize(
    "hook", ["preDeploy", "deploy", "routeTraffic", "postRouteTraffic", "on.failure", "on.success"]
)
def test_deployment_hooks_check_visible_steps(tmp_path, strategy, hook):
    body = "steps: [bare, {bash: echo}]"
    for field in reversed(hook.split(".")):
        body = field + ": {" + body + "}"
    content = f"jobs:\n- deployment: Ship\n  strategy:\n    {strategy}:\n      {body}\n"
    result, payload = invoke(tmp_path, content.encode())
    assert result.returncode == 1
    [issue] = payload["issues"]
    assert issue["path"] == f"$root.jobs[0].strategy.{strategy}.{hook}.steps[0]"
    assert issue["line"] == 5 and issue["column"] == content.splitlines()[4].index("bare") + 1
    assert payload["entries_checked"] == 2


def test_deployment_finds_multiple_issues_despite_deferred_hooks(tmp_path):
    result, payload = invoke(
        tmp_path,
        b"""stages:
- stage: Promote
  jobs:
  - deployment: Ship
    strategy:
      runOnce:
        preDeploy: ${{ parameters.before }}
        deploy:
          steps: [bare]
        on:
          success:
            steps: ${{ parameters.success }}
          failure:
            steps: bad
""",
    )
    prefix = "$root.stages[0].jobs[0].strategy.runOnce."
    assert result.returncode == 1
    assert [issue["path"] for issue in payload["issues"]] == [prefix + "deploy.steps[0]", prefix + "on.failure.steps"]
    assert {issue["path"] for issue in payload["deferred"]} >= {prefix + "preDeploy", prefix + "on.success.steps"}


@pytest.mark.parametrize("content", [b"steps: [private-example, }", b"steps: \xff", b"steps: " + b"[" * 2000])
def test_bad_input_keeps_source_text_out_of_diagnostics(tmp_path, content):
    result, payload = invoke(tmp_path, content)
    assert result.returncode == 3 and payload["status"] == "invalid_input"
    assert not result.stderr and b"private-example" not in result.stdout
    if content.startswith(b"steps: [private"):
        assert payload["line"] == 1 and payload["column"] == content.index(b"}") + 1


def test_missing_input_keeps_local_paths_out_of_diagnostics(tmp_path):
    result = subprocess.run(
        [sys.executable, "-I", str(PREFLIGHT), str(tmp_path / "private-example.yml"), "--json"],
        capture_output=True,
        timeout=15,
    )
    assert result.returncode == 3 and not result.stderr
    assert b"private-example" not in result.stdout
    assert json.loads(result.stdout)["error"]


def test_reference_deployment_and_outcome_hooks_are_traversed(tmp_path):
    for name, sequences in (("deployment-pipeline.yml", 11), ("regression-runonce-on-failure.yml", 3)):
        result, payload = invoke(tmp_path, (SOURCE / "examples" / name).read_bytes())
        assert (result.returncode, payload["status"]) == (0, "no_shape_issues")
        assert payload["sequences_checked"] == sequences


def test_unknown_deployment_content_is_not_treated_as_a_clean_result(tmp_path):
    for strategy in (
        "future: {}",
        "rolling: {maxParallel: 2}",
        "runOnce: {on: {failure: {}}}",
        "canary: {deploy: {steps: [ {template: check.yml} ]}}",
    ):
        result, payload = invoke(tmp_path, f"jobs:\n- deployment: Ship\n  strategy:\n    {strategy}\n".encode())
        assert (result.returncode, payload["status"]) == (2, "indeterminate")
        assert payload["deferred"] and not payload["issues"]


@pytest.mark.parametrize("kind", ["steps", "jobs", "stages"])
@pytest.mark.parametrize(
    "directive", ["if parameters.enabled", "elseif parameters.retry", "else", "each item in parameters.items"]
)
def test_visible_insertions_keep_the_parent_sequence_kind(tmp_path, kind, directive):
    content = f"{kind}:\n- ${{{{ {directive} }}}}:\n  - bad\n"
    result, payload = invoke(tmp_path, content.encode())
    assert result.returncode == 1
    [issue] = payload["issues"]
    assert issue["path"] == f"$root.{kind}[0].insertion[0]"
    assert kind in issue["message"]
    assert (issue["line"], issue["column"]) == (3, 5)
    assert payload["sequences_checked"] == 2 and len(payload["deferred"]) == 1
    assert directive.encode() not in result.stdout


def test_nested_insertions_reach_deployment_hooks_without_expanding_expressions(tmp_path):
    result, payload = invoke(
        tmp_path,
        b"""stages:
- ${{ each region in parameters.regions }}:
  - stage: Ship
    jobs:
    - ${{ if parameters.deploy }}:
      - deployment: Release
        strategy:
          runOnce:
            on:
              failure:
                steps:
                - ${{ if parameters.notify }}:
                  - template: notify.yml
                  - bad
""",
    )
    assert result.returncode == 1
    [issue] = payload["issues"]
    assert issue["path"] == (
        "$root.stages[0].insertion[0].jobs[0].insertion[0].strategy.runOnce.on.failure.steps[0].insertion[1]"
    )
    assert len(payload["deferred"]) == 4 and b"parameters" not in result.stdout


@pytest.mark.parametrize(
    "name, checked, entries",
    [
        ("template-conditional-steps.yml", 2, 5),
        ("template-conditional-stages.yml", 4, 6),
        ("template-example.yml", 4, 8),
    ],
)
def test_unexpanded_source_templates_keep_visible_work(tmp_path, name, checked, entries):
    result, payload = invoke(tmp_path, (SOURCE / "examples" / name).read_bytes())
    assert result.returncode == 2 and payload["deferred"] and not payload["issues"]
    assert (payload["sequences_checked"], payload["entries_checked"]) == (checked, entries)


def test_expression_in_a_step_mapping_does_not_turn_input_data_into_steps(tmp_path):
    result, payload = invoke(
        tmp_path,
        b"""steps:
- script: echo ok
  ${{ if parameters.enabled }}:
    env:
      GREETING: hello
- ${{ parameters.field }}: [data]
- ${{ each pair in parameters.pairs }}:
    ${{ pair.key }}: ${{ pair.value }}
""",
    )
    assert result.returncode == 2 and not payload["issues"]
    assert payload["sequences_checked"] == 1 and len(payload["deferred"]) == 3


def test_repeated_insertions_preserve_first_issue_and_terminate(tmp_path):
    result, payload = invoke(
        tmp_path,
        b"""steps: &all
- ${{ if parameters.enabled }}: &branch
  - bare
  - ${{ if parameters.retry }}: *all
- ${{ else }}: *branch
""",
    )
    assert result.returncode == 1 and payload["sequences_checked"] == 2
    [issue] = payload["issues"]
    assert issue["line"] == 3
    assert len([item for item in payload["deferred"] if "alias" in item["message"]]) == 2


def check_manifests(tmp_path, text, *manifests):
    pipeline = tmp_path / "pipeline.yml"
    pipeline.write_text(text, encoding="utf-8")
    args = [sys.executable, "-I", str(PREFLIGHT), str(pipeline), "--json"]
    for index, data in enumerate(manifests):
        path = tmp_path / f"private-manifest-{index}.json"
        path.write_text(json.dumps(data), encoding="utf-8-sig")
        args.extend(("--task-manifest", str(path)))
    result = subprocess.run(args, capture_output=True, timeout=15)
    assert not result.stderr and b"private-" not in result.stdout
    payload = json.loads(result.stdout)
    assert payload["azure_schema_validated"] is False
    return result.returncode, payload


def task_definition(major, *inputs):
    return {"name": "Fixture", "version": {"Major": major}, "inputs": list(inputs)}


def test_task_keys_use_the_selected_major_and_its_aliases(tmp_path):
    old = task_definition(1, {"name": "old"})
    current = task_definition(2, {"name": "new", "aliases": ["legacy"]})
    code, result = check_manifests(
        tmp_path,
        """steps:
- task: Fixture@1
  inputs: {old: ok}
- task: Fixture@2
  inputs: {LEGACY: ok}
- task: fixture@2
  inputs:
    old: private-value
""",
        old,
        current,
    )
    assert code == 1 and result["tasks_checked"] == 3 and not result["deferred"]
    [issue] = result["issues"]
    assert (issue["path"], issue["line"], issue["column"]) == ("$root.steps[2].inputs", 8, 5)


@pytest.mark.parametrize("body", ["unknown: x", "new: x, legacy: y", "new: x, NEW: y", "new: x, new: y"])
def test_unknown_or_ambiguous_input_keys(tmp_path, body):
    task = task_definition(2, {"name": "new", "aliases": ["legacy"]})
    code, result = check_manifests(tmp_path, "steps:\n- task: Fixture@2\n  inputs: {" + body + "}\n", task)
    assert code == 1 and len(result["issues"]) == 1


def test_dynamic_tasks_and_inputs_are_deferred_without_echoing_data(tmp_path):
    task = task_definition(2, {"name": "new"})
    code, result = check_manifests(
        tmp_path,
        """steps:
- task: private-extension@3
- task: Fixture@1
- task: ${{ parameters.task }}
- task: Fixture@2
  inputs: ${{ parameters.inputs }}
- task: Fixture@2
  inputs:
    ${{ if parameters.use }}:
      new: private-value
""",
        task,
    )
    assert code == 2 and len(result["deferred"]) == 5 and not result["issues"]


def test_task_checks_follow_deployment_insertions_and_ignore_script_data(tmp_path):
    code, result = check_manifests(
        tmp_path,
        """jobs:
- deployment: Ship
  strategy:
    runOnce:
      on:
        failure:
          steps:
          - ${{ if parameters.debug }}:
            - task: Fixture@1
              inputs: {private-wrong: private-value}
            - bash: |
                task: Fixture@1
""",
        task_definition(1),
    )
    assert code == 1 and result["tasks_checked"] == 1 and result["deferred"]
    [issue] = result["issues"]
    assert issue["path"].endswith(".on.failure.steps[0].insertion[0].inputs")


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        task_definition(True),
        task_definition(-1),
        task_definition(1, {}),
        task_definition(1, {"name": "a", "aliases": "abc"}),
        task_definition(1, {"name": "a"}, {"name": "A"}),
        task_definition(1, {"name": "a", "aliases": ["B"]}, {"name": "b"}),
    ],
)
def test_bad_definition_is_invalid_input(tmp_path, bad):
    code, result = check_manifests(tmp_path, "steps: []", bad)
    assert code == 3 and result["status"] == "invalid_input" and result["error"]


def test_conflicting_manifests_fail_before_reporting_a_result(tmp_path):
    code, result = check_manifests(tmp_path, "steps: []", task_definition(1), task_definition(1, {"name": "new"}))
    assert code == 3 and result["status"] == "invalid_input"


def test_alias_equal_to_its_own_name_is_allowed(tmp_path):
    task = task_definition(0, {"name": "Build", "aliases": ["build"]})
    code, result = check_manifests(tmp_path, "steps: [{task: Fixture@0, inputs: {Build: now}}]", task)
    assert code == 0 and result["tasks_checked"] == 1 and not result["issues"]


def test_literal_inputs_require_a_mapping(tmp_path):
    code, result = check_manifests(tmp_path, "steps: [{task: Fixture@1, inputs: [value]}]", task_definition(1))
    assert code == 1 and result["issues"][0]["path"] == "$root.steps[0].inputs"


def test_invalid_manifest_omits_contents_and_local_paths(tmp_path):
    path = tmp_path / "private-bad.json"
    path.write_text('{"private-example":', encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-I", str(PREFLIGHT), str(path), "--task-manifest", str(path), "--json"],
        capture_output=True,
        timeout=15,
    )
    assert result.returncode == 3 and not result.stderr and b"private" not in result.stdout
    assert "manifest" in json.loads(result.stdout)["error"]


@pytest.mark.parametrize("platform_name", ["windows", "linux"])
def test_recorded_task_manifests(platform_name):
    result = json.loads((EVIDENCE / f"{platform_name}-inputs.json").read_bytes())
    assert result["platform"].lower() == platform_name
    assert result["sha256"] == {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (PREFLIGHT, OVERLAY / "provenance/original.validate_syntax.py", EVIDENCE / "compare_inputs.py")
    }
    assert (OVERLAY / "requirements.txt").read_text(encoding="utf-8").split()[0] == "pyyaml==" + result["pyyaml"]
    reference = json.loads((ROOT / "artifacts/research/2026-12-21/azure-task-inputs/inputs.json").read_bytes())
    for name in ("PublishCodeCoverageResults@2", "UseNode@1"):
        assert result["manifest_sha256"][name] == reference[name]["sha256"]
    assert result["cases"] == [
        [task, key, 0, index]
        for task, keys in (
            ("PublishCodeCoverageResults@1", ("codeCoverageTool", "publishHtmlReport")),
            ("PublishCodeCoverageResults@2", ("publishHtmlReport", "codeCoverageTool")),
            ("NodeTool@0", ("versionSpec", "version")),
            ("UseNode@1", ("version", "versionSpec")),
        )
        for index, key in enumerate(keys)
    ]
