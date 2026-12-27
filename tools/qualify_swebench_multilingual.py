"""Replay both publisher controls on one reviewed SWE-bench Multilingual development task."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import re
import tempfile
from collections import Counter
from importlib import import_module
from pathlib import Path
from typing import Any

from _native_benchmark_runtime import DockerClient, sha256, write_json
from _swebench_controls import controls
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "artifacts/external-benchmark-integrations/swe-multilingual-v1"
REPORT = SUITE / "carbon-controls.json"
CASES = ("briannesbitt__carbon-3005", "briannesbitt__carbon-3041", "briannesbitt__carbon-2813")
NAVIGATION_REPORT = SUITE / "carbon-navigation.json"
NAVIGATION_CASES = tuple(f"briannesbitt__carbon-{number}" for number in (2665, 2752, 2762, 2981, 3073, 3098, 3103))
TRANSFER_REPORT = SUITE / "fixer-transfer.json"
TRANSFER_CASES = tuple(
    f"php-cs-fixer__php-cs-fixer-{number}" for number in (7523, 7635, 7663, 7875, 7998, 8064, 8075, 8256, 8331, 8367)
)
CONTROLS = {
    task: report
    for tasks, report in ((CASES, REPORT), (NAVIGATION_CASES, NAVIGATION_REPORT), (TRANSFER_CASES, TRANSFER_REPORT))
    for task in tasks
}
START = ">>>>> Start Test Output"
END = ">>>>> End Test Output"


def fingerprint(value: object) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())


def load_task(source: Path, key: str, pins: dict[str, Any]) -> tuple[Any, str]:
    """Admit one reviewed script and its original inputs before creating a container."""
    recorded = strict_json((SUITE / "result.json").read_bytes())
    with source.open("rb") as stream:
        raw = stream.read(1_875_847)
    if key not in CONTROLS or sha256(raw) != recorded["parquet_sha256"]:
        raise ValueError("Unexpected task or dataset")
    dist = importlib.metadata.distribution("swebench")
    hashes = {
        file.as_posix(): sha256(Path(file.locate()).read_bytes())
        for file in dist.files or []
        if file.as_posix().startswith("swebench/") and file.suffix == ".py"
    }
    if dist.version != recorded["harness"] or fingerprint(hashes) != recorded["harness_sources_sha256"]:
        raise ValueError("Unexpected grader")
    os.environ.update(
        PYTHON_DOTENV_DISABLED="1", HF_HUB_OFFLINE="1", HF_DATASETS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1"
    )
    utils = import_module("swebench.harness.utils")
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / "test.parquet"
        path.write_bytes(raw)
        rows = utils.load_swebench_dataset(str(path))
    (row,) = [r for r in rows if r["instance_id"] == key]
    spec = utils.make_test_spec(row)
    if (
        fingerprint(row) != pins["task_sha256"]
        or spec.instance_id != key
        or spec.log_parser != "parse_log_phpunit"
        or spec.eval_type != "pass_and_fail"
        or spec.image != pins["image"].split("@")[0] + ":latest"
        or pins["image"] not in (SUITE / "linux-amd64.txt").read_text(encoding="ascii").splitlines()
        or sha256(spec.eval_script.encode()) != pins["evaluation_sha256"]
        or sha256(row["patch"].encode()) != pins["reference_sha256"]
        or sha256(row["test_patch"].encode()) != pins["test_patch_sha256"]
        or sum(line.startswith("diff --git ") for line in row["patch"].splitlines()) != pins["multiple_file_headers"]
        or sum(line.startswith("diff --git ") for line in row["test_patch"].splitlines()) != pins["test_files"]
        or len(spec.FAIL_TO_PASS) != pins["fail_to_pass"]
        or len(spec.PASS_TO_PASS) != pins["pass_to_pass"]
        or row["test_patch"].strip() not in spec.eval_script
        or row["base_commit"] != pins["base_commit"]
        or fingerprint(sorted(spec.FAIL_TO_PASS + spec.PASS_TO_PASS)) != pins["tests_sha256"]
    ):
        raise ValueError("Task binding mismatch")
    return spec, row["patch"]


def test_summary(text: str, files: int) -> tuple[int, int]:
    """Check the test command itself. Its exit status can differ from the final reset."""
    text = text.replace("\r\n", "\n")
    if text.count(START) != 1 or text.count(END) != 1:
        raise ValueError("Missing or repeated test output")
    before, after = text.split(START)
    region, tail = after.split(END)
    applied = re.findall(r"^Applied patch (.+) cleanly\.$", before, re.MULTILINE)
    if len(applied) != files or len(set(applied)) != files:
        raise ValueError("Test patch incomplete")
    (command_exit,) = re.findall(r"^>>>>> Test Exit Code: (\d+)$", tail, re.MULTILINE)
    (executed,) = re.findall(r"^(?:OK \((\d+) tests?,|Tests: (\d+),)", region, re.MULTILINE)
    return int(command_exit), int(executed[0] or executed[1])


class IncompleteLog(ValueError):
    """A test run finished, but its results cannot support a native grade."""

    def __init__(self, exit_code: int, executed: int, parsed: int) -> None:
        super().__init__("Inconsistent publisher log")
        self.observation = {"resolved": None, "test_exit": exit_code, "executed": executed, "parsed": parsed}


def summarize_log(
    spec: Any, log: Path, patch: str, pins: dict[str, Any], grader: Any, *, name: str = "control"
) -> tuple[dict[str, Any], dict[str, str]]:
    """Retain the publisher verdict even when its declared cases miss a failure."""
    raw = log.read_bytes()
    text = raw.decode("utf-8")
    exit_code, executed = test_summary(text, pins["test_files"])
    statuses, found = grader.get_logs_eval(spec, str(log))
    prediction = {"instance_id": spec.instance_id, "model_name_or_path": name, "model_patch": patch}
    report = grader.get_eval_report(spec, prediction, str(log), True)[spec.instance_id]
    if (
        type(report["resolved"]) is not bool
        or exit_code != grader.parse_test_exit_code(text)
        or log.read_bytes() != raw
    ):
        raise ValueError("Inconsistent publisher log")
    if not found or not report["patch_successfully_applied"] or executed != len(statuses):
        raise IncompleteLog(exit_code, executed, len(statuses))
    declared = set(spec.FAIL_TO_PASS + spec.PASS_TO_PASS)
    if not declared.issubset(statuses):
        raise ValueError("Missing named cases")
    return {
        "resolved": report["resolved"],
        "test_exit": exit_code,
        "executed": executed,
        "statuses": dict(sorted(Counter(statuses.values()).items())),
        "extra_cases": len(statuses.keys() - declared),
        "extra_nonpasses": sum(statuses[k] != "PASSED" for k in statuses.keys() - declared),
        "case_status_sha256": fingerprint(statuses),
    }, statuses


def compare_controls(spec: Any, logs: dict[str, Path], reference: str, pins: dict[str, Any]) -> dict[str, Any]:
    grader = import_module("swebench.harness.grading")
    observed: dict[str, Any] = {}
    outcomes = {}
    reasons = []
    for label, patch in (("unchanged", ""), ("reference", reference)):
        try:
            observed[label], outcomes[label] = summarize_log(spec, logs[label], patch, pins, grader)
        except IncompleteLog as exc:
            observed[label] = exc.observation
            reasons.append(f"{label}_incomplete_log")
    if reasons:
        return {**observed, "holds": reasons}
    before, after = observed["unchanged"], observed["reference"]
    unchanged, repaired = outcomes["unchanged"], outcomes["reference"]
    if unchanged.keys() != repaired.keys():
        raise ValueError("The test inventory changed across controls")
    if any(line.startswith("composer ") for line in spec.eval_script_list):
        reasons.append("dependency_setup_requires_verification")
    if (
        before["resolved"]
        or not before["test_exit"]
        or any(unchanged[k] != "FAILED" for k in spec.FAIL_TO_PASS)
        or any(unchanged[k] != "PASSED" for k in spec.PASS_TO_PASS)
        or before["extra_nonpasses"]
    ):
        reasons.append("unexpected_unchanged_outcome")
    if not after["resolved"] or after["test_exit"] or set(repaired.values()) != {"PASSED"}:
        reasons.append("reference_not_clean")
    return {"unchanged": before, "reference": after, "holds": reasons}


def observe(args: argparse.Namespace) -> dict[str, Any]:
    folder = args.output.resolve()
    if not folder.is_relative_to(ROOT / ".venv") or folder.exists():
        raise ValueError("Use a fresh private destination")
    report = CONTROLS[args.task]
    case = strict_json(report.read_bytes())["cases"][args.task]
    pins = case["inputs"]
    spec, reference = load_task(args.parquet, args.task, pins)
    runtime = strict_json(args.runtime.read_bytes())
    if runtime["schema_version"] != 1 or runtime["image_reference"] != "docker.io/" + pins["image"]:
        raise ValueError("Mismatched runtime")
    folder.mkdir(parents=True)
    write_json(folder / "runtime.json", runtime)
    client = DockerClient(ROOT, folder / "client", folder / "runtime.json")
    logs = controls(client, pins["base_commit"], spec.eval_script.encode(), reference.encode())
    result = compare_controls(spec, logs, reference, pins)
    write_json(
        folder / "result.json",
        {
            "task": args.task,
            "inputs": pins,
            "observed": result,
            "log_sha256": {label: sha256(path.read_bytes()) for label, path in logs.items()},
        },
    )
    if args.check and fingerprint(result) != fingerprint(case["observed"]):
        raise ValueError("Observation differs from reviewed data")
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--task", required=True, choices=tuple(CONTROLS))
    for name in ("parquet", "runtime", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--check", action="store_true", help="Require agreement with both recorded controls")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = observe(args)
    except (*REPORT_ERRORS, RuntimeError, AttributeError):
        print('{"ok": false}' if args.json else "Control replay incomplete or changed.")
        return 1
    if args.json:
        print(json.dumps({"ok": True, "task": args.task, "observed": result}, indent=2))
    else:
        print("Replayed both controls.", "Task held." if result["holds"] else "Both controls behaved as expected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
