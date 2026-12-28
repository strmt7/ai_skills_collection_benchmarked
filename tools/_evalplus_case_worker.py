"""Collect EvalPlus case flags inside a disposable Linux container. No scoring."""

from __future__ import annotations

import json
import os
import sys
import zipfile
from importlib import import_module
from pathlib import Path
from typing import Any


def observe(root: Path) -> dict[str, Any]:
    """Use the pinned publisher functions with early stopping disabled."""
    library = Path("/tmp/evalplus-lib")
    library.mkdir()
    for path in sorted(root.glob("*.whl")):
        with zipfile.ZipFile(path) as archive:
            archive.extractall(library)
    sys.path[:0] = [str(library), str(root)]
    load = import_module("adapter").publisher_function
    evaluator = import_module("evalplus.eval")
    trusted_exec = import_module("evalplus.gen.util").trusted_exec
    special = import_module("evalplus.eval._special_oracle").MBPP_OUTPUT_NOT_NONE_TASKS
    publisher = library / "evalplus"
    check = load(
        publisher / "evaluate.py",
        "check_correctness",
        untrusted_check=evaluator.untrusted_check,
        DEFAULT_MIN_TIME_LIMIT=evaluator.DEFAULT_MIN_TIME_LIMIT,
        DEFAULT_GT_TIME_LIMIT_FACTOR=evaluator.DEFAULT_GT_TIME_LIMIT_FACTOR,
    )
    problem = json.loads((root / "problem.json").read_bytes())
    task = problem["task_id"]
    dataset = task.split("/")[0].lower()
    entry = problem["entry_point"]
    reference = problem["prompt"] + problem["canonical_solution"]
    expected = {}
    for split in ("base", "plus"):
        key = split + "_input"
        if dataset == "mbpp":
            convert = load(publisher / "data/mbpp.py", "mbpp_deserialize_inputs")
            problem[key] = convert(task, problem[key])
        expected[split], expected[split + "_time"] = trusted_exec(
            reference,
            problem[key],
            entry,
            record_time=True,
            output_not_none=dataset == "mbpp" and entry in special,
        )
    candidate = root / "solution.py"
    solution = candidate.read_bytes().decode("utf-8") if candidate.exists() else reference
    result = check(dataset, 0, problem, solution, expected, fast_check=False)
    return {split: result[split] for split in ("base", "plus")}


if __name__ == "__main__":
    if sys.platform != "linux" or os.getuid() != 65534 or Path(__file__) != Path("/tmp/benchmark-inputs/worker.py"):
        raise SystemExit("Use the isolated case replay controller")
    print(json.dumps(observe(Path(__file__).parent)))
