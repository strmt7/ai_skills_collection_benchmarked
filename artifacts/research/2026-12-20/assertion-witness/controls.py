"""Exercise a durable write through a real SQLite connection and an independent reader."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    guard = Path("included/improved/skills/pytest-required-cases/scripts/require_cases.py").resolve(strict=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    product = """import sqlite3

def reserve(path):
    db = sqlite3.connect(path)
    try:
        db.execute("CREATE TABLE slots (number INTEGER)")
        db.execute("INSERT INTO slots VALUES (42)")
        db.commit()
        return 42
    finally:
        db.close()
"""
    test = """from contextlib import closing
import sqlite3
from store import reserve

def test_save(tmp_path):
    path = tmp_path / "slots.db"
    number = reserve(path)
    assert number == 42
    with closing(sqlite3.connect(path)) as reader:
        assert reader.execute("SELECT number FROM slots").fetchall() == [(42,)]
"""
    node = "test_store.py::test_save"
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "pytest.ini").write_bytes(b"[pytest]\n")
        for version, source in (("original", test), ("weakened", test.partition("    with closing")[0])):
            (root / "test_store.py").write_bytes(source.encode())
            digest = hashlib.sha256(source.encode()).hexdigest()
            row = {}
            for defect, body in {
                "reference": product,
                "missing_commit": product.replace("db.commit()", "pass"),
                "wrong_return": product.replace("return 42", "return 41"),
                "unrelated": product.replace("return 42", "assert False"),
            }.items():
                (root / "store.py").write_bytes(body.encode())
                proc = subprocess.run(
                    [sys.executable, "-I", "-B", guard, "--witness", node, "--", "-q", "-p", "no:cacheprovider"],
                    env=env,
                    cwd=root,
                    timeout=30,
                    text=True,
                    capture_output=True,
                )
                lines = [line for line in proc.stderr.splitlines() if line.startswith("Witness ")]
                expected = {
                    "reference": "passed",
                    "missing_commit": "assertion line=10" if version == "original" else "passed",
                    "wrong_return": "assertion line=8",
                    "unrelated": None,
                }[defect]
                if proc.returncode != int(expected != "passed") or lines != (
                    [f"Witness {node} sha256={digest} {expected}"] if expected else []
                ):
                    raise RuntimeError((version, defect, proc.stdout, proc.stderr))
                row[defect] = lines[0].split(digest + " ", 1)[1] if lines else None
            results[version] = row
    print(json.dumps(results), file=sys.stderr)


if __name__ == "__main__":
    main()
