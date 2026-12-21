"""Verify that the SDK replay launcher requires real, successful unittest execution."""

import subprocess
import sys
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def test_messaging_lock_includes_every_direct_pin() -> None:
    pins = (FIXTURES / "messaging.in").read_text(encoding="utf-8").splitlines()
    locked = (FIXTURES / "messaging.lock").read_text(encoding="utf-8").splitlines()
    assert pins and all("==" in pin and locked.count(pin + " \\") == 1 for pin in pins)


@pytest.mark.parametrize(
    ("method", "count", "success"),
    [
        ("def test_delivery(self): pass", 1, True),
        ("def test_delivery(self): pass", 2, False),
        ("def test_delivery(self): self.fail()", 1, False),
        ("def test_delivery(self): self.skipTest('unsupported')", 1, False),
        ("@unittest.expectedFailure\n    def test_delivery(self): self.fail()", 1, False),
        ("pass", 0, False),
    ],
)
def test_offline_suite_requires_all_checks(tmp_path: Path, method: str, count: int, success: bool) -> None:
    script = tmp_path / "offline.py"
    script.write_text(
        f"import unittest\nclass Checks(unittest.TestCase):\n    {method}\n",
        encoding="utf-8",
    )
    run = subprocess.run(
        [sys.executable, "-I", "-B", FIXTURES / "run_offline_checks.py", script, str(count)],
        capture_output=True,
        timeout=20,
        check=False,
    )
    assert run.returncode == int(not success), run.stderr
