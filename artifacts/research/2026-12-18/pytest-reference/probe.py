"""Replay a three-case suite under shared omissions and valid disjoint selections."""

import json
import os
import py_compile
import subprocess
import sys
import tempfile
from pathlib import Path


def run_case(checker, modules, scenario, operation):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
        env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        (root / "pytest.ini").write_bytes(b"[pytest]\nmarkers = local\n")
        test = b"def test_%s(): raise AssertionError('body ran')\n"
        (root / "test_suite.py").write_bytes(b"import pytest\n@pytest.mark.local\n" + test % b"one" + test % b"two")
        third = root / "test_other.py"
        third.write_bytes(test % b"extra")
        if scenario == "ignore":
            env["PYTEST_ADDOPTS"] = "--ignore=test_other.py"
        if scenario == "filter":
            env["PYTEST_ADDOPTS"] = "-k 'not extra'"
        if scenario == "skip":
            third.write_bytes(b"import pytest\npytest.skip('optional', allow_module_level=True)\n" + test % b"extra")
        if scenario == "hook":
            (root / "conftest.py").write_bytes(
                b"def pytest_collection_modifyitems(items):\n"
                b"    items[:] = [i for i in items if i.name != 'test_extra']\n"
            )
        if scenario == "stale":
            src = root / "counts.py"
            src.write_bytes(b"COUNT = 0\n")
            os.utime(src, (1700000000, 1700000000))
            py_compile.compile(str(src), doraise=True, invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP)
            src.write_bytes(b"COUNT = 1\n")
            os.utime(src, (1700000000, 1700000000))
            third.write_bytes(b"from counts import COUNT\nif COUNT:\n    " + test % b"extra")
        # A fixed suite has exactly three functions, independently of any selected jobs.
        runner = (
            "import sys,runpy;sys.path.insert(0,sys.argv.pop(1));"
            "sys.argv.pop(0);runpy.run_path(sys.argv[0],run_name='__main__')"
        )

        def call(*args):
            return subprocess.run(
                [sys.executable, "-I", "-B", "-S", "-c", runner, str(modules), str(checker), *args],
                cwd=root,
                env=env,
                capture_output=True,
                timeout=30,
                check=False,
            )

        anchors = (
            ["--require", "test_other.py::test_extra"] if scenario == "ignore" and operation == "reference" else []
        )
        reference = call(operation, *anchors, "all", "--", "-q")
        if reference.returncode:
            if reference.returncode != 2 or (root / "all").exists() or b"collection" not in reference.stderr.lower():
                raise RuntimeError(reference.stderr[-240:])
            return "rejected"
        for output, selector in (("left", "local"), ("right", "not local")):
            run = call("capture", output, "--", "-q", "-m", selector)
            if run.returncode:
                raise RuntimeError(run.stderr[-240:])
        result = call("check", "all", "left", "right")
        if result.returncode:
            raise RuntimeError(result.stdout[-240:])
        return json.loads(result.stdout)["expected"]


if __name__ == "__main__":
    script, deps = [Path(p).resolve(strict=True) for p in sys.argv[1:3]]
    print(
        json.dumps(
            {
                key: run_case(script, deps, key, sys.argv[3])
                for key in ("valid", "filter", "skip", "hook", "stale", "ignore")
            }
        )
    )
