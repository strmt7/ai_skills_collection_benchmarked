"""Reconcile an original SWE-Skills-Bench aggregate with verified native stages."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import stat
from pathlib import Path
from typing import Any

from _catalog_publication import checked_path
from _trial_collection_manifest import validate_manifest
from _trial_transcript import strict_json
from report_publisher_cohort import report
from transfer_benchmark_submission import MAX_MANIFEST_BYTES

IDENTITY = ("level", "method")
SHA256 = re.compile(r"[0-9a-f]{64}")


def _record(root: Path, name: str, digest: Any) -> dict[str, Any]:
    path = checked_path(root, name)
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f"Expected an ordinary evidence file: {name}")
    if not isinstance(digest, str) or SHA256.fullmatch(digest) is None:
        raise ValueError(f"Expected a controller-recorded SHA-256: {name}")
    with path.open("rb") as stream:
        raw = stream.read(MAX_MANIFEST_BYTES + 1)
    if not raw or len(raw) > MAX_MANIFEST_BYTES or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Evidence bytes differ from the recorded identity: {name}")
    value = strict_json(raw.decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected an evidence object: {name}")
    return value


def _verdict(
    root: Path, position: int, stage: dict[str, Any], task_id: str, submission_sha: str, reconstruction_sha: str
) -> dict[str, Any]:
    prefix = f"stage-{position}/"
    if stage["reconstruction_sha256"] != reconstruction_sha:
        raise ValueError(f"Stage {position} belongs to a different reconstruction")
    result = _record(root, prefix + "publisher.json", stage["publisher_sha256"])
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
            or admission.get("task_id") != task_id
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


def verify(root: Path, cohort: dict[str, Any], task_id: str, receipt_sha256: str) -> dict[str, Any]:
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
    task = next((task for task in cohort["tasks"] if task["task_id"] == task_id), None)
    if task is None:
        raise ValueError("Expected a task from the declared publisher cohort")
    scope = {
        "task_id": task_id,
        "publisher_revision": cohort["publisher_revision"],
        "publisher_config_sha256": cohort["publisher_config_sha256"],
        "source_commit": task["source_commit"],
    }
    receipt = _record(root, "receipt.json", receipt_sha256)
    if (
        set(receipt)
        != {*scope, "schema_version", "submission_sha256", "reconstruction_sha256", "summary_sha256", "stages"}
        or type(receipt["schema_version"]) is not int
        or receipt["schema_version"] != 1
        or any(receipt[key] != value for key, value in scope.items())
    ):
        raise ValueError("Aggregate receipt differs from the declared publisher task")
    expected_order = task["ordered_evaluators"]
    stages = receipt["stages"]
    if (
        not isinstance(stages, list)
        or not expected_order
        or len(stages) != len(expected_order)
        or any(
            not isinstance(stage, dict)
            or set(stage) != {*IDENTITY, "reconstruction_sha256", "publisher_sha256", "admission_sha256"}
            or any(stage[key] != declared[key] for key in IDENTITY)
            for stage, declared in zip(stages, expected_order, strict=True)
        )
    ):
        raise ValueError("Aggregate receipt differs from the declared evaluator order")

    submission_sha, reconstruction_sha = receipt["submission_sha256"], receipt["reconstruction_sha256"]
    capture = _record(root, "submission.json", submission_sha)
    validate_manifest(capture, capture["policy"])
    rebuilt = _record(root, "reconstruction.json", reconstruction_sha)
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
        _verdict(root, position, stage, task_id, submission_sha, reconstruction_sha)
        for position, stage in enumerate(stages, 1)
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True, help="Directory sealed by the native controller.")
    parser.add_argument("--task", required=True, help="Exact frozen publisher task ID.")
    parser.add_argument("--receipt-sha256", required=True, help="Expected receipt digest retained by the controller.")
    parser.add_argument("--details", action="store_true", help="Include original stage verdicts and their details.")
    args = parser.parse_args(argv)
    try:
        result = verify(args.evidence, report(), args.task, args.receipt_sha256)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({"status": "publisher_aggregate_unverified", "error": str(error)}))
        return 1
    if not args.details:
        result["summary"].pop("details")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
