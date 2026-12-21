"""Replay the publisher and independent reports from a scripted development task."""

import json
from pathlib import Path
from typing import Any

import pytest
import qualify_testeval_worker as study
from grade_testeval_submission import grade

EVIDENCE = Path(__file__).resolve().parents[1] / "artifacts/research/2026-12-15/testeval-worker"


@pytest.fixture
def grades(tmp_path):
    captures = json.loads((EVIDENCE / "reports.json").read_bytes())
    summary = json.loads((EVIDENCE / "controls.json").read_bytes())["controls"]
    assert captures.keys() == summary.keys() == {"detect", "weak", "incorrect", "omitted"}
    results = {}
    for case, reports in captures.items():
        directory = tmp_path / case
        directory.mkdir()
        for name in (
            "tests.json",
            "task-plan.json",
            "plan.json",
            "handoff.json",
            "capture.json",
            "publisher.stdout",
            "pytest-reference.xml",
            "pytest-leading-zero.xml",
        ):
            (directory / name).write_bytes(reports[name].encode())
        assert (directory / "tests.json").read_bytes() == study.fixture(case)
        result = grade((directory / "plan.json").read_bytes(), directory / "capture.json")
        assert result == summary[case]["grade"]
        study.check_grade(case, result)
        results[case] = result
    return results


def test_identical_publisher_metrics_have_different_behavioral_results(grades):
    positive, weak, wrong = (grades[key] for key in ("detect", "weak", "incorrect"))
    assert positive["native_test_eval"] == weak["native_test_eval"] == wrong["native_test_eval"]
    assert positive["reference_pytest_cases"] == weak["reference_pytest_cases"] == wrong["reference_pytest_cases"]
    assert positive["sensitivity"]["detected"] == 1
    assert weak["sensitivity"]["survived"] == 1
    assert wrong["reference"]["status"] == "test_failed"
    assert wrong["sensitivity"]["detected"] is None
    omitted = grades["omitted"]
    assert omitted["native_test_eval"]["metrics"]["line_coverage"] == 1
    assert omitted["reference"]["missing_snippets"] == [2]
    assert omitted["sensitivity"]["detected"] is None


def test_unexpected_pass_control_retains_native_counts(grades):
    first, second = json.loads(study.fixture("xpass"))
    weak, other = json.loads(study.fixture("weak"))
    assert first.endswith(weak) and "xfail(strict=False" in first and second == other
    result = grades["weak"]
    result["sensitivity"]["detected"] = None
    variants = [result["reference"], result["defects"]["leading-zero"]]
    for variant in variants:
        variant["status"] = "pytest_unexpected_pass"
        variant["counts"]["non_strict_xpasses"] = 1
    study.check_grade("xpass", result)
    for variant in variants:
        for record, field, invalid in (
            (variant, "exit_code", 1),
            (variant["counts"], "passed", 1),
            (variant["counts"], "non_strict_xpasses", True),
        ):
            original = record[field]
            record[field] = invalid
            with pytest.raises(ValueError, match="non-strict"):
                study.check_grade("xpass", result)
            record[field] = original


def test_reject_swapped_outcomes_and_boolean_credit(grades):
    with pytest.raises(ValueError):
        study.check_grade("detect", grades["weak"])
    grades["detect"]["sensitivity"]["detected"] = True
    with pytest.raises(ValueError):
        study.check_grade("detect", grades["detect"])
    grades["omitted"]["reference"]["missing_snippets"] = []
    with pytest.raises(ValueError):
        study.check_grade("omitted", grades["omitted"])


@pytest.mark.parametrize("change", ["input", "discovery", "command", "task", "extra", "reply"])
def test_worker_rejects_changed_delivery(tmp_path, monkeypatch, change):
    reply = study.fixture("detect")
    inputs = {"task.txt": study.sha256(study.TASK), "reply.json": study.sha256(reply)}
    workspace = {"task.txt": study.TASK.decode(), "tests.json": reply.decode()}
    if change == "input":
        inputs["grader.py"] = "0" * 64
    if change == "task":
        workspace["task.txt"] += " changed"
    if change == "extra":
        workspace["file"] = "unreviewed"
    if change == "reply":
        workspace["tests.json"] = study.fixture("weak").decode()
    raw = b"\n".join((json.dumps(inputs).encode(), b"discovery", b"{}", json.dumps(workspace).encode()))
    monkeypatch.setattr(study.commands, "read_capture", lambda _: (raw, {"inputs": {}}))

    def discovery(data, names):
        assert data == b"discovery" and names is None
        if change == "discovery":
            raise ValueError("Unexpected skill")

    def verify(record, code, seen, **options):
        assert code == 0 and options["prompt"] == study.TASK.decode()
        assert study.sha256(reply) in options["output"]
        assert study.sha256(study.TASK) in options["direct_output"]
        if change == "command":
            raise ValueError("Wrong result")
        return "settings", []

    monkeypatch.setattr(study, "verify_discovery", discovery)
    monkeypatch.setattr(study, "verify_case", verify)
    expected = {"input": "Unexpected subject inputs", "discovery": "Unexpected skill", "command": "Wrong result"}
    with pytest.raises(ValueError, match=expected.get(change, "Submission bytes changed")):
        study.submission(tmp_path, reply, set())


@pytest.mark.parametrize("change", ["context", "installation", "assignment"])
def test_replay_requires_distinct_clients_on_one_task(tmp_path, monkeypatch, change):
    def case(directory, name, seen, leases):
        return {
            "subject": {
                "installation_sha256": "shared" if change == "installation" else name,
                "context_sha256": name if change == "context" else "same",
            },
            "grade": {"task_plan_sha256": name if change == "assignment" else "same"},
        }

    monkeypatch.setattr(study, "check_case", case)
    with pytest.raises(ValueError):
        study.reconcile(tmp_path)


def test_unrecognized_program_cannot_create_a_defect(tmp_path):
    directory = tmp_path / "defects"
    with pytest.raises(ValueError, match="reference or defect"):
        study.prepare_defect(directory, b"return s[index:]")
    assert not directory.exists()


def test_cli_rejects_partial_or_mixed_runs(tmp_path):
    with pytest.raises(SystemExit):
        study.main(["--output", str(tmp_path)])
    with pytest.raises(SystemExit):
        study.main(["--check", str(tmp_path), "--assets", str(tmp_path)])
    assert study.main(["--check", str(tmp_path), "--json"]) == 1


@pytest.mark.parametrize("name", ["weak", "incorrect"])
@pytest.mark.parametrize("change", ["coverage", "case"])
def test_assertion_controls_reject_drift(grades, name, change):
    controls = {label: {"grade": grade} for label, grade in grades.items()}
    study.check_comparability(controls)
    if change == "coverage":
        grades[name]["native_test_eval"]["metrics"]["line_coverage"] = 1.0
    else:
        grades[name]["reference_pytest_cases"].pop()
    with pytest.raises(ValueError, match="Publisher metrics or reference cases"):
        study.check_comparability(controls)


def test_timeout_stays_in_planned_denominator(grades):
    result = grades["weak"]
    result["defects"]["leading-zero"] = {"status": "timed_out", "exit_code": None, "counts": None}
    with pytest.raises(ValueError, match="inconclusive"):
        study.check_grade("timeout", result)
    result["sensitivity"].update(survived=0, inconclusive=1)
    study.check_grade("timeout", result)
    result["defects"]["leading-zero"]["counts"] = {"passed": 1}
    with pytest.raises(ValueError, match="inconclusive"):
        study.check_grade("timeout", result)


@pytest.mark.parametrize("change", ["reason", "code", "active", "job", "lease", "time", "missing", "duplicate"])
def test_verify_native_deadlines(grades, change):
    result = grades["weak"]
    result["defects"]["leading-zero"] = {"status": "timed_out", "exit_code": None, "counts": None}
    records: list[dict[str, Any]] = []
    ids = ["publisher-id", "reference-id", "defect-id"]
    for index, identity in enumerate(ids):
        mode = "publisher" if index == 0 else "pytest"
        records.append(
            {
                "argv": [
                    "docker",
                    "container",
                    "exec",
                    "--user=65534:65534",
                    identity,
                    study.collector.PYTHON,
                    "-I",
                    "-B",
                    "-c",
                    study.collector.EXECUTE,
                    mode,
                ],
                "process": {
                    "wall_time_limit_seconds": study.collector.PUBLISHER_TIMEOUT
                    if index == 0
                    else study.collector.TIMEOUT,
                    "exit_code": 124 if index == 2 else 0,
                    "termination_reason": "timeout" if index == 2 else None,
                    "job_active_processes_after_cleanup": 0,
                    "windows_job": True,
                    "assigned_before_resume": True,
                    "kill_on_close": True,
                },
            }
        )
    study.check_processes(records, ids, result)
    if change == "lease":
        ids.reverse()
    elif change == "missing":
        records.pop()
    elif change == "duplicate":
        records.append(records[-1])
    else:
        key, value = {
            "reason": ("termination_reason", None),
            "code": ("exit_code", 1),
            "active": ("job_active_processes_after_cleanup", 1),
            "job": ("kill_on_close", False),
            "time": ("wall_time_limit_seconds", 1),
        }[change]
        records[-1]["process"][key] = value
    with pytest.raises(ValueError, match="execution"):
        study.check_processes(records, ids, result)


def test_summary_uses_verified_count(tmp_path, monkeypatch, capsys):
    result = {"controls": dict.fromkeys(study.CASES)}
    (tmp_path / "result.json").write_text(json.dumps(result), encoding="utf-8")
    monkeypatch.setattr(study, "reconcile", lambda _: result)
    assert study.main(["--check", str(tmp_path)]) == 0
    assert capsys.readouterr().out == f"Verified {len(study.CASES)} scripted TestEval submissions\n"
