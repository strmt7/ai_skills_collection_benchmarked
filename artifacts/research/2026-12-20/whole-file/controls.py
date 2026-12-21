"""Compare the two selection modes with independent neighboring cases."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    script = Path("included/improved/skills/pytest-required-cases/scripts/require_cases.py").resolve(strict=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    outcomes = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
        for name, body in {
            "clean": "assert 3 + 4 == 7",
            "failure": "assert 3 + 4 == 6",
            "skip": "pytest.skip('unavailable')",
            "xfail": "pytest.xfail('pending')",
            "filtered": "assert True",
            "setup": "assert True",
            "teardown": "assert True",
        }.items():
            setup = "raise ValueError('setup')" if name == "setup" else "pass"
            teardown = "raise ValueError('teardown')" if name == "teardown" else "pass"
            (root / "test_calc.py").write_text(
                f"""import pytest

@pytest.fixture
def resource():
    {setup}
    yield
    {teardown}

def test_primary():
    assert 5 - 2 == 3

def test_neighbor(resource):
    {body}
""",
                encoding="utf-8",
            )
            options = ["-k", "primary"] if name == "filtered" else []
            codes = []
            for flags in ([], ["--whole-file"]):
                result = subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        "-B",
                        script,
                        *flags,
                        "test_calc.py::test_primary",
                        "--",
                        "-q",
                        "-p",
                        "no:cacheprovider",
                        *options,
                    ],
                    cwd=root,
                    env=env,
                    capture_output=True,
                    timeout=30,
                )
                expected = 1 if flags and name != "clean" else 0
                if (
                    result.returncode != expected
                    or (b"2 passed" if flags and name in {"teardown", "clean"} else b"1 passed") not in result.stdout
                ):
                    raise RuntimeError((name, flags, result.returncode, result.stdout, result.stderr))
                codes.append(result.returncode)
            outcomes[name] = codes
    print(json.dumps(outcomes), file=sys.stderr)


if __name__ == "__main__":
    main()
