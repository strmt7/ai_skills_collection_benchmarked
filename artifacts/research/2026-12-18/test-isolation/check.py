"""Replay the pytest isolation study without loading the checkout's plugins."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from defusedxml.ElementTree import fromstring

PROGRAM = """def reserve(stock, amount):
    if amount > stock["limit"] - sum(stock["holds"]):
        return False
    stock["holds"].append(amount)
    return True
"""
FAULT = PROGRAM.replace("        return False", '        stock["holds"].append(amount)\n        return False')
RESERVE = "test_inventory[reserve-stock]"
INSPECT = "test_inventory[inspect-stock]"
REJECT = "test_rejection"


def run(mode, program, cases, failures):
    suite = Path(__file__).with_name("cases.py").read_bytes()
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        (root / "test_stock.py").write_bytes(suite)
        (root / "stock.py").write_bytes(program.encode())
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-m",
                "pytest",
                "-q",
                "-c",
                os.devnull,
                "--rootdir=.",
                "--confcutdir=.",
                "-p",
                "no:cacheprovider",
                "--junitxml=result.xml",
                *(f"test_stock.py::{case}" for case in cases),
            ],
            cwd=root,
            env=dict(
                os.environ, STOCK_SETUP=mode, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTEST_ADDOPTS="", PYTEST_PLUGINS=""
            ),
            capture_output=True,
            timeout=30,
        )
        if result.returncode != int(bool(failures)):
            raise ValueError((result.stdout + result.stderr)[-1000:])
        report = fromstring((root / "result.xml").read_bytes())
        rows = report.findall(".//testcase")
        if [row.get("name") for row in rows] != cases or report.findall(".//error") or report.findall(".//skipped"):
            raise ValueError("Unexpected case order or incomplete execution")
        failed = [row.get("name") for row in rows if row.find("failure") is not None]
        expected = {INSPECT: "initial holds [1, 2]", REJECT: "changed holds (1,) to (1, 4)"}
        messages = [node.get("message", "").partition("\n")[0] for node in report.iter("failure")]
        if failed != failures or messages != ["AssertionError: " + expected[name] for name in failures]:
            raise ValueError("Failure did not reach the intended assertion")
        return {
            "setup": mode,
            "program": hashlib.sha256(program.encode()).hexdigest(),
            "cases": cases,
            "failed": failed,
        }


def main():
    runs = []
    for mode in ("shared", "shallow", "fresh"):
        runs.append(run(mode, PROGRAM, [INSPECT], []))
        runs.append(run(mode, PROGRAM, [INSPECT, RESERVE], []))
        runs.append(run(mode, PROGRAM, [RESERVE, INSPECT], [] if mode == "fresh" else [INSPECT]))
    for mode in ("shallow", "snapshot"):
        runs.append(run(mode, PROGRAM, [REJECT], []))
        runs.append(run(mode, FAULT, [REJECT], [REJECT] if mode == "snapshot" else []))
    print(json.dumps({"pytest": pytest.__version__, "runs": runs}, indent=2))


if __name__ == "__main__":
    main()
