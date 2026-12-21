"""Reproduce the two pytest controls from the collection checkout."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

SKILLS = Path("included/improved/skills").resolve()
REQUIRED = SKILLS / "pytest-required-cases/scripts/require_cases.py"
PARTITION = SKILLS / "pytest-split-coverage/scripts/partition.py"
NODE = "test_orders.py::test_order"

# Public contract: querying one existing order returns exactly one total, including zero.
PROGRAMS = {"one": "[0]", "missing": "[]", "duplicate": "[0, 0]"}
CHECKS = {
    "loop": "for total in totals:\n        assert total == 0",
    "nonempty": "assert totals and all(total == 0 for total in totals)",
    "exact": "assert totals == [0]",
}


def run(folder: Path, tool: Path, *args: str, expected: int) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    result = subprocess.run(
        [sys.executable, "-I", "-B", str(tool), *args],
        cwd=folder,
        env=env,
        capture_output=True,
        timeout=30,
        text=True,
    )
    if result.returncode != expected:
        raise ValueError(f"{args}: unexpected exit {result.returncode}\n{result.stdout}\n{result.stderr}")
    return result.stdout


def exercise(root: Path) -> dict[str, object]:
    cases = {}
    captures = {}
    for label, check in CHECKS.items():
        folder = root / label
        folder.mkdir()
        (folder / "pytest.ini").write_bytes(b"[pytest]\n")
        source = (
            f"from orders import lookup\n\ndef test_order():\n    totals = lookup('existing')\n    {check}\n".encode()
        )
        (folder / "test_orders.py").write_bytes(source)
        outcomes = {}
        for variant, value in PROGRAMS.items():
            (folder / "orders.py").write_bytes(f"def lookup(order_id): return {value}\n".encode())
            rejects = (label == "exact" and variant != "one") or (label == "nonempty" and variant == "missing")
            output = run(folder, REQUIRED, NODE, "--", "-q", "--tb=short", "--assert=plain", expected=int(rejects))
            if rejects and ("AssertionError" not in output or "test_orders.py:" not in output):
                raise ValueError("Expected the test assertion to fail")
            outcomes[variant] = "failed assertion" if rejects else "passed"
        cases[label] = {"test_sha256": hashlib.sha256(source).hexdigest(), "outcomes": outcomes}
        if label == "nonempty":
            continue
        action = "reference" if label == "exact" else "capture"
        for mode, flags in [("ids", []), ("sources", ["--with-sources"])]:
            run(folder, PARTITION, action, *flags, str(root / f"{label}-{mode}"), "--", "-q", expected=0)
    for mode in ("ids", "sources"):
        report = json.loads(
            run(root, PARTITION, "check", f"exact-{mode}", f"loop-{mode}", expected=int(mode == "sources"))
        )
        if report["ok"] != (mode == "ids") or report.get("changed_sources", []) != (
            [NODE] if mode == "sources" else []
        ):
            raise ValueError("Unexpected comparison of different test files with the same node ID")
        captures[mode] = report
    return {"pytest": pytest.__version__, "python": sys.version.split()[0], "cases": cases, "comparisons": captures}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps(exercise(Path(work)), indent=2))
