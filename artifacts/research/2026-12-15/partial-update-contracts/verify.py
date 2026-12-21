"""Replay the installed contracts and check that each counterexample fails for its stated reason."""

import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(root: Path, script: str, expected: str = "") -> str:
    """Run an isolated check with a fresh interpreter and an explicit time limit."""
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-W", "error", HERE / script, "-v"],
        env={**os.environ, "EXAMPLE_ROOT": str(root)},
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    log = result.stderr
    if script == "check_contracts.py" and "Ran 9 tests" not in log:
        raise RuntimeError(log)
    if expected:
        if result.returncode != 1 or f"FAIL: {expected} (" not in log or "ERROR:" in log:
            raise RuntimeError(f"Expected an assertion failure in {expected}\n{log}")
    elif result.returncode or (script == "check_contracts.py" and not log.rstrip().endswith("OK")):
        raise RuntimeError(f"{script} failed\n{log}")
    return result.stdout


def main() -> None:
    """Read both examples from the selected installation. Only temporary copies are modified."""
    root = Path(os.environ.get("EXAMPLE_ROOT", "included/improved/skills")).resolve()
    controls = json.loads((HERE / "controls.json").read_bytes())
    version = "cp" + platform.python_version()
    observed = json.loads(run(root, "probes.py"))
    if observed != controls["matrix"][version]["observations"]:
        raise RuntimeError(f"Dependency behavior changed on {version}")
    run(root, "check_contracts.py")
    changes = controls["faults"]
    examples = {entry["example"]: (root / entry["example"]).read_bytes() for entry in changes}
    for fault in changes:
        with tempfile.TemporaryDirectory() as temp:
            for name, raw in examples.items():
                target = Path(temp) / name
                target.parent.mkdir(parents=True, exist_ok=True)
                if name == fault["example"]:
                    old = fault["replace"].encode()
                    if raw.count(old) != 1:
                        raise ValueError(f"{name} no longer matches the recorded example")
                    raw = raw.replace(old, fault["substitute"].encode())
                target.write_bytes(raw)
            run(Path(temp), "check_contracts.py", fault["expected_failure"])
    run(root, "check_contracts.py")
    print(f"{version} passed clean, rejected {len(changes)} faults and passed clean again")


if __name__ == "__main__":
    main()
