"""Check literal Azure Pipelines sequence-entry shapes without claiming schema validation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import yaml
from yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode

STEP_TYPES = frozenset(
    {
        "task",
        "script",
        "powershell",
        "pwsh",
        "bash",
        "checkout",
        "download",
        "downloadBuild",
        "getPackage",
        "publish",
        "template",
        "reviewApp",
    }
)


DEPLOYMENT_FIELDS = {
    "strategy": {"runOnce": "lifecycle", "rolling": "lifecycle", "canary": "lifecycle"},
    "lifecycle": {
        "preDeploy": "hook",
        "deploy": "hook",
        "routeTraffic": "hook",
        "postRouteTraffic": "hook",
        "on": "outcome",
    },
    "outcome": {"success": "hook", "failure": "hook"},
}


def _expression(value: str) -> bool:
    return value.lstrip().startswith("${{")


def _insertion(item: MappingNode) -> SequenceNode | None:
    """Only a standalone control directive can splice a list into its parent."""
    if len(item.value) != 1:
        return None
    key, value = item.value[0]
    if not isinstance(key, ScalarNode) or not isinstance(value, SequenceNode):
        return None
    text = key.value.strip()
    if not text.startswith("${{") or not text.endswith("}}"):
        return None
    parts = text[3:-2].split(maxsplit=1)
    if parts == ["else"] or (len(parts) == 2 and parts[0] in {"if", "elseif", "each"}):
        return value
    return None


TaskInputs = dict[str, dict[str, str]]


def _identifier(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError
    return value.casefold()


def _task_inputs(paths: list[Path]) -> TaskInputs:
    """Map each task major to its canonical input names and aliases."""
    tasks: TaskInputs = {}
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        name = _identifier(data["name"])
        major = data["version"]["Major"]
        if type(major) is not int or major < 0 or not isinstance(data["inputs"], list):
            raise ValueError
        task = f"{name}@{major}"
        if task in tasks:
            raise ValueError
        names: dict[str, str] = {}
        for field in data["inputs"]:
            canonical = _identifier(field["name"])
            aliases = field.get("aliases", [])
            if canonical in names or not isinstance(aliases, list):
                raise ValueError
            names[canonical] = canonical
            for alias in aliases:
                if names.setdefault(_identifier(alias), canonical) != canonical:
                    raise ValueError
        tasks[task] = names
    return tasks


class ShapeScan:
    """Inspect only statically visible stage, job and step sequence entries."""

    def __init__(self, tasks: TaskInputs | None = None) -> None:
        self.tasks = tasks or {}
        self.tasks_checked = 0
        self.issues: list[dict[str, Any]] = []
        self.deferred: list[dict[str, Any]] = []
        self.sequences_checked = 0
        self.entries_checked = 0
        self.seen: set[tuple[SequenceNode, str]] = set()

    def note(self, target: list[dict[str, Any]], node: Node, path: str, message: str) -> None:
        target.append(
            {"path": path, "line": node.start_mark.line + 1, "column": node.start_mark.column + 1, "message": message}
        )

    def fields(self, node: MappingNode, path: str) -> dict[str, Node]:
        result: dict[str, Node] = {}
        for key, value in node.value:
            if not isinstance(key, ScalarNode):
                self.note(self.deferred, key, path, "A complex mapping key requires Azure validation")
            elif _expression(key.value):
                self.note(self.deferred, key, path, "A template expression requires Azure expansion")
            elif key.value in result:
                self.note(self.deferred, key, path, "A duplicate mapping key requires Azure validation")
            else:
                result[key.value] = value
        return result

    def task_inputs(self, fields: dict[str, Node], path: str) -> None:
        task = fields["task"]
        names = self.tasks.get(task.value.casefold()) if isinstance(task, ScalarNode) else None
        if names is None:
            self.note(self.deferred, task, f"{path}.task", "No matching task manifest for this reference")
            return
        self.tasks_checked += 1
        inputs = fields.get("inputs")
        if inputs is None:
            return
        path = f"{path}.inputs"
        if not isinstance(inputs, MappingNode):
            if isinstance(inputs, ScalarNode) and _expression(inputs.value):
                self.note(self.deferred, inputs, path, "Task inputs require Azure expansion")
            else:
                self.note(self.issues, inputs, path, "Literal task inputs must be a mapping")
            return
        seen: set[str] = set()
        for key, _ in inputs.value:
            if not isinstance(key, ScalarNode) or "${{" in key.value or key.value == "<<":
                self.note(self.deferred, key, path, "An input key requires Azure expansion")
                continue
            canonical = names.get(key.value.casefold())
            if canonical is None:
                self.note(self.issues, key, path, "The selected task manifest does not declare this input")
            elif canonical in seen:
                self.note(self.issues, key, path, "This task input was already supplied by name or alias")
            else:
                seen.add(canonical)

    def deployment(self, node: Node, path: str, level: str = "strategy") -> None:
        """Walk named deployment hooks without evaluating the rollout plan."""
        if not isinstance(node, MappingNode):
            self.note(self.deferred, node, path, "Deployment details require Azure expansion")
            return
        fields = self.fields(node, path)
        if level == "hook":
            if "steps" in fields:
                self.sequence(fields["steps"], "steps", f"{path}.steps")
            else:
                self.note(self.deferred, node, path, "Deployment steps are not statically available")
            return

        branches = DEPLOYMENT_FIELDS[level]
        if not branches.keys() & fields.keys():
            self.note(self.deferred, node, path, "No supported deployment hooks were found")
        for key, child in fields.items():
            if key in branches:
                self.deployment(child, f"{path}.{key}", branches[key])
            elif level != "lifecycle" or key not in {"increments", "maxParallel"}:
                self.note(self.deferred, child, path, "Unrecognized deployment form requires Azure validation")

    def sequence(self, node: Node, kind: str, path: str) -> None:
        if isinstance(node, ScalarNode) and _expression(node.value):
            self.note(self.deferred, node, path, "A template expression requires Azure expansion")
            return
        if not isinstance(node, SequenceNode):
            self.note(self.issues, node, path, f"{kind} must be a sequence in the checked literal form")
            return
        # Aliases share a composed node. Visit once per kind, including cyclic inputs.
        if (node, kind) in self.seen:
            self.note(self.deferred, node, path, "A repeated YAML alias requires Azure validation")
            return
        self.seen.add((node, kind))
        self.sequences_checked += 1
        for index, item in enumerate(node.value):
            child = f"{path}[{index}]"
            if isinstance(item, ScalarNode) and _expression(item.value):
                self.note(self.deferred, item, child, "A template expression requires Azure expansion")
                continue
            if not isinstance(item, MappingNode):
                self.note(self.issues, item, child, f"A literal {kind} entry must be a mapping")
                continue
            self.entries_checked += 1
            deferred_before = len(self.deferred)
            fields = self.fields(item, child)
            if not fields and len(self.deferred) > deferred_before:
                insertion = _insertion(item)
                if insertion is not None:
                    self.sequence(insertion, kind, f"{child}.insertion")
                continue
            if "template" in fields:
                self.note(self.deferred, fields["template"], child, "A template reference requires Azure expansion")
            elif kind == "steps":
                matches = STEP_TYPES.intersection(fields)
                if len(matches) != 1:
                    self.note(self.deferred, item, child, "The step type requires Azure validation")
                elif "task" in fields and self.tasks:
                    self.task_inputs(fields, child)
            elif kind == "jobs":
                if "deployment" in fields and "strategy" in fields:
                    self.deployment(fields["strategy"], f"{child}.strategy")
                elif "deployment" in fields or "job" not in fields:
                    self.note(self.deferred, item, child, "This job form requires Azure validation")
                else:
                    if "strategy" in fields:
                        self.note(self.deferred, fields["strategy"], child, "A job strategy requires Azure expansion")
                    if "steps" in fields:
                        self.sequence(fields["steps"], "steps", f"{child}.steps")
                    else:
                        self.note(self.deferred, item, child, "Job steps are not statically available")
            elif kind == "stages":
                if "stage" not in fields:
                    self.note(self.deferred, item, child, "This stage form requires Azure validation")
                elif "jobs" in fields:
                    self.sequence(fields["jobs"], "jobs", f"{child}.jobs")
                else:
                    self.note(self.deferred, item, child, "Stage jobs are not statically available")

    def scan(self, root: Node | None) -> dict[str, Any]:
        if not isinstance(root, MappingNode):
            return {"status": "invalid_input", "error": "The YAML root must be a mapping"}
        fields = self.fields(root, "$root")
        sections = [kind for kind in ("stages", "jobs", "steps") if kind in fields]
        if "extends" in fields:
            self.note(
                self.deferred, fields["extends"], "$root.extends", "An extended template requires Azure expansion"
            )
        if len(sections) > 1:
            self.note(self.deferred, root, "$root", "Multiple root sequence sections require Azure validation")
        for kind in sections:
            self.sequence(fields[kind], kind, f"$root.{kind}")
        if not sections and not self.deferred:
            self.note(self.deferred, root, "$root", "No supported sequence section was found")
        status = "issues" if self.issues else "indeterminate" if self.deferred else "no_shape_issues"
        return {
            "status": status,
            "sequences_checked": self.sequences_checked,
            "entries_checked": self.entries_checked,
            **({"tasks_checked": self.tasks_checked} if self.tasks else {}),
            "issues": self.issues,
            "deferred": self.deferred,
        }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument(
        "--task-manifest",
        type=Path,
        action="append",
        default=[],
        help="Local task.json to check input names against. Repeat for other tasks or majors.",
    )
    parser.add_argument("--json", action="store_true", help="Emit structured JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        tasks = _task_inputs(args.task_manifest)
    except (OSError, ValueError, RecursionError, KeyError, TypeError):
        return emit(
            {
                "status": "invalid_input",
                "error": "Cannot load task manifests. Check files, names, versions and aliases.",
            },
            args.json,
        )
    try:
        text = args.path.read_text(encoding="utf-8-sig")
        result = ShapeScan(tasks).scan(yaml.compose(text, Loader=yaml.SafeLoader))
    except OSError:
        result = {"status": "invalid_input", "error": "Cannot read the pipeline file"}
    except UnicodeError:
        result = {"status": "invalid_input", "error": "The pipeline file must be UTF-8"}
    except RecursionError:
        result = {"status": "invalid_input", "error": "YAML nesting exceeds the parser limit"}
    except yaml.YAMLError as exc:
        result = {"status": "invalid_input", "error": "Cannot parse the YAML document"}
        mark = getattr(exc, "problem_mark", None)
        if mark is not None:
            result.update(line=mark.line + 1, column=mark.column + 1)
    return emit(result, args.json)


def emit(result: dict[str, Any], as_json: bool) -> int:
    result = {"kind": "azure_pipeline_sequence_shape_preflight", "azure_schema_validated": False, **result}
    if as_json:
        print(json.dumps(result, ensure_ascii=True, sort_keys=True))
    else:
        print(f"Sequence-shape preflight: {result['status']}. This is not Azure schema validation.")
        if "error" in result:
            location = f" at {result['line']}:{result['column']}" if "line" in result else ""
            print(f"{result['error']}{location}")
        for issue in result.get("issues", []) + result.get("deferred", []):
            print(f"{issue['path']}:{issue['line']}:{issue['column']}: {issue['message']}")
    return {"no_shape_issues": 0, "issues": 1, "indeterminate": 2, "invalid_input": 3}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
