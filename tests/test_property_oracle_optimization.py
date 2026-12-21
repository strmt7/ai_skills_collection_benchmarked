"""Verify standalone oracle controls under normal and optimized Python."""

from __future__ import annotations

import doctest
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

GUIDE = Path(__file__).resolve().parents[1] / "included/improved/skills/property-testing-current/references/controls.md"


def test_published_fault_comparison_runs_as_written() -> None:
    result = doctest.testfile(str(GUIDE), module_relative=False, encoding="utf-8")
    assert result.attempted > 0
    assert result.failed == 0


def test_published_properties_run_as_standalone_tests(tmp_path: Path) -> None:
    examples = re.findall(r"^```python\n(.*?)^```$", GUIDE.read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL)
    names = ("test_left_boundary", "test_bounded_queue")
    targets = []
    for name, source in zip(names, examples, strict=True):
        path = tmp_path / f"{name}.py"
        path.write_text(source, encoding="utf-8")
        targets.append(f"{path.name}::{name}")
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-m", "pytest", "-p", "no:cacheprovider", "-q", "--tb=short", *targets],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert re.search(r"\b2 passed\b", result.stdout), result.stdout


SCRIPT = Path(__file__).resolve().parents[1] / "benchmarks/dependency-regressions/property_oracle_controls.py"
PROBE = """
import importlib.util, json, operator, pathlib, sys, types
spec = importlib.util.spec_from_file_location('property_controls', pathlib.Path(sys.argv[1]))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
if sys.argv[2] == 'broken':
    module.operator = types.SimpleNamespace(add=lambda a, b: 999, sub=operator.sub)
rows = module.controls()
print(json.dumps({'optimize': not __debug__, 'first': rows[0], 'all_passed': all(row['passed'] for row in rows)}))
"""


@pytest.mark.parametrize("optimized", [False, True])
@pytest.mark.parametrize("broken", [False, True])
def test_oracle_controls_detect_broken_reference_in_both_execution_modes(optimized: bool, broken: bool) -> None:
    """A broken reference must never pass simply because Python uses -O."""
    command = [
        sys.executable,
        "-I",
        "-B",
        *(["-O"] if optimized else []),
        "-c",
        PROBE,
        str(SCRIPT),
        "broken" if broken else "clean",
    ]
    process = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=60, check=False)
    assert process.returncode == 0, process.stderr
    result = json.loads(process.stdout)
    assert result["optimize"] is optimized
    assert result["first"]["control"] == "independent_simple_expression_is_not_a_tautology"
    assert result["first"]["passed"] is not broken
    assert result["all_passed"] is not broken
    if broken:
        assert "reference addition disagrees" in result["first"]["error"]
