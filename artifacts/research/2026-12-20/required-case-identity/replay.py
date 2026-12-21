"""Exercise a required test with fixed input and independent execution controls."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def main(checker):
    env = {key: value for key, value in os.environ.items() if not key.startswith("PYTEST_")}
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        source = root / "test_orders.py"
        source.write_bytes(
            b"from orders import read\n"
            b"def checked():\n    value = read()\n    assert value is not None\n    return value\n"
            b"def test_total():\n    assert checked() == 0\n"
        )
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        node = "test_orders.py::test_total"
        (root / "pytest.ini").write_bytes(b"[pytest]\n")

        def run(value, plugin=""):
            (root / "orders.py").write_text(f"def read(): return {value}\n", encoding="utf-8")
            (root / "conftest.py").write_text(plugin, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-I", "-B", str(checker), "--witness", node, "--", "-q", "-p", "no:cacheprovider"],
                cwd=root,
                env=env,
                capture_output=True,
                timeout=30,
                text=True,
            )
            assert result.returncode in (0, 1), result.stderr
            assert hashlib.sha256(source.read_bytes()).hexdigest() == digest
            lines = [line for line in result.stderr.splitlines() if line.startswith("Witness ")]
            assert len(lines) <= 1
            if lines:
                prefix = f"Witness {node} sha256={digest} "
                assert lines[0].startswith(prefix)
                return result.returncode, lines[0][len(prefix) :]
            return result.returncode, None

        assert run(0) == (0, "passed")
        assert run(1) == (1, "assertion line=7")
        helper = run(None)
        assert helper in ((1, "assertion line=4"), (1, None))
        controls = [
            "def pytest_collection_modifyitems(items): items[0].obj = lambda: None",
            "def pytest_runtest_call(item): item.obj = lambda: None",
            "import pytest\ndef pytest_collection_modifyitems(items):\n"
            "    old, = items\n    items[0] = pytest.Function.from_parent(old.parent, name=old.name, callobj=lambda: None)",
            "import pytest\ndef pytest_runtest_protocol(item):\n"
            "    for stage in ('setup','call','teardown'):\n"
            "        event = pytest.TestReport(item.nodeid,item.location,{},'passed',None,stage)\n"
            "        item.ihook.pytest_runtest_logreport(report=event)\n    return True",
        ]
        outcomes = [run(1, plugin + "\n") for plugin in controls]
        assert all(row in ((0, "passed"), (1, None)) for row in outcomes)
        assert run(0) == (0, "passed")
        print(
            json.dumps(
                dict(
                    test_sha256=digest,
                    helper_misattributed=helper[1] is not None,
                    false_passes=outcomes.count((0, "passed")),
                    controls=len(controls),
                    direct_failure_line=7,
                    restored=True,
                )
            )
        )


if __name__ == "__main__":
    path = (
        sys.argv[1] if len(sys.argv) > 1 else "included/improved/skills/pytest-required-cases/scripts/require_cases.py"
    )
    main(Path(path).resolve())
