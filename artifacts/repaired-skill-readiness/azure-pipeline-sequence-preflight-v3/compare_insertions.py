"""Compare visible Azure Pipelines insertions without running any pipeline steps."""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[3]
PACKAGE = (
    ROOT
    / "included/repaired/skills/by-category/cloud-azure-microsoft-sdks/latest-release-devops/azure-pipelines-sequence-preflight"
)
SOURCE = PACKAGE / "provenance/original.validate_syntax.py"
CANDIDATE = PACKAGE / "preflight.py"


def document(kind: str, branch: str, bare: bool) -> bytes:
    def entry(name: str) -> dict[str, Any]:
        steps = [{"bash": "echo check"}]
        job = {"job": name, "steps": steps}
        if kind == "steps":
            return steps[0]
        if kind == "jobs":
            return job
        return {"stage": name, "jobs": [job]}

    first = "${{ if eq(parameters.mode, 'first') }}"
    expressions = {
        "if": first,
        "elseif": "${{ elseif eq(parameters.mode, 'second') }}",
        "else": "${{ else }}",
        "each": "${{ each item in parameters.items }}",
    }
    parameters = [
        {"name": "mode", "type": "string", "default": "second"},
        {"name": "items", "type": "object", "default": ["one"]},
    ]
    items: list[dict[str, list[str | dict[str, Any]]]] = (
        [{first: [entry("First")]}] if branch in ("elseif", "else") else []
    )
    items.append({expressions[branch]: ["bare" if bare else entry("Selected")]})
    return yaml.safe_dump({"parameters": parameters, kind: items}, sort_keys=False).encode()


def observe(script: Path, path: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-I", "-B", "-X", "utf8", str(script), str(path), *args],
        cwd=path.parent,
        capture_output=True,
        timeout=15,
        check=False,
    )


def main() -> int:
    cases = []
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "pipeline.yml"
        for kind in ("steps", "jobs", "stages"):
            for branch in ("if", "elseif", "else", "each"):
                for bare in (False, True):
                    path.write_bytes(document(kind, branch, bare))
                    original = observe(SOURCE, path)
                    current = observe(CANDIDATE, path, "--json")
                    result = json.loads(current.stdout)
                    if original.returncode not in (0, 1) or original.stderr:
                        raise RuntimeError(f"Unexpected source exit for {kind} {branch}")
                    index = int(branch in ("elseif", "else"))
                    expected = [f"$root.{kind}[{index}].insertion[0]"] if bare else []
                    if current.returncode != (1 if bare else 2) or current.stderr or not result["deferred"]:
                        raise RuntimeError(f"Unexpected preflight result for {kind} {branch}")
                    if [item["path"] for item in result["issues"]] != expected:
                        raise RuntimeError(f"Unexpected issue location for {kind} {branch}")
                    cases.append([kind, branch, bare, original.returncode, current.returncode])
    report = {
        "platform": platform.system(),
        "python": platform.python_version(),
        "pyyaml": yaml.__version__,
        "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (SOURCE, CANDIDATE, Path(__file__))},
        "columns": ["kind", "branch", "bare_entry", "original_exit", "preflight_exit"],
        "cases": cases,
    }
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
