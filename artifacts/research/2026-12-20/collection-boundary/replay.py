"""Exercise the split-suite checker with real pytest hooks in fresh processes."""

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
        test = root / "test_jobs.py"
        test.write_bytes(b"def test_left(): assert False\ndef test_right(): assert False\n")
        digest = hashlib.sha256(test.read_bytes()).hexdigest()
        expected = [[f"test_jobs.py::test_{name}", digest] for name in ("left", "right")]
        plugin = root / "conftest.py"
        (root / "pytest.ini").write_bytes(b"[pytest]\n")

        def run(action, output, *args):
            return subprocess.run(
                [sys.executable, "-I", "-B", str(checker), action, "--with-sources", output, "--", *args],
                cwd=root,
                env=env,
                capture_output=True,
                timeout=30,
            )

        early = incorrect = 0
        for action in ("reference", "capture"):
            for hook in ("pytest_collection_modifyitems", "pytest_collection_finish"):
                plugin.write_text(
                    f"import pytest\ndef {hook}(session): pytest.exit('early', returncode=0)\n", encoding="utf-8"
                )
                output = f"{action}-{hook}"
                result = run(action, output)
                if result.returncode == 0:
                    assert json.loads((root / output).read_bytes()) == expected
                    early += 1
                else:
                    assert (
                        result.returncode == 2
                        and b"Incomplete collection" in result.stderr
                        and not (root / output).exists()
                    )

        plugin.write_text(
            "import pytest\n@pytest.hookimpl(tryfirst=True)\ndef pytest_sessionfinish(session): session.items.pop()\n",
            encoding="utf-8",
        )
        for action in ("reference", "capture"):
            result = run(action, action)
            if result.returncode != 0:
                assert result.returncode == 2 and b"Reference collection changed" in result.stderr
                incorrect += 1
            else:
                incorrect += json.loads((root / action).read_bytes()) != expected

        plugin.unlink()
        for action, output, args, wanted in (
            ("reference", "full", [], expected),
            ("capture", "left", ["-k", "left"], expected[:1]),
            ("capture", "right", ["-k", "right"], expected[1:]),
        ):
            assert run(action, output, *args).returncode == 0
            assert json.loads((root / output).read_bytes()) == wanted
        data = subprocess.check_output(
            [sys.executable, "-I", "-B", str(checker), "check", "full", "left", "right"], cwd=root, env=env, timeout=30
        )
        report = json.loads(data)
        assert report["ok"] and report["selected"] == report["expected"] == 2
    print(json.dumps(dict(interrupted_inventories=early, cleanup_discrepancies=incorrect, partition_cases=2)))


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "included/improved/skills/pytest-split-coverage/scripts/partition.py"
    main(Path(path).resolve())
