"""Inventory declared GitHub workflow triggers, jobs, runtimes, and artifacts offline."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import yaml
from audit_workflow_versions import ROOT, workflow_documents, workflow_steps

RUNTIME_INPUTS = {
    "actions/setup-python": ("python-version", "python-version-file", "cache", "cache-dependency-path"),
    "actions/setup-node": (
        "node-version",
        "node-version-file",
        "cache",
        "cache-dependency-path",
        "package-manager-cache",
    ),
    "actions/setup-go": ("go-version", "go-version-file", "cache", "cache-dependency-path"),
    "actions/setup-dotnet": ("dotnet-version", "global-json-file", "cache", "cache-dependency-path"),
    "astral-sh/setup-uv": (
        "version",
        "version-file",
        "python-version",
        "enable-cache",
        "cache-dependency-glob",
        "activate-environment",
        "venv-path",
    ),
    "pnpm/setup": ("version", "runtime", "install", "cache", "require-lockfile", "dest"),
    "akin-ozer/cc-devops-skills/devops-skills-plugin/skills/github-actions-generator/examples/actions/setup-node-cached": (
        "node-version",
        "package-manager",
        "cache-dependency-path",
    ),
}
ARTIFACT_INPUTS = {
    "actions/upload-artifact": (
        "name",
        "path",
        "retention-days",
        "if-no-files-found",
        "include-hidden-files",
        "overwrite",
    ),
    "actions/download-artifact": ("name", "path", "pattern", "artifact-ids", "merge-multiple", "run-id", "repository"),
}
JOB_FIELDS = (
    "name",
    "runs-on",
    "needs",
    "if",
    "timeout-minutes",
    "strategy",
    "permissions",
    "defaults",
    "outputs",
    "uses",
)


def events(relative: str, workflow: dict[str | bool, Any]) -> dict[str, Any]:
    """Normalize the event declarations of one parsed workflow.

    Parameters
    ----------
    relative : str
        Repository-relative workflow path used in diagnostics.
    workflow : dict[str | bool, Any]
        Parsed workflow mapping. YAML 1.1 may represent the `on` key as True.

    Returns
    -------
    dict[str, Any]
        Event names mapped to their declared configuration. Unconfigured
        events receive an empty dictionary.

    Raises
    ------
    ValueError
        If the event declaration is ambiguous or has an invalid shape.
    """
    # PyYAML represents an unquoted YAML 1.1 `on` key as True.
    if "on" in workflow and True in workflow:
        raise ValueError(f"{relative}: workflow event declaration is ambiguous")
    declaration = workflow.get("on", workflow.get(True))
    if isinstance(declaration, str):
        return {declaration: {}}
    if isinstance(declaration, list) and all(isinstance(item, str) for item in declaration):
        return {name: {} for name in declaration}
    if isinstance(declaration, dict) and all(
        isinstance(name, str)
        and (
            value is None
            or isinstance(value, dict)
            or (name == "schedule" and isinstance(value, list) and all(isinstance(item, dict) for item in value))
        )
        for name, value in declaration.items()
    ):
        return {name: {} if value is None else value for name, value in declaration.items()}
    raise ValueError(f"{relative}: expected workflow event names and configuration")


def action_inputs(relative: str, declaration: dict[str, Any]) -> dict[str, Any]:
    """Read the input mapping for an action or reusable workflow.

    Parameters
    ----------
    relative : str
        Repository-relative workflow path used in diagnostics.
    declaration : dict[str, Any]
        Parsed action step or reusable workflow job.

    Returns
    -------
    dict[str, Any]
        Declared `with` input values, or an empty mapping when absent.

    Raises
    ------
    ValueError
        If the input mapping or its keys have an invalid type.
    """
    inputs = declaration.get("with")
    if inputs is None:
        return {}
    if not isinstance(inputs, dict) or any(not isinstance(key, str) for key in inputs):
        raise ValueError(f"{relative}: action inputs must be a mapping with text keys")
    return inputs


def step_contract(relative: str, step: dict[str, Any]) -> dict[str, Any]:
    """Collect the inspected action, script, and input fields for a step.

    Parameters
    ----------
    relative : str
        Repository-relative workflow path used in diagnostics.
    step : dict[str, Any]
        Parsed workflow step.

    Returns
    -------
    dict[str, Any]
        Declared step fields, the inline command digest, and selected runtime
        or artifact action inputs where present.

    Raises
    ------
    ValueError
        If an inline command, action reference, or input declaration is invalid.
    """
    result: dict[str, Any] = {
        name: step[name] for name in ("name", "id", "if", "shell", "working-directory") if name in step
    }
    if "run" in step:
        script = step["run"]
        if not isinstance(script, str):
            raise ValueError(f"{relative}: inline workflow commands must be text")
        result["run_sha256"] = hashlib.sha256(script.encode()).hexdigest()
    if "uses" in step:
        reference = step["uses"]
        if not isinstance(reference, str):
            raise ValueError(f"{relative}: action reference must be text")
        result["uses"] = reference
        action = reference.split("@", 1)[0].lower()
        inputs = action_inputs(relative, step)
        if action in RUNTIME_INPUTS:
            result["runtime_inputs"] = {key: inputs[key] for key in RUNTIME_INPUTS[action] if key in inputs}
        if action in ARTIFACT_INPUTS:
            result["artifact_inputs"] = {key: inputs[key] for key in ARTIFACT_INPUTS[action] if key in inputs}
    return result


def report(root: Path) -> dict[str, Any]:
    """Inventory the workflow declarations in a repository.

    Parameters
    ----------
    root : Path
        Repository containing the `.github/workflows` directory.

    Returns
    -------
    dict[str, Any]
        Versioned workflows, jobs and ordered steps. Workflow source digests
        use normalized UTF-8 line endings.

    Raises
    ------
    OSError
        If a workflow cannot be read.
    ValueError
        If the checkout has no workflows or an inspected declaration is invalid.
    yaml.YAMLError
        If a workflow cannot be parsed.
    """
    workflows: dict[str, Any] = {}
    for relative, source, workflow in workflow_documents(root):
        jobs = {}
        for identifier, job in workflow["jobs"].items():
            steps = workflow_steps(relative, job)
            record = {field: job[field] for field in JOB_FIELDS if field in job}
            if "uses" in record:
                if not isinstance(record["uses"], str):
                    raise ValueError(f"{relative}: reusable workflow reference must be text")
                record["input_names"] = sorted(action_inputs(relative, job))
            record["steps"] = [step_contract(relative, step) for step in steps]
            jobs[identifier] = record
        workflows[relative] = {
            "sha256": hashlib.sha256(source.encode()).hexdigest(),
            "name": workflow.get("name"),
            "on": events(relative, workflow),
            "permissions": workflow.get("permissions"),
            "concurrency": workflow.get("concurrency"),
            "jobs": jobs,
        }
        if "defaults" in workflow:
            workflows[relative]["defaults"] = workflow["defaults"]
    if not workflows:
        raise ValueError("No GitHub workflow definitions found")
    return {"schema_version": 1, "workflows": workflows}


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser without running the command.

    Returns
    -------
    argparse.ArgumentParser
        A fresh parser for ``report_workflow_contracts.py``.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--workflow", metavar="PATH", help="emit one repository-relative workflow path")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Print the workflow inventory as JSON.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments. None reads the process argument list.

    Returns
    -------
    int
        Zero after printing the inventory or the selected workflow. Validation,
        unknown workflow paths, and read errors return one and write JSON
        diagnostics to standard error.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = report(args.root.resolve())
        if args.workflow is not None:
            workflows = result["workflows"]
            if args.workflow not in workflows:
                raise ValueError(f"Unknown workflow path: {args.workflow}")
            result["workflows"] = {args.workflow: workflows[args.workflow]}
        output = json.dumps(result, indent=2, sort_keys=True)
    except (OSError, ValueError, TypeError, yaml.YAMLError) as exc:
        print(json.dumps({"errors": [str(exc)]}), file=sys.stderr)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
