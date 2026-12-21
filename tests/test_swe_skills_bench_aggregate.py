import hashlib
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from _trial_collection_policy import default_collection_policy
from report_publisher_cohort import ROOT, report
from verify_swe_skills_bench_aggregate import NativeStage, assemble, main, verify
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


@pytest.fixture
def native() -> tuple[dict[str, Any], str, dict[str, Any]]:
    retained = json.loads(
        (ROOT / "artifacts/research/2026-12-01/publisher-aggregate/native-controls.json").read_bytes()
    )
    sample = retained["replay"]
    scope = sample["scope"]
    task_id = scope["tasks"][0]["task_id"]
    files = {path: text.encode() for path, text in sample["files"].items()}
    rebuilt = hashlib.sha256(files["reconstruction.json"]).hexdigest()
    stages = []
    for position, outputs in enumerate(
        (("stdout.native", "stderr.native"), ("console.native", "pytest.xml.native")), 1
    ):
        prefix = f"stage-{position}/"
        evidence = {key: files[prefix + key] for key in ("inventory.json", *outputs)}
        if position == 1:
            evidence["execution.json"] = files[prefix + "execution.json"]
        else:
            evidence["execution.json"] = json.dumps(
                {"exit_code": sample["pytest_exit_code"], "timed_out": False}
            ).encode()
        stages.append(
            NativeStage(
                task_id,
                rebuilt,
                hashlib.sha256(evidence["inventory.json"]).hexdigest(),
                files[prefix + "publisher.json"],
                evidence,
            )
        )
    return (
        scope,
        task_id,
        dict(
            submission=files["submission.json"],
            reconstruction=files["reconstruction.json"],
            stages=stages,
            summary=files["publisher-aggregate.json"],
        ),
    )


def test_native_aggregate_replays_exact_bytes_and_does_not_replace_evidence(
    tmp_path: Path,
    native: tuple[dict[str, Any], str, dict[str, Any]],
) -> None:
    scope, task, data = native
    output = tmp_path / "original"
    sealed = assemble(output, scope, task, **data)
    assert sealed["native_stages_replayed"] is True
    assert sealed["summary"] == json.loads(data["summary"])
    assert sealed["summary"]["overall_score"] == 0.833
    assert assemble(tmp_path / "repeat", scope, task, **data) == sealed
    with pytest.raises(FileExistsError):
        assemble(output, scope, task, **data)
    assert verify(output, scope, task, sealed["receipt_sha256"], require_native=True) == sealed
    for position, stage in enumerate(data["stages"], 1):
        for name, raw in stage.files.items():
            path = output / f"stage-{position}" / name
            assert path.read_bytes() == raw
            path.write_bytes(raw + b"changed")
            with pytest.raises(ValueError, match="Evidence bytes differ"):
                verify(output, scope, task, sealed["receipt_sha256"])
            path.write_bytes(raw)


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ("order", "declared evaluator order"),
        ("absent", "every declared stage"),
        ("inventory", "frozen digest"),
        ("tree", "different task or reconstruction"),
        ("task", "different task or reconstruction"),
        ("build", "stdout digest differs"),
        ("timeout", "ordinary test verdict"),
        ("exit", "exit code disagrees"),
        ("missing", "exit code and timeout"),
        ("junit", "Malformed native pytest XML"),
        ("aggregate", "complete ordered native verdicts"),
    ],
)
def test_native_assembly_rejects_bad_inputs_before_publication(
    tmp_path: Path, native: tuple[dict[str, Any], str, dict[str, Any]], change: str, error: str
) -> None:
    scope, task, data = native
    stages = data["stages"]
    build, tests = stages
    updates = dict(tests.files)
    if change == "order":
        stages.reverse()
    elif change == "absent":
        stages.pop()
    elif change == "inventory":
        stages[1] = replace(tests, inventory_sha256="0" * 64)
    elif change == "tree":
        stages[0] = replace(build, reconstruction_sha256="0" * 64)
    elif change == "task":
        stages[1] = replace(tests, task_id="other")
    elif change == "build":
        stages[0] = replace(build, files={**build.files, "stdout.native": b"inconsistent"})
    elif change == "timeout":
        updates["execution.json"] = b'{"exit_code":1,"timed_out":true}'
    elif change == "exit":
        updates["execution.json"] = b'{"exit_code":0,"timed_out":false}'
    elif change == "missing":
        updates["execution.json"] = b'{"exit_code":1}'
    elif change == "junit":
        updates["pytest.xml.native"] = b"<testsuites>"
    else:
        data["summary"] = b"{}"
    if updates != tests.files:
        stages[1] = replace(tests, files=updates)
    with pytest.raises(ValueError, match=error):
        assemble(tmp_path / "sealed", scope, task, **data)
    assert not list(tmp_path.iterdir())


def test_native_aggregate_requires_replay_when_requested(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _, receipt, _ = control(tmp_path)
    digest = write_record(tmp_path / "receipt.json", receipt)
    args = ["--evidence", str(tmp_path), "--task", TASK, "--receipt-sha256", digest]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["native_stages_replayed"] is False
    assert main([*args, "--require-native"]) == 1
    assert "version 2" in json.loads(capsys.readouterr().out)["error"]


@pytest.mark.parametrize("build_timeout", [False, True])
def test_native_aggregate_keeps_unit_only_and_failed_build_scores(
    tmp_path: Path, native: tuple[dict[str, Any], str, dict[str, Any]], build_timeout: bool
) -> None:
    scope, task, data = native
    summary = json.loads(data["summary"])
    stages = data["stages"]
    if build_timeout:
        build = stages[0]
        execution = json.loads(build.files["execution.json"])
        timeout = execution["timeout_seconds"]
        execution.update(exit_code=-1, duration_seconds=timeout, timed_out=True)
        files = {**build.files, "execution.json": json.dumps(execution).encode()}
        verdict = summary["details"][0]
        verdict.update(
            status="failed",
            score=0.0,
            message="Timed out",
            details={"command": verdict["details"]["command"], "timeout": timeout, "output": ""},
        )
        stages[0] = replace(build, publisher=json.dumps(verdict).encode(), files=files)
        summary.update(overall_status="failed", overall_score=0.333, passed=1, failed=1)
        summary["level_scores"]["L1"] = {"average_score": 0.0, "pass_rate": 0.0}
    else:
        scope["tasks"][0]["ordered_evaluators"].pop(0)
        stages.pop(0)
        summary["details"].pop(0)
        del summary["level_scores"]["L1"]
        summary.update(overall_score=0.667, total_evaluations=1, passed=1)
    data["summary"] = json.dumps(summary).encode()
    sealed = assemble(tmp_path / "aggregate", scope, task, **data)
    assert sealed["summary"] == summary
    assert sealed["native_stages_replayed"] is True


def test_native_aggregate_rechecks_rehashed_exit_against_tests(
    tmp_path: Path, native: tuple[dict[str, Any], str, dict[str, Any]]
) -> None:
    scope, task, data = native
    output = tmp_path / "verified"
    assemble(output, scope, task, **data)
    path = output / "receipt.json"
    receipt = json.loads(path.read_bytes())
    hashes = receipt["stages"][1]["native_sha256"]
    hashes["execution.json"] = write_record(output / "stage-2/execution.json", {"exit_code": 0, "timed_out": False})
    with pytest.raises(ValueError, match="exit code disagrees"):
        verify(output, scope, task, write_record(path, receipt))
    del hashes["execution.json"]
    with pytest.raises(ValueError, match="unexpected native stage inputs"):
        verify(output, scope, task, write_record(path, receipt))


def test_native_stage_snapshots_controller_buffers(native: tuple[dict[str, Any], str, dict[str, Any]]) -> None:
    _, _, data = native
    build = data["stages"][0]
    buffers = dict(build.files)
    capture = replace(build, files=buffers)
    buffers.clear()
    assert capture.files == build.files
