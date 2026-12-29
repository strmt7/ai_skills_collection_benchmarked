"""Check the publisher reference against its own residual test. Never grade model answers."""

import json
import os
import sys
import zipfile
from importlib import import_module
from pathlib import Path


def main() -> None:
    root = Path("/tmp/benchmark-inputs")
    if sys.platform != "linux" or os.getuid() != 65534 or Path(__file__) != root / "worker.py":
        raise SystemExit("Use the isolated EvalPlus controller")
    library = Path("/tmp/evalplus-lib")
    library.mkdir()
    for wheel in sorted(root.glob("*.whl")):
        with zipfile.ZipFile(wheel) as archive:
            archive.extractall(library)
    sys.path.insert(0, str(library))
    trusted_exec = import_module("evalplus.gen.util").trusted_exec
    polynomial = import_module("evalplus.eval._special_oracle")._poly
    row = json.loads((root / "problem.json").read_bytes())
    if row["task_id"] != "HumanEval/32" or row["entry_point"] != "find_zero" or (root / "solution.py").exists():
        raise ValueError("Expected the publisher reference only")
    result = {}
    for split in ("base", "plus"):
        inputs = row[split + "_input"]
        outputs = trusted_exec(row["prompt"] + row["canonical_solution"], inputs, row["entry_point"])
        failed = [
            index
            for index, (args, value) in enumerate(zip(inputs, outputs, strict=True))
            if not abs(polynomial(*args, value)) <= row["atol"]
        ]
        result[split] = {"cases": len(inputs), "outside_tolerance": failed}
    print(json.dumps(result))


if __name__ == "__main__":
    main()
