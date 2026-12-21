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


class ShapeScan:
    """Inspect only statically visible stage, job and step sequence entries."""

    def __init__(self) -> None:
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
            "issues": self.issues,
            "deferred": self.deferred,
        }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--json", action="store_true", help="Emit structured JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        text = args.path.read_text(encoding="utf-8-sig")
        result = ShapeScan().scan(yaml.compose(text, Loader=yaml.SafeLoader))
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
    result = {"kind": "azure_pipeline_sequence_shape_preflight", "azure_schema_validated": False, **result}
    if args.json:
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
