"""Check maintained examples against a reviewed subset of Microsoft task manifests."""

import json
import re
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "included/improved/skills/azure-pipelines-generator"
REFERENCE = ROOT / "artifacts/research/2026-12-21/azure-task-inputs/inputs.json"


def steps(node: object) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        if "task" in node:
            yield node
        for child in node.values():
            yield from steps(child)
    elif isinstance(node, list):
        for child in node:
            yield from steps(child)


def examples(package: Path) -> Iterator[tuple[str, dict[str, Any]]]:
    for path in sorted(package.rglob("*")):
        relative = path.relative_to(package)
        if "provenance" in relative.parts or path.suffix not in {".md", ".yml", ".yaml"}:
            continue
        text = path.read_text("utf-8")
        blocks = (
            re.findall(r"^ *```ya?ml[ \t]*\n(.*?)^ *```", text, re.MULTILINE | re.DOTALL)
            if path.suffix == ".md"
            else [text]
        )
        for block in blocks:
            for document in yaml.safe_load_all(block):
                for step in steps(document):
                    yield relative.as_posix(), step


def test_task_inputs() -> None:
    tasks = json.loads(REFERENCE.read_bytes())
    used = set()
    external: Counter[tuple[str, str]] = Counter()
    for path, step in examples(PACKAGE):
        name = step["task"]
        if name not in tasks:
            external[path, name] += 1
            continue
        used.add(name)
        allowed = {key.casefold() for key in tasks[name]["inputs"]}
        for key in step.get("inputs", {}):
            assert key.casefold() in allowed, (path, name, key)
    assert used == tasks.keys()
    assert external == {
        ("docs/tasks-reference.md", name): 1
        for name in (
            "TaskName@MajorVersion",
            "TaskName@2",
            "TaskName@2.3.1",
            "SonarCloudPrepare@1",
            "SonarCloudAnalyze@1",
            "SonarCloudPublish@1",
            "WhiteSource@21",
        )
    } | {("docs/yaml-schema.md", "TaskName@version"): 1}


def test_python_selector_and_deployment_target() -> None:
    tasks = list(examples(PACKAGE))
    python = [
        step["inputs"]
        for path, step in tasks
        if path == "docs/tasks-reference.md" and step["task"] == "UsePythonVersion@0"
    ]
    assert python and all(item.get("versionSpec") for item in python)
    deployments = [step for path, step in tasks if path == "examples/kubernetes-deploy.yml"]
    assert all(not step.get("continueOnError") for step in deployments)
    (manifest,) = (step["inputs"] for step in deployments if step["task"] == "KubernetesManifest@1")
    assert manifest["connectionType"] == "kubernetesServiceConnection"
    assert manifest["kubernetesServiceConnection"] == "$(kubernetesServiceConnection)"
    assert manifest["namespace"] == "$(namespace)"
