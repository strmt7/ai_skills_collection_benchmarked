"""Run one complete Python module with the installed publisher evaluator inside the offline container."""

from __future__ import annotations

import ast
import json
import os
import sys
import zipfile
from importlib import import_module
from pathlib import Path
from typing import Any


def evaluate(root: Path) -> dict[str, Any]:
    """Keep the original tests and uncalibrated submission together. Emit no task data or traceback."""
    target = Path("/tmp/bench-library")
    target.mkdir()
    for path in sorted(root.glob("*.whl")):
        with zipfile.ZipFile(path) as wheel:
            wheel.extractall(target)
    sys.path.insert(0, str(target))
    native = import_module("bigcodebench.eval")
    task = json.loads((root / "test.json").read_bytes())
    suite = ast.parse(task["test"])
    (case,) = (node for node in suite.body if isinstance(node, ast.ClassDef) and node.name == "TestCases")
    tests = [node.name for node in case.body if isinstance(node, ast.FunctionDef) and node.name.startswith("test")]
    if not tests or len(set(tests)) != len(tests):
        raise ValueError("Invalid publisher case inventory")
    solution = (root / "module.py").read_bytes().decode("utf-8")
    status, issues = native.untrusted_check(solution, task["test"], task["entry_point"], 30 * 1024, 30 * 1024, 10)
    if status not in (native.PASS, native.FAIL, native.TIMEOUT) or (status == native.PASS and issues):
        raise ValueError("Invalid native verdict")
    return {"task_id": task["task_id"], "status": status, "declared_tests": len(tests), "reported_issues": len(issues)}


if __name__ == "__main__":
    if sys.platform != "linux" or os.getuid() != 65534 or Path(__file__) != Path("/tmp/benchmark-inputs/worker.py"):
        raise SystemExit("Use the disposable offline test environment")
    # Publisher subprocesses can write diagnostics before their own output capture starts.
    # Preserve them on stderr and reserve the original stdout for the controller record.
    with os.fdopen(os.dup(1), "w", encoding="utf-8") as channel:
        os.dup2(2, 1)
        print(json.dumps(evaluate(Path(__file__).parent)), file=channel)
