"""Compare syntax-only and task input checks against local Microsoft task manifests."""

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
PACKAGE = (
    ROOT
    / "included/repaired/skills/by-category/cloud-azure-microsoft-sdks/latest-release-devops/azure-pipelines-sequence-preflight"
)
SOURCE = PACKAGE / "provenance/original.validate_syntax.py"
CANDIDATE = PACKAGE / "preflight.py"
TASKS = (
    ("PublishCodeCoverageResults@1", "codeCoverageTool", "publishHtmlReport"),
    ("PublishCodeCoverageResults@2", "publishHtmlReport", "codeCoverageTool"),
    ("NodeTool@0", "versionSpec", "version"),
    ("UseNode@1", "version", "versionSpec"),
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def observe(script: Path, pipeline: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [sys.executable, "-B", "-I", "-X", "utf8", str(script), str(pipeline), *args],
        cwd=pipeline.parent,
        capture_output=True,
        timeout=15,
        check=False,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tasks", type=Path, help="Tasks directory from the pinned Microsoft checkout")
    root = parser.parse_args().tasks.resolve()
    cases = []
    hashes = {}
    with tempfile.TemporaryDirectory() as directory:
        pipeline = Path(directory) / "example.yml"
        for name, accepted, other in TASKS:
            manifest = root / name.replace("@", "V") / "task.json"
            hashes[name] = digest(manifest)
            for key in (accepted, other):
                pipeline.write_bytes(
                    yaml.safe_dump({"steps": [{"task": name, "inputs": {key: "sample"}}]}, sort_keys=False).encode()
                )
                original = observe(SOURCE, pipeline)
                current = observe(CANDIDATE, pipeline, "--json", "--task-manifest", str(manifest))
                if original.stderr or current.stderr or original.returncode not in (0, 1):
                    raise RuntimeError(f"Unexpected execution error for {name}")
                payload = json.loads(current.stdout)
                if current.returncode != int(key == other) or payload["tasks_checked"] != 1 or payload["deferred"]:
                    raise RuntimeError(f"Unexpected input result for {name}")
                if [item["path"] for item in payload["issues"]] != (["$root.steps[0].inputs"] if key == other else []):
                    raise RuntimeError(f"Unexpected issue location for {name}")
                cases.append([name, key, original.returncode, current.returncode])
    print(
        json.dumps(
            {
                "platform": platform.system(),
                "python": platform.python_version(),
                "pyyaml": yaml.__version__,
                "sha256": {p.name: digest(p) for p in (SOURCE, CANDIDATE, Path(__file__))},
                "manifest_sha256": hashes,
                "columns": ["task", "input", "original_exit", "preflight_exit"],
                "cases": cases,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
