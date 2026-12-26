"""Run one full EvalPlus task inside the offline Python container only."""

from __future__ import annotations

import ast
import json
import os
import sys
import zipfile
from collections.abc import Callable
from importlib import import_module
from pathlib import Path
from typing import Any


def publisher_function(source: Path, name: str, **globals_: Any) -> Callable[..., Any]:
    """Load a single publisher function verbatim without importing unrelated model clients."""
    module = ast.parse(source.read_bytes(), filename=str(source))
    (function,) = (node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == name)
    module.body = [function]
    exec(compile(module, str(source), "exec"), globals_)
    return globals_[name]


def evaluate(root: Path) -> dict[str, Any]:
    """Use the native data conversion, ground truth, special oracles and two test splits."""
    library = Path("/tmp/evalplus-lib")
    library.mkdir()
    for path in sorted(root.glob("*.whl")):
        with zipfile.ZipFile(path) as archive:
            archive.extractall(library)
    sys.path.insert(0, str(library))
    package = library / "evalplus"
    evaluator = import_module("evalplus.eval")
    trusted_exec = import_module("evalplus.gen.util").trusted_exec
    special = import_module("evalplus.eval._special_oracle").MBPP_OUTPUT_NOT_NONE_TASKS
    check = publisher_function(
        package / "evaluate.py",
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
    counts = {}
    if dataset == "mbpp":
        deserialize = publisher_function(package / "data/mbpp.py", "mbpp_deserialize_inputs")
    for split in ("base", "plus"):
        key = split + "_input"
        if dataset == "mbpp":
            problem[key] = deserialize(task, problem[key])
        counts[split] = len(problem[key])
        expected[split], expected[split + "_time"] = trusted_exec(
            reference,
            problem[key],
            entry,
            record_time=True,
            output_not_none=dataset == "mbpp" and entry in special,
        )
    candidate = root / "solution.py"
    solution = candidate.read_bytes().decode("utf-8") if candidate.exists() else reference
    result = check(dataset, 0, problem, solution, expected, fast_check=True)
    return {
        "task_id": task,
        "cases": counts,
        "base": result["base"][0],
        "plus": result["plus"][0],
    }


if __name__ == "__main__":
    if sys.platform != "linux" or os.getuid() != 65534 or Path(__file__) != Path("/tmp/benchmark-inputs/worker.py"):
        raise SystemExit("Use the isolated EvalPlus controller")
    print(json.dumps(evaluate(Path(__file__).parent)))
