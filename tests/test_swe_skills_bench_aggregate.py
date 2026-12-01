import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from _trial_collection_policy import default_collection_policy
from report_publisher_cohort import ROOT, report
from verify_swe_skills_bench_aggregate import main, verify
from verify_swe_skills_bench_build_result import verify_result as verify_build
from verify_swe_skills_bench_pytest_result import verify_result as verify_pytest

TASK = "swe-skills-bench/batch10/prometheus-configuration"


def write_record(path: Path, record: dict[str, Any]) -> str:
    raw = (json.dumps(record, sort_keys=True) + "\n").encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def control(root: Path, *, build_passed: bool = True) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    cohort = report()
    task = next(task for task in cohort["tasks"] if task["task_id"] == TASK)
    counts = {"file_count": 0, "directory_count": 0, "total_bytes": 0}
    capture = write_record(
        root / "submission.json",
        {
            "collection_version": 1,
            "status": "collected",
            "policy": default_collection_policy(),
            "files": {},
            "directories": [],
            "excluded": [],
            "post_inventory_matches": True,
            "atomic_snapshot": False,
            "precondition": "All subject execution must be stopped before capture.",
            **counts,
        },
    )
    rebuild = write_record(
        root / "reconstruction.json",
        {
            "handoff_version": 1,
            "status": "grader_tree_rebuilt",
            "baseline_manifest_sha256": capture,
            "submission_manifest_sha256": capture,
            "archive_sha256": "a" * 64,
            **counts,
        },
    )
    build_status, build_score = ("passed", 1.0) if build_passed else ("failed", 0.0)
    settings = [(build_status, build_score), ("passed", 2 / 3)]
    stages, details = [], []
    for position, (identity, (status, score)) in enumerate(zip(task["ordered_evaluators"], settings, strict=True), 1):
        path = root / f"stage-{position}"
        path.mkdir()
        verdict = {**identity, "status": status, "score": score, "message": "", "details": {}}
        digest = write_record(path / "publisher.json", verdict)
        if position == 1:
            admission = {"task_id": TASK, "admitted": True, "status": "task_" + status, "score": score}
        else:
            admission = {
                "status": "native_pytest_result_verified",
                "score": score,
                "sha256": {"submission_manifest": capture, "handoff_result": rebuild, "publisher": digest},
            }
        stages.append(
            {
                **identity,
                "reconstruction_sha256": rebuild,
                "publisher_sha256": digest,
                "admission_sha256": write_record(path / "admission.json", admission),
            }
        )
        details.append(verdict)
    summary = {
        "overall_status": build_status,
        "overall_score": 0.833 if build_passed else 0.333,
        "total_evaluations": 2,
        "passed": 1 + int(build_passed),
        "failed": int(not build_passed),
        "level_scores": {
            "L1": {"average_score": build_score, "pass_rate": build_score},
            "L2": {"average_score": 0.667, "pass_rate": 1.0},
        },
        "details": details,
    }
    receipt = {
        "schema_version": 1,
        "task_id": TASK,
        "publisher_revision": cohort["publisher_revision"],
        "publisher_config_sha256": cohort["publisher_config_sha256"],
        "source_commit": task["source_commit"],
        "submission_sha256": capture,
        "reconstruction_sha256": rebuild,
        "summary_sha256": write_record(root / "publisher-aggregate.json", summary),
        "stages": stages,
    }
    return cohort, receipt, summary


@pytest.mark.parametrize("build_passed", [True, False])
def test_verifies_publisher_average_without_omitting_failed_stage(tmp_path: Path, build_passed: bool) -> None:
    cohort, receipt, summary = control(tmp_path, build_passed=build_passed)
    digest = write_record(tmp_path / "receipt.json", receipt)
    result = verify(tmp_path, cohort, TASK, digest)
    assert result["status"] == "publisher_aggregate_verified"
    assert result["summary"] == summary


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("missing", "evaluator order"),
        ("order", "evaluator order"),
        ("configuration", "declared publisher task"),
        ("reconstruction", "different reconstruction"),
        ("aggregate", "complete ordered native verdicts"),
        ("admission", "submitted-tree pytest admission"),
        ("bytes", "Evidence bytes differ"),
    ],
)
def test_rejects_incomplete_mixed_or_contradictory_evidence(tmp_path: Path, change: str, message: str) -> None:
    cohort, receipt, summary = control(tmp_path)
    if change == "missing":
        receipt["stages"].pop()
    elif change == "order":
        receipt["stages"].reverse()
    elif change == "configuration":
        receipt["publisher_config_sha256"] = "0" * 64
    elif change == "reconstruction":
        receipt["stages"][0]["reconstruction_sha256"] = "0" * 64
    elif change == "aggregate":
        summary["overall_score"] = 1.0
        receipt["summary_sha256"] = write_record(tmp_path / "publisher-aggregate.json", summary)
    elif change == "admission":
        path = tmp_path / "stage-2" / "admission.json"
        admission = json.loads(path.read_bytes())
        admission["sha256"]["submission_manifest"] = "0" * 64
        receipt["stages"][1]["admission_sha256"] = write_record(path, admission)
    else:
        (tmp_path / "stage-1" / "publisher.json").write_bytes(b"{}")
    digest = write_record(tmp_path / "receipt.json", receipt)
    with pytest.raises(ValueError, match=message):
        verify(tmp_path, cohort, TASK, digest)


def test_cli_marks_verification_and_keeps_details_optional(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _, receipt, summary = control(tmp_path)
    digest = write_record(tmp_path / "receipt.json", receipt)
    args = ["--evidence", str(tmp_path), "--task", TASK, "--receipt-sha256", digest]
    assert main(args) == 0
    compact = json.loads(capsys.readouterr().out)
    assert compact["summary"]["total_evaluations"] == 2
    assert "details" not in compact["summary"]
    assert main([*args, "--details"]) == 0
    assert json.loads(capsys.readouterr().out)["summary"] == summary


def test_replays_retained_native_stage_and_aggregate_evidence(tmp_path: Path) -> None:
    path = ROOT / "artifacts/research/2026-12-01/publisher-aggregate/native-controls.json"
    retained = json.loads(path.read_bytes())
    sample = retained["replay"]
    files = {path: text.encode() for path, text in sample["files"].items()}
    for name, raw in files.items():
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)

    build = verify_build(
        inventory=files["stage-1/inventory.json"],
        execution=files["stage-1/execution.json"],
        publisher=files["stage-1/publisher.json"],
        stdout=files["stage-1/stdout.native"],
        stderr=files["stage-1/stderr.native"],
    )
    unit = verify_pytest(
        inventory=files["stage-2/inventory.json"],
        console=files["stage-2/console.native"],
        junit=files["stage-2/pytest.xml.native"],
        publisher=files["stage-2/publisher.json"],
        exit_code=sample["pytest_exit_code"],
        submission_manifest=files["submission.json"],
        handoff_result=files["reconstruction.json"],
    )
    assert build == json.loads(files["stage-1/admission.json"])
    assert unit == json.loads(files["stage-2/admission.json"])
    task_id = sample["scope"]["tasks"][0]["task_id"]
    expected_digest = next(row["receipt_sha256"] for row in retained["controls"] if row["case"] == sample["case"])
    result = verify(tmp_path, sample["scope"], task_id, expected_digest)
    assert result["summary"] == json.loads(files["publisher-aggregate.json"])
    assert result["summary"]["overall_score"] == 0.833
