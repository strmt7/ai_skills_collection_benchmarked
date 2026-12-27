"""Replay public issue examples across the complete recorded draft and final cohort. No model calls."""

from __future__ import annotations

import argparse
import tarfile
from importlib import import_module
from pathlib import Path
from typing import Any

import _muse_examples as examples
import muse_installed as study
import replay_muse_drafts as drafts
from _muse_pair import encode, pinned, sha256
from _native_benchmark_runtime import write_json
from _swebench_controls import _replay
from _trial_report_cli import REPORT_ERRORS, ReportParser
from _trial_transcript import strict_json
from _windows_appcontainer import checked_path

COHORT = "9d8c0919dbd52d485763d4f2e8d77f51d9620af8848f9fb3f22f09618c1027ea"
DESIGN = "026925c5d4f8af9002ea45548285a081cb1d599e359b03ad5ae37b9fccca3036"
MODULES = ("_muse_examples", "replay_muse_examples", "_swebench_controls", "_muse_pair", "_native_benchmark_runtime")
Patches = dict[str, dict[str, bytes | None]]


def reference(dataset: Path, key: str, pins: dict[str, Any]) -> bytes:
    """Load the positive control separately. No test patch or grading script enters these checks."""
    digest = strict_json((study.publisher.SUITE / "result.json").read_bytes())["parquet_sha256"]
    source = import_module("pyarrow").BufferReader(pinned(dataset, digest))
    table = import_module("pyarrow.parquet")
    (row,) = table.read_table(
        source,
        columns=["instance_id", "base_commit", "patch"],
        filters=[("instance_id", "=", key)],
        use_threads=False,
    ).to_pylist()
    patch = row["patch"].encode()
    if (
        row["instance_id"] != key
        or row["base_commit"] != pins["base_commit"]
        or sha256(patch) != pins["reference_sha256"]
    ):
        raise ValueError("Unexpected control")
    return patch


def submission(root: Path, item: drafts.Attempt) -> bytes | None:
    if item.final_patch_sha256 is None:
        return None
    path = checked_path(root / item.task / item.condition / "prediction.jsonl")
    with path.open("rb") as stream:
        raw = stream.read(1024**2 + 1)
    if len(raw) > 1024**2:
        raise ValueError("Excessive submission")
    row = strict_json(raw)
    patch = row["model_patch"].encode()
    if row["instance_id"] != item.task or sha256(patch) != item.final_patch_sha256:
        raise ValueError("Changed submission")
    return patch


def prepare(args: argparse.Namespace) -> tuple[dict[str, Any], dict[str, examples.Check], Patches, dict[str, Any]]:
    attempts, cases = drafts.reconstruct(args)
    if sha256(encode(drafts.plan(attempts))) != COHORT:
        raise ValueError("Different draft cohort")
    design = {}
    checks = {}
    for key in dict.fromkeys(item.task for item in attempts):
        case = cases[key]
        issue = study.repair.project_issue(args.parquet, key, case["inputs"]["base_commit"], case["issue_sha256"])
        checks[key] = check = examples.project(issue)
        design[key] = {
            "issue_sha256": sha256(issue.encode()),
            "rule": check.rule,
            "examples": [example.record() for example in check.examples],
            "script_sha256": sha256(examples.script(check)),
        }
    if sha256(encode(design)) != DESIGN:
        raise ValueError("Changed example design")
    patches: Patches = {
        key: {"unchanged": b"", "reference": reference(args.parquet, key, cases[key]["inputs"])} for key in checks
    }
    for item in attempts:
        group = patches[item.task]
        group[item.condition + "_draft"] = item.draft.patch if item.draft else None
        group[item.condition + "_final"] = submission(args.submissions, item)
    inventory = {
        "scope": "public_issue_reproduction",
        "draft_plan_sha256": COHORT,
        "design": design,
        "implementation": {m: sha256(Path(__file__).with_name(m + ".py").read_bytes()) for m in MODULES},
        "tasks": {
            key: {
                "base_commit": cases[key]["inputs"]["base_commit"],
                "patches": {label: sha256(patch) if patch is not None else None for label, patch in group.items()},
            }
            for key, group in patches.items()
        },
    }
    return inventory, checks, patches, cases


def observe(check: examples.Check, slots: dict[str, bytes | None], logs: dict[str, Path]) -> dict[str, Any]:
    """Qualify the controls separately. Never turn a missing edit into a test result."""
    if logs.keys() != {label for label, patch in slots.items() if patch is not None}:
        raise ValueError("Incomplete execution")
    rows: dict[str, dict[str, Any] | None] = {}
    for label, patch in slots.items():
        if patch is None:
            rows[label] = None
        else:
            raw = logs[label].read_bytes()
            rows[label] = {"log_sha256": sha256(raw), "results": examples.inspect(raw, check)}
    qualified = True
    for label in ("unchanged", "reference"):
        row = rows[label]
        if row is None:
            raise ValueError("Missing control")
        for sample, result in zip(check.examples, row["results"], strict=True):
            expected = "reported" if label == "unchanged" and sample.reported is not None else "expected"
            if result["outcome"] != expected:
                qualified = False
    return {"controls_qualified": qualified, "slots": rows}


def execute(args: argparse.Namespace) -> dict[str, Any]:
    inventory, checks, patches, cases = prepare(args)
    digest = sha256(encode(inventory))
    if args.operation == "plan":
        return {"plan_sha256": digest, "plan": inventory}
    if args.expect_plan != digest:
        raise ValueError("Unreviewed example plan")
    output = checked_path(args.output)
    if not output.is_relative_to(study.publisher.ROOT / ".venv"):
        raise ValueError("Expected private output")
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "plan.json", inventory)
    logs = {}
    for key, check in checks.items():
        engine = study.repair.environment(output / key, checked_path(args.runtimes / key / "runtime.json"), cases[key])
        applicable = {label: patch for label, patch in patches[key].items() if patch is not None}
        logs[key] = _replay(
            engine("examples"), inventory["tasks"][key]["base_commit"], examples.script(check), applicable, []
        )
    results = {key: observe(check, patches[key], logs[key]) for key, check in checks.items()}
    write_json(output / "observations.json", results)
    if not all(row["controls_qualified"] for row in results.values()):
        raise ValueError("Inconclusive controls")
    return {"plan_sha256": digest, "observations_sha256": sha256(encode(results))}


def build_parser() -> argparse.ArgumentParser:
    parser = ReportParser(description=__doc__)
    for name in ("sessions", "archives", "model-file", "package", "installed", "parquet", "submissions"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--json", action="store_true")
    commands = parser.add_subparsers(dest="operation", required=True, parser_class=ReportParser)
    commands.add_parser("plan", help="Bind the examples to every recorded edit and both controls")
    run = commands.add_parser("run", help="Collect formatter outputs in isolated checkouts")
    run.add_argument("--expect-plan", required=True)
    run.add_argument("--runtimes", type=Path, required=True)
    run.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = execute(args)
    except (*REPORT_ERRORS, RuntimeError, AttributeError, tarfile.TarError):
        print('{"ok":false}' if args.json else "Incomplete example replay.")
        return 1
    print(encode({"ok": True, **result} if args.json else result).decode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
