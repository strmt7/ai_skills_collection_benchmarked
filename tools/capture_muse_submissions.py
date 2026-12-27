"""Run both reviewed Muse edits before parsing either log. No model transport or inference."""

from __future__ import annotations

import argparse
import tarfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import _muse_lookup_evidence as evidence
import muse_lookup as lookup
import muse_repair as repair
from _muse_pair import ARMS, encode, pinned, read_model, sha256
from _native_benchmark_runtime import DockerClient, write_json
from _swebench_controls import export_sources, submission
from _swebench_editor import InvalidEdit, render, select
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _windows_appcontainer import checked_path
from report_muse_lookup import PLANS


def capture(
    engine: Callable[[str], DockerClient],
    spec: Any,
    base: str,
    trial: lookup.study.Study,
    answers: list[bytes],
) -> dict[str, Any]:
    """Collect raw, independently executed predictions. A rejected edit has no test verdict."""
    steps = len(lookup.study.STAGES)
    schedule = trial.plan["schedule"]
    arms = [slot["condition"] for slot in schedule[::steps]]
    if (
        len(answers) != len(schedule)
        or len(answers) != steps * len(ARMS)
        or set(arms) != set(ARMS)
        or [arm for arm in arms for _ in range(steps)] != [slot["condition"] for slot in schedule]
    ):
        raise ValueError("Invalid paired schedule")
    records: dict[str, Any] = {}
    for i, arm in enumerate(arms):
        reply, shown, _ = trial.task.submission(arm, answers[i * steps : (i + 1) * steps])
        try:
            patch, files = render(reply, trial.task.files, shown)
        except InvalidEdit as error:
            records[arm] = {"submitted": False, "reason": str(error)}
            continue
        client = engine(arm)
        prediction = {"instance_id": spec.instance_id, "model_name_or_path": "Muse", "model_patch": patch.decode()}
        with (client.output / "prediction.jsonl").open("xb") as stream:
            stream.write(encode(prediction) + b"\n")
        log = submission(client, base, spec.eval_script.encode(), patch, files)
        records[arm] = {
            "submitted": True,
            "patch_sha256": sha256(patch),
            "files": {p: sha256(data) for p, data in files.items()},
            "log_sha256": sha256(log.read_bytes()),
        }
    return records


def execute(args: argparse.Namespace) -> dict[str, Any]:
    """Bind the old assignment and original controls before launching any new test jobs."""
    protocol, assignments, cases = lookup.cohort(PLANS)
    key = args.task
    digest = protocol["plans"][key]
    case = cases[key]
    freeze = checked_path(args.controls / key)
    library = lookup.Library.verify(args.package, args.installed, protocol["package_manifest_sha256"])
    trial = lookup.build(
        key,
        case,
        assignments[key]["first"],
        library,
        args.parquet,
        freeze / "base/sources.tar.gz",
        read_model(args.model_file),
    )
    answers, texts, audit = lookup.checks.replay(checked_path(args.sessions / key), trial, digest)
    lookup.check_delivery(trial, texts, answers)
    if audit["records_sha256"] != args.records_sha256:
        raise ValueError("Unreviewed records")
    original = evidence.read(freeze / "result.json")
    evidence.verify_jobs(freeze, set())
    engine = repair.environment(args.output, args.runtime, case)
    base = case["inputs"]["base_commit"]
    pinned(export_sources(engine("base"), base), case["source_sha256"])
    shown = select(trial.task.issue, trial.task.files)
    spec, controls = repair.recheck(engine, args.parquet, key, case, trial.task.files, shown)
    evidence.require(original, {"task": key, "scope": trial.plan["scope"], "plan_sha256": digest, "controls": controls})
    records = capture(engine, spec, base, trial, answers)
    submitted = {arm for arm, record in records.items() if record["submitted"]}
    evidence.verify_jobs(args.output, submitted)
    write_json(args.output / "capture.json", {**original, "isolation": audit, "executions": records})
    return {"ok": True, "task": key, "submitted": len(submitted), "rejected": len(records) - len(submitted)}


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    parser.add_argument("--task", required=True, choices=lookup.publisher.TRANSFER_CASES)
    parser.add_argument("--records-sha256", required=True)
    for name in ("sessions", "controls", "model-file", "package", "installed", "parquet", "runtime", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = execute(args)
    except (*REPORT_ERRORS, RuntimeError, AttributeError, tarfile.TarError):
        print('{"ok":false}' if args.json else "Incomplete capture. Keep all evidence in the output directory.")
        return 1
    print(encode(result).decode() if args.json else "Captured both conditions. No grades calculated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
