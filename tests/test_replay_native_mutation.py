from __future__ import annotations

import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path

import pytest
from replay_native_mutation import Snapshot, main, replay_terminal

SPEC_A = ("target.py", "core/NumberReplacer", "{}", 0, 3, 10, 3, 11)
SPEC_B = ("target.py", "core/NumberReplacer", "{}", 1, 5, 9, 5, 10)
RESULT_A = ("NORMAL", "SURVIVED", "diff A", "native output A")
RESULT_B = ("EXCEPTION", None, "diff B", "native output B")
ROSTER = {"job-a": SPEC_A, "job-b": SPEC_B}
RESULTS = {"job-a": RESULT_A, "job-b": RESULT_B}
RATE = b"50.00 50.00 50.00\n"
REPORT = (
    b"[job-id] job-b\ntarget.py core/NumberReplacer 1\nworker outcome: WorkerOutcome.EXCEPTION, test outcome: None\n"
    b"[job-id] job-a\ntarget.py core/NumberReplacer 0\n"
    b"worker outcome: WorkerOutcome.NORMAL, test outcome: TestOutcome.SURVIVED\n"
    b"total jobs: 2\ncomplete: 2 (100.00%)\nsurviving mutants: 1 (50.00%)\n"
)


@pytest.mark.parametrize(
    "report",
    [
        REPORT,
        REPORT.replace(b"WorkerOutcome.EXCEPTION", b"exception")
        .replace(b"WorkerOutcome.NORMAL", b"normal")
        .replace(b"TestOutcome.SURVIVED", b"survived"),
    ],
)
def test_native_total_preserves_worker_failures_in_the_denominator(report: bytes) -> None:
    score, outcomes = replay_terminal(Snapshot(ROSTER, RESULTS), RATE, report)
    assert score == {
        "publisher_mutation_score": 50.0,
        "publisher_mutation_uncertainty": 0.0,
        "native_rate": 50.0,
        "native_bounds": [50.0, 50.0],
        "native_complete_jobs": 2,
    }
    assert outcomes == {"EXCEPTION/None": 1, "NORMAL/SURVIVED": 1}


def test_incomplete_database_cannot_present_a_complete_report() -> None:
    with pytest.raises(ValueError, match="partial session"):
        replay_terminal(Snapshot(ROSTER, {"job-a": RESULT_A}), RATE, REPORT)


@pytest.mark.parametrize(
    ("rate", "report", "error"),
    [
        (b"49.00 50.00 51.00\n", REPORT, "survival rate"),
        (RATE, REPORT.replace(b"complete: 2", b"complete: 1"), "summary"),
        (RATE, b"\n".join(REPORT.splitlines()[:3] * 2 + REPORT.splitlines()[-3:]), "repeated job"),
        (RATE, REPORT.replace(b"Replacer 1", b"Replacer 0"), "recorded job"),
    ],
)
def test_complete_score_requires_matching_native_report(rate: bytes, report: bytes, error: str) -> None:
    with pytest.raises(ValueError, match=error):
        replay_terminal(Snapshot(ROSTER, RESULTS), rate, report)


def test_resume_preserves_full_specifications_and_prior_outcomes() -> None:
    initial = Snapshot(ROSTER, {"job-a": RESULT_A})
    final = Snapshot(ROSTER, RESULTS)
    assert final.preserves(initial)
    assert not Snapshot({"job-a": SPEC_B, "job-b": SPEC_B}, RESULTS).preserves(initial)
    changed_output = (*RESULT_A[:3], "changed")
    assert not Snapshot(ROSTER, {"job-a": changed_output, "job-b": RESULT_B}).preserves(initial)


def test_database_rejects_repeated_mutation_specifications(tmp_path: Path) -> None:
    path = tmp_path / "mutation.sqlite"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE work_items (job_id TEXT)")
        db.execute(
            "CREATE TABLE mutation_specs (job_id TEXT, module_path TEXT, operator_name TEXT, operator_args TEXT,"
            " occurrence INTEGER, start_pos_row INTEGER, start_pos_col INTEGER, end_pos_row INTEGER, end_pos_col INTEGER)"
        )
        db.execute(
            "CREATE TABLE work_results (job_id TEXT, worker_outcome TEXT, test_outcome TEXT, diff TEXT, output TEXT)"
        )
        db.execute("INSERT INTO work_items VALUES (?)", ("job-a",))
        db.executemany(
            "INSERT INTO mutation_specs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [("job-a", *SPEC_A), ("job-a", *SPEC_B)]
        )
    with pytest.raises(ValueError, match="inconsistent roster"):
        Snapshot.from_file(path)


def test_archive_rejects_incomplete_stage_sequence(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "missing-capture.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("stage-01/checkpoint.json", "{}")
    assert main([str(path)]) == 1
    assert "consecutive sequence" in capsys.readouterr().out
