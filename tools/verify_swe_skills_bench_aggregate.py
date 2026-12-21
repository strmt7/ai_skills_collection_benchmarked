"""Reconcile an original SWE-Skills-Bench aggregate with verified native stages."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import stat
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any
from xml.etree.ElementTree import ParseError

from _catalog_publication import checked_path
from _trial_collection_manifest import validate_manifest
from _trial_transcript import strict_json
from report_publisher_cohort import report
from transfer_benchmark_submission import MAX_MANIFEST_BYTES
from verify_swe_skills_bench_build_result import verify_result as verify_build
from verify_swe_skills_bench_pytest_result import verify_result as verify_pytest

IDENTITY = ("level", "method")
SHA256 = re.compile(r"[0-9a-f]{64}")
NATIVE_FILES = {
    ("L1", "build_check"): ("inventory.json", "execution.json", "stdout.native", "stderr.native"),
    ("L2", "unit_test"): ("inventory.json", "execution.json", "console.native", "pytest.xml.native"),
}


def _read(root: Path, name: str, digest: Any) -> bytes:
    path = checked_path(root, name)
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f"Expected an ordinary evidence file: {name}")
    if not isinstance(digest, str) or SHA256.fullmatch(digest) is None:
        raise ValueError(f"Expected a controller-recorded SHA-256: {name}")
    with path.open("rb") as stream:
        raw = stream.read(MAX_MANIFEST_BYTES + 1)
    if len(raw) > MAX_MANIFEST_BYTES or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Evidence bytes differ from the recorded identity: {name}")
    return raw


def _object(raw: bytes, name: str) -> dict[str, Any]:
    value = strict_json(raw.decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected an evidence object: {name}")
    return value


def _record(root: Path, name: str, digest: Any) -> dict[str, Any]:
    return _object(_read(root, name, digest), name)


@dataclass(frozen=True)
class NativeStage:
    """Controller observation bound to a specific launch and frozen inventory."""

    task_id: str
    reconstruction_sha256: str
    inventory_sha256: str
    publisher: bytes
    files: Mapping[str, bytes]

    def __post_init__(self) -> None:
        object.__setattr__(self, "files", MappingProxyType(dict(self.files)))


def _native_names(stage: dict[str, Any]) -> tuple[str, ...]:
    names = NATIVE_FILES.get((stage["level"], stage["method"]))
    if names is None:
        raise ValueError("Unsupported native evaluator")
    return names


def _replay(
    root: Path, prefix: str, stage: dict[str, Any], publisher: bytes, submission: bytes, reconstruction: bytes
) -> dict[str, Any]:
    names = _native_names(stage)
    hashes = stage["native_sha256"]
    if not isinstance(hashes, dict) or set(hashes) != set(names):
        raise ValueError("Missing or unexpected native stage inputs")
    files = {name: _read(root, prefix + name, hashes[name]) for name in names}
    if stage["method"] == "build_check":
        build = verify_build(
            inventory=files["inventory.json"],
            execution=files["execution.json"],
            publisher=publisher,
            stdout=files["stdout.native"],
            stderr=files["stderr.native"],
        )
        if not build["admitted"]:
            raise ValueError("Invalid native build evidence: " + ", ".join(build["errors"]))
        return build
    execution = _object(files["execution.json"], "execution.json")
    if set(execution) != {"exit_code", "timed_out"}:
        raise ValueError("Expected the native pytest exit code and timeout flag")
    try:
        return verify_pytest(
            inventory=files["inventory.json"],
            console=files["console.native"],
            junit=files["pytest.xml.native"],
            publisher=publisher,
            exit_code=execution["exit_code"],
            timed_out=execution["timed_out"],
            submission_manifest=submission,
            handoff_result=reconstruction,
        )
    except ParseError as error:
        raise ValueError("Malformed native pytest XML") from error


def _store(path: Path, raw: bytes) -> str:
    if not isinstance(raw, bytes) or len(raw) > MAX_MANIFEST_BYTES:
        raise ValueError(f"Expected bounded evidence bytes: {path.name}")
    with path.open("xb") as stream:
        stream.write(raw)
    return hashlib.sha256(raw).hexdigest()


def assemble(
    root: Path,
    cohort: dict[str, Any],
    task_id: str,
    *,
    submission: bytes,
    reconstruction: bytes,
    stages: Sequence[NativeStage],
    summary: bytes,
) -> dict[str, Any]:
    """Publish a new receipt only after replaying every native stage.

    Supply a fresh destination in an exclusively owned controller directory.
    Pass the original capture, handoff and aggregate bytes, plus each stage in
    execution order. Bind its task and reconstruction at launch and its inventory
    before execution. Retain the returned receipt digest independently.
    """
    scope, order = _scope(cohort, task_id)
    if not order or len(stages) != len(order):
        raise ValueError("Expected every declared stage in execution order")
    if root.exists():
        raise FileExistsError(root)
    with tempfile.TemporaryDirectory(dir=root.parent) as temp:
        output = Path(temp) / "aggregate"
        output.mkdir()
        rebuilt = _store(output / "reconstruction.json", reconstruction)
        records = []
        for index, (declared, observed) in enumerate(zip(order, stages, strict=True), 1):
            names = _native_names(declared)
            if observed.task_id != task_id or observed.reconstruction_sha256 != rebuilt:
                raise ValueError("Stage belongs to a different task or reconstruction")
            if set(observed.files) != set(names):
                raise ValueError("Native files differ from the declared evaluator order")
            folder = output / f"stage-{index}"
            folder.mkdir()
            hashes = {name: _store(folder / name, observed.files[name]) for name in names}
            if hashes["inventory.json"] != observed.inventory_sha256:
                raise ValueError("Stage inventory differs from the frozen digest")
            records.append(
                {
                    **{key: declared[key] for key in IDENTITY},
                    "reconstruction_sha256": rebuilt,
                    "publisher_sha256": _store(folder / "publisher.json", observed.publisher),
                    "native_sha256": hashes,
                }
            )
        receipt = {
            **scope,
            "schema_version": 2,
            "stages": records,
            "reconstruction_sha256": rebuilt,
            "submission_sha256": _store(output / "submission.json", submission),
            "summary_sha256": _store(output / "publisher-aggregate.json", summary),
        }
        digest = _store(output / "receipt.json", (json.dumps(receipt, sort_keys=True) + "\n").encode())
        result = verify(output, cohort, task_id, digest, require_native=True)
        output.rename(root)
    return result


def _verdict(
    root: Path, position: int, stage: dict[str, Any], receipt: dict[str, Any], submission: bytes, reconstruction: bytes
) -> dict[str, Any]:
    prefix = f"stage-{position}/"
    submission_sha = receipt["submission_sha256"]
    reconstruction_sha = receipt["reconstruction_sha256"]
    if stage["reconstruction_sha256"] != reconstruction_sha:
        raise ValueError(f"Stage {position} belongs to a different reconstruction")
    publisher = _read(root, prefix + "publisher.json", stage["publisher_sha256"])
    result = _object(publisher, "publisher.json")
    if "native_sha256" in stage:
        admission = _replay(root, prefix, stage, publisher, submission, reconstruction)
    else:
        admission = _record(root, prefix + "admission.json", stage["admission_sha256"])
    if (
        set(result) != {*IDENTITY, "status", "score", "message", "details"}
        or any(result[key] != stage[key] for key in IDENTITY)
        or result["status"] not in ("passed", "failed")
        or not isinstance(result["message"], str)
        or not isinstance(result["details"], dict)
        or type(result["score"]) not in (int, float)
        or not 0 <= result["score"] <= 1
        or type(admission.get("score")) not in (int, float)
        or admission["score"] != result["score"]
    ):
        raise ValueError(f"Stage {position} publisher verdict differs from the native admission")
    if (stage["level"], stage["method"]) == ("L1", "build_check"):
        if (
            admission.get("admitted") is not True
            or admission.get("task_id") != receipt["task_id"]
            or admission.get("status") != "task_" + result["status"]
            or result["score"] != float(result["status"] == "passed")
        ):
            raise ValueError(f"Stage {position} has no matching build admission")
    elif (stage["level"], stage["method"]) == ("L2", "unit_test"):
        hashes = admission.get("sha256")
        expected = {
            "publisher": stage["publisher_sha256"],
            "submission_manifest": submission_sha,
            "handoff_result": reconstruction_sha,
        }
        if (
            admission.get("status") != "native_pytest_result_verified"
            or not isinstance(hashes, dict)
            or any(hashes.get(key) != digest for key, digest in expected.items())
        ):
            raise ValueError(f"Stage {position} has no matching submitted-tree pytest admission")
    else:
        raise ValueError(f"Unsupported native evaluator: {stage['method']}")
    return result


def _scope(cohort: dict[str, Any], task_id: str) -> tuple[dict[str, Any], list[dict[str, str]]]:
    task = next((task for task in cohort["tasks"] if task["task_id"] == task_id), None)
    if task is None:
        raise ValueError("Expected a task from the declared publisher cohort")
    scope = {
        "task_id": task_id,
        "publisher_revision": cohort["publisher_revision"],
        "publisher_config_sha256": cohort["publisher_config_sha256"],
        "source_commit": task["source_commit"],
    }
    return scope, task["ordered_evaluators"]


def verify(
    root: Path, cohort: dict[str, Any], task_id: str, receipt_sha256: str, *, require_native: bool = False
) -> dict[str, Any]:
    """Verify an ordered aggregate against independently admitted stages.

    Parameters
    ----------
    root : Path
        Controller-sealed evidence directory for one reconstruction.
    cohort : dict
        Cohort report with the frozen publisher revision, configuration digest
        and exact ordered evaluator declarations for each task.
    task_id : str
        Exact frozen task identifier.
    receipt_sha256 : str
        Receipt digest retained independently by the owning controller.
    require_native : bool
        Reject historical receipts that attest only to stage admissions.

    Returns
    -------
    dict
        Verified aggregate summary and its task, reconstruction and receipt identities.

    Raises
    ------
    ValueError
        If any evidence identity, stage or original aggregate differs.
    KeyError
        If a required field is absent from the cohort or evidence object.
    OSError
        If a required evidence file cannot be read.
    """
    scope, expected_order = _scope(cohort, task_id)
    receipt = _record(root, "receipt.json", receipt_sha256)
    if (
        set(receipt)
        != {*scope, "schema_version", "submission_sha256", "reconstruction_sha256", "summary_sha256", "stages"}
        or type(receipt["schema_version"]) is not int
        or receipt["schema_version"] not in (1, 2)
        or any(receipt[key] != value for key, value in scope.items())
    ):
        raise ValueError("Aggregate receipt differs from the declared publisher task")
    if require_native and receipt["schema_version"] != 2:
        raise ValueError("Native replay requires a version 2 receipt")
    evidence_key = "native_sha256" if receipt["schema_version"] == 2 else "admission_sha256"
    stages = receipt["stages"]
    if (
        not isinstance(stages, list)
        or not expected_order
        or len(stages) != len(expected_order)
        or any(
            not isinstance(stage, dict)
            or set(stage) != {*IDENTITY, "reconstruction_sha256", "publisher_sha256", evidence_key}
            or any(stage[key] != declared[key] for key in IDENTITY)
            for stage, declared in zip(stages, expected_order, strict=True)
        )
    ):
        raise ValueError("Aggregate receipt differs from the declared evaluator order")

    submission_sha, reconstruction_sha = receipt["submission_sha256"], receipt["reconstruction_sha256"]
    submission = _read(root, "submission.json", submission_sha)
    capture = _object(submission, "submission.json")
    validate_manifest(capture, capture["policy"])
    reconstruction = _read(root, "reconstruction.json", reconstruction_sha)
    rebuilt = _object(reconstruction, "reconstruction.json")
    expected_rebuild = {
        "status": "grader_tree_rebuilt",
        "handoff_version": 1,
        "submission_manifest_sha256": submission_sha,
        **{key: capture[key] for key in ("file_count", "directory_count", "total_bytes")},
    }
    if any(
        type(rebuilt.get(key)) is not type(value) or rebuilt[key] != value for key, value in expected_rebuild.items()
    ) or any(
        not isinstance(rebuilt.get(key), str) or SHA256.fullmatch(rebuilt[key]) is None
        for key in ("baseline_manifest_sha256", "archive_sha256")
    ):
        raise ValueError("Aggregate reconstruction differs from the completed capture")

    verdicts = [
        _verdict(root, position, stage, receipt, submission, reconstruction) for position, stage in enumerate(stages, 1)
    ]
    summary = _record(root, "publisher-aggregate.json", receipt["summary_sha256"])
    total = 0.0
    passed = 0
    level_totals: dict[str, tuple[float, int, int]] = {}
    for verdict in verdicts:
        level = verdict["level"]
        score, level_count, level_passed = level_totals.get(level, (0.0, 0, 0))
        stage_passed = verdict["status"] == "passed"
        total += verdict["score"]
        passed += stage_passed
        level_totals[level] = (score + verdict["score"], level_count + 1, level_passed + stage_passed)
    count = len(verdicts)
    own = {
        "overall_status": "passed" if passed == count else "failed",
        "overall_score": round(total / count, 3),
        "total_evaluations": count,
        "passed": passed,
        "failed": count - passed,
        "level_scores": {
            level: {"average_score": round(score / evaluated, 3), "pass_rate": round(successes / evaluated, 3)}
            for level, (score, evaluated, successes) in level_totals.items()
        },
        "details": verdicts,
    }
    if json.dumps(summary, sort_keys=True) != json.dumps(own, sort_keys=True):
        raise ValueError("Publisher aggregate differs from the complete ordered native verdicts")
    return {
        "status": "publisher_aggregate_verified",
        "native_stages_replayed": receipt["schema_version"] == 2,
        **scope,
        "receipt_sha256": receipt_sha256,
        "reconstruction_sha256": reconstruction_sha,
        "summary": own,
    }


def main(argv: list[str] | None = None) -> int:
    """Verify a sealed publisher aggregate and print the result as JSON.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments, defaulting to the process argument list.

    Returns
    -------
    int
        Zero for a verified aggregate or one for reported evidence errors.

    Notes
    -----
    Standard output contains the verification envelope. The summary includes
    ordered stage verdicts only when ``--details`` is supplied.
    """
    args = build_parser().parse_args(argv)
    try:
        result = verify(args.evidence, report(), args.task, args.receipt_sha256, require_native=args.require_native)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({"status": "publisher_aggregate_unverified", "error": str(error)}))
        return 1
    if not args.details:
        result["summary"].pop("details")
    print(json.dumps(result, sort_keys=True))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the aggregate replay interface."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True, help="Directory sealed by the native controller.")
    parser.add_argument("--task", required=True, help="Exact frozen publisher task ID.")
    parser.add_argument("--receipt-sha256", required=True, help="Expected receipt digest retained by the controller.")
    parser.add_argument("--details", action="store_true", help="Include original stage verdicts and their details.")
    parser.add_argument(
        "--require-native", action="store_true", help="Require original native stage inputs and replay."
    )
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
