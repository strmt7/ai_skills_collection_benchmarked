"""Reproduce timestamp collisions with and without pytest's assertion rewriter."""

import hashlib
import json
import os
import py_compile
import subprocess
import sys
import tempfile
from pathlib import Path


def trial(guard, deps, kind, rewrite, repaired):
    with tempfile.TemporaryDirectory() as name:
        root = Path(name)
        (root / "pytest.ini").write_bytes(b"[pytest]\n")
        product, test = root / "orders.py", root / "test_orders.py"
        product.write_bytes(b"def total(): return 7\n")
        test.write_bytes(b"from orders import total\n\ndef test_total():\n    assert total() == 7\n")
        source = product if kind == "product" else test
        before = source.read_bytes()
        stamp = 1700000000
        os.utime(source, (stamp, stamp))
        py_compile.compile(str(source), doraise=True, invalidation_mode=py_compile.PycInvalidationMode.TIMESTAMP)
        if not repaired:
            source.write_bytes(before.replace(b"7", b"8"))
            os.utime(source, (stamp, stamp))
        paths = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
        run = (
            "import sys,runpy;sys.path.insert(0,sys.argv.pop(1));"
            "sys.argv.pop(0);runpy.run_path(sys.argv[0],run_name='__main__')"
        )
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
        env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-S",
                "-c",
                run,
                str(deps),
                str(guard),
                "test_orders.py::test_total",
                "--",
                "-q",
                "-p",
                "no:cacheprovider",
                "--assert=" + rewrite,
            ],
            env=env,
            cwd=root,
            capture_output=True,
            timeout=30,
            check=False,
        )
        if paths != {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}:
            raise RuntimeError("The test source or cache changed")
        if result.returncode == 0 and b"1 passed" in result.stdout:
            return "passed"
        if result.returncode == 1 and b"AssertionError" in result.stdout and b"call=failed" in result.stderr:
            return "failed assertion"
        raise RuntimeError((result.returncode, result.stdout[-300:], result.stderr[-300:]))


if __name__ == "__main__":
    script, modules = [Path(p).resolve(strict=True) for p in sys.argv[1:]]
    results = {
        f"{part}-{mode}-{state}": trial(script, modules, part, mode, state == "valid")
        for part in ("product", "test")
        for mode in ("plain", "rewrite")
        for state in ("changed", "valid")
    }
    print(
        json.dumps(
            dict(python=sys.version.split()[0], runner=hashlib.sha256(script.read_bytes()).hexdigest(), results=results)
        )
    )
