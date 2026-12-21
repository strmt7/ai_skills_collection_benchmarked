"""Replay the source syntax component and local preflight on deployment hook fixtures."""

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


def observe(path: Path, script: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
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
        for strategy in ("runOnce", "rolling", "canary"):
            for hook in ("preDeploy", "deploy", "routeTraffic", "postRouteTraffic", "on.success", "on.failure"):
                for malformed in (False, True):
                    entry = "echo check" if malformed else {"bash": "echo check"}
                    lifecycle: dict[str, Any] = {"deploy": {"steps": [{"bash": "echo deploy"}]}}
                    if strategy == "canary":
                        lifecycle["increments"] = [10, 25]
                    if strategy == "rolling":
                        lifecycle["maxParallel"] = "1"
                    group = lifecycle
                    if hook.startswith("on."):
                        group = lifecycle["on"] = {}
                    group[hook.split(".")[-1]] = {"steps": [entry]}
                    job = {"deployment": "Ship", "environment": "staging", "strategy": {strategy: lifecycle}}
                    path.write_bytes(yaml.safe_dump({"jobs": [job]}, sort_keys=False).encode())
                    original = observe(path, SOURCE)
                    current = observe(path, CANDIDATE, "--json")
                    payload = json.loads(current.stdout)
                    expected = f"$root.jobs[0].strategy.{strategy}.{hook}.steps[0]"
                    if original.returncode not in (0, 1) or b"Traceback" in original.stderr:
                        raise RuntimeError("Source did not return a validation result")
                    if current.returncode != int(malformed) or current.stderr or payload["deferred"]:
                        raise RuntimeError(f"Unexpected preflight result for {expected}")
                    if [item["path"] for item in payload["issues"]] != ([expected] if malformed else []):
                        raise RuntimeError(f"Unexpected diagnostic location for {expected}")
                    cases.append([strategy, hook, malformed, original.returncode, current.returncode])
    report = {
        "platform": platform.system(),
        "python": platform.python_version(),
        "pyyaml": yaml.__version__,
        "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (SOURCE, CANDIDATE, Path(__file__))},
        "columns": ["strategy", "hook", "bare_command", "original_exit", "preflight_exit"],
        "cases": cases,
    }
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
