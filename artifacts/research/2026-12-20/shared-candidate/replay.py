"""Replay the documented plan with alternative pass rates and task counts."""

import json
import subprocess
import sys
from pathlib import Path

command = next(
    line.split()[1:]
    for line in Path("docs/agent-trial-protocol.md").read_text(encoding="utf-8").splitlines()
    if line.startswith("python tools/plan_paired_task_power.py ") and "--candidate-pass-rate" in line
)
assert command[1:3] == ["--tasks", "400"] and command[-2:] == ["--candidate-pass-rate", "0.60"]


def run(args):
    return json.loads(subprocess.check_output([sys.executable, "-B", *args], timeout=60))


rows = []
for tasks in (12, 100, 400, 1000):
    command[2] = str(tasks)
    baseline = run(command[:-2])
    for rate in ("0.30", "0.45", "0.60", "0.75", "0.80"):
        command[-1] = rate
        result = run(command)
        shared = result.pop("shared_candidate")
        assert result == baseline and shared.pop("assumed_pass_rate") == rate
        row = {"tasks": tasks, "candidate_rate": rate}
        for key, bounds in shared.items():
            low, high = bounds["lower"], bounds["upper"]
            assert 0 <= low <= high <= 1
            assert baseline[key]["lower"] - 1e-10 <= low and high <= baseline[key]["upper"] + 1e-10
            row[key] = [round(low, 9), round(high, 9)]
        rows.append(row)
print(json.dumps(rows, indent=2))
