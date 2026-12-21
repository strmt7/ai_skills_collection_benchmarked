"""Keep publisher observations and independently qualified test outcomes separate."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import grade_testeval_submission as grader
import pytest

CASE = "suite::test_observation"
METRICS = b"Syntax Correctness: 1\nExecutable Correctness: 1\nAverage Line Coverage: 1, Average Branch Coverage: 0.8\n"


def write_json(path: Path, payload: dict[str, Any]) -> bytes:
    content = json.dumps(payload, sort_keys=True).encode("utf-8")
    path.write_bytes(content)
    return content


def report(path: Path, content: bytes) -> dict[str, str]:
    path.write_bytes(content)
    return {"file": path.name, "sha256": hashlib.sha256(content).hexdigest()}


def junit(outcome: str = "", *, classname: str = "suite") -> bytes:
    tag = f"<{outcome}/>" if outcome else ""
    return (
        f'<testsuite tests="1" failures="{int(outcome == "failure")}" '
        f'errors="{int(outcome == "error")}" skipped="{int(outcome == "skipped")}">'
        f'<testcase classname="{classname}" name="test_observation">{tag}</testcase></testsuite>'
    ).encode("ascii")


@pytest.fixture
def evidence(tmp_path: Path) -> tuple[bytes, Path, dict[str, Any]]:
    source = {"commit_sha": "a" * 40, "dataset_sha256": "b" * 64, "evaluator_sha256": "c" * 64}
    programs = {"reference": "d" * 64, "constant-result": "e" * 64, "wrong-order": "f" * 64}
    suite = "1" * 64
    plan = write_json(
        tmp_path / "plan.json",
        {
            "schema_version": 1,
            "task_id": 83,
            "publisher": source,
            "programs": programs,
            "subject_suite_sha256": suite,
            "pytest_cases": [CASE],
        },
    )
    capture = {
        "schema_version": 1,
        "plan_sha256": hashlib.sha256(plan).hexdigest(),
        "publisher": {
            "termination": "completed",
            "exit_code": 0,
            "source": source,
            "subject_suite_sha256": suite,
            "stdout": report(tmp_path / "publisher.stdout", METRICS),
        },
        "variants": {
            name: {
                "program_sha256": sha,
                "subject_suite_sha256": suite,
                "termination": "completed",
                "exit_code": int(name == "constant-result"),
                "junit": report(tmp_path / f"{name}.xml", junit("failure" if name == "constant-result" else "")),
            }
            for name, sha in programs.items()
        },
    }
    capture_path = tmp_path / "capture.json"
    write_json(capture_path, capture)
    return plan, capture_path, capture


def test_grade_has_distinct_reach_reference_and_defect_outcomes(
    evidence: tuple[bytes, Path, dict[str, Any]],
) -> None:
    plan, capture, _ = evidence
    result = grader.grade(plan, capture)
    assert result["native_test_eval"] == {
        "status": "measured",
        "exit_code": 0,
        "metrics": {
            "syntax_correctness": 1,
            "executable_correctness": 1,
            "line_coverage": 1,
            "branch_coverage": 0.8,
        },
    }
    assert result["reference"]["status"] == "passed"
    assert result["defects"]["constant-result"]["status"] == "test_failed"
    assert result["defects"]["wrong-order"]["status"] == "passed"
    assert result["sensitivity"] == {"detected": 1, "survived": 1, "inconclusive": 0, "planned": 2}


@pytest.mark.parametrize("strict", [True, False])
def test_native_xpass_with_identical_suite(tmp_path: Path, strict: bool) -> None:
    (tmp_path / "_testeval_outcomes.py").write_bytes(grader.XPASS_PLUGIN)
    suite = tmp_path / "test_subject_01.py"
    suite.write_text(
        "import pytest\nfrom subject import value\n"
        f"@pytest.mark.xfail(value > 0, strict={strict}, reason='pending')\n"
        "def test_observation():\n    assert value >= 0\n"
        "def test_second():\n    assert value != 2\n",
        encoding="utf-8",
    )
    suite_digest = grader.sha256(suite.read_bytes())
    statuses = {}
    for label, value in (("reference", 0), ("unexpected", 1), ("mixed", 2), ("ordinary", -1)):
        program = tmp_path / "subject.py"
        program.write_bytes(f"value = {value}\n".encode())
        digest = grader.sha256(program.read_bytes())
        xml = tmp_path / f"{label}.xml"
        process = subprocess.run(
            [
                sys.executable,
                "-B",
                "-E",
                "-s",
                "-m",
                "pytest",
                "-q",
                "-c",
                os.devnull,
                "--rootdir=.",
                "--confcutdir=.",
                "-p",
                "no:cacheprovider",
                "-p",
                "_testeval_outcomes",
                f"--junitxml={xml.name}",
                suite.name,
            ],
            cwd=tmp_path,
            env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTEST_ADDOPTS": "", "PYTEST_PLUGINS": ""},
            capture_output=True,
            timeout=30,
            check=False,
        )
        assert process.returncode in (0, 1), (process.stdout, process.stderr)
        stage = {
            "program_sha256": digest,
            "subject_suite_sha256": grader.sha256(suite.read_bytes()),
            "termination": "completed",
            "exit_code": process.returncode,
            "junit": {"file": xml.name, "sha256": grader.sha256(xml.read_bytes())},
        }
        result, _ = grader.pytest_outcome(
            tmp_path,
            stage,
            digest,
            suite_digest,
            {"test_subject_01::test_observation", "test_subject_01::test_second"},
            require_plugin=True,
        )
        if label in ("unexpected", "mixed"):
            assert process.returncode == int(strict or label == "mixed")
            counts = result["counts"]
            assert counts["strict_xpasses" if strict else "non_strict_xpasses"] == 1
            assert counts["passed"] == int(not strict) + int(label != "mixed")
        statuses[label] = result["status"]
    assert statuses == {
        "reference": "passed",
        "unexpected": "pytest_unexpected_pass",
        "mixed": "pytest_unexpected_pass",
        "ordinary": "test_failed",
    }
    assert grader.sensitivity(statuses.pop("reference"), statuses) == {
        "detected": 1,
        "survived": 0,
        "inconclusive": 2,
        "planned": 3,
    }


@pytest.mark.parametrize("stage", ["reference", "constant-result"])
def test_strict_unexpected_pass_is_not_defect_evidence(
    evidence: tuple[bytes, Path, dict[str, Any]], stage: str
) -> None:
    plan, capture_path, capture = evidence
    raw = junit("failure").replace(b"<failure/>", b'<failure message="[XPASS(strict)] pending"/>')
    variant = capture["variants"][stage]
    variant["exit_code"] = 1
    variant["junit"] = report(capture_path.parent / "unexpected.xml", raw)
    write_json(capture_path, capture)
    result = grader.grade(plan, capture_path)
    outcome = result["reference"] if stage == "reference" else result["defects"][stage]
    assert outcome["status"] == "pytest_unexpected_pass"
    assert outcome["counts"]["failures"] == outcome["counts"]["strict_xpasses"] == 1
    assert result["native_test_eval"]["status"] == "measured"
    if stage == "reference":
        assert result["sensitivity"]["detected"] is None
    else:
        assert result["sensitivity"] == {"detected": 0, "survived": 1, "inconclusive": 1, "planned": 2}


@pytest.mark.parametrize(
    ("termination", "exit_code", "content", "expected"),
    [
        ("completed", 1, junit("error"), "pytest_case_error"),
        ("completed", 0, junit("skipped"), "pytest_case_skipped"),
        ("completed", 0, junit("failure"), "report_invalid"),
        ("completed", 1, junit("failure", classname="unexpected"), "report_invalid"),
        ("completed", 1, b"<malformed>", "report_invalid"),
        ("completed", 0, None, "report_missing"),
        ("completed", 5, None, "pytest_incomplete"),
        ("fixture_unavailable", None, None, "fixture_unavailable"),
        ("setup_failed", None, None, "setup_failed"),
        ("timed_out", None, junit("failure"), "timed_out"),
        ("interrupted", 2, None, "interrupted"),
    ],
)
def test_inconclusive_cases_are_never_detected_or_silently_dropped(
    evidence: tuple[bytes, Path, dict[str, Any]],
    termination: str,
    exit_code: int | None,
    content: bytes | None,
    expected: str,
) -> None:
    plan, capture_path, capture = evidence
    variant = capture["variants"]["constant-result"]
    variant["termination"], variant["exit_code"] = termination, exit_code
    variant["junit"] = report(capture_path.parent / "new.xml", content) if content is not None else None
    if termination == "fixture_unavailable":
        variant["program_sha256"] = None
    write_json(capture_path, capture)
    result = grader.grade(plan, capture_path)
    assert result["defects"]["constant-result"]["status"] == expected
    assert result["sensitivity"] == {"detected": 0, "survived": 1, "inconclusive": 1, "planned": 2}


def test_reference_failure_keeps_diagnostics_but_prevents_sensitivity_measurement(
    evidence: tuple[bytes, Path, dict[str, Any]],
) -> None:
    plan, capture_path, capture = evidence
    ref = capture["variants"]["reference"]
    ref["junit"] = report(capture_path.parent / "reference.xml", junit("failure"))
    ref["exit_code"] = 1
    write_json(capture_path, capture)
    result = grader.grade(plan, capture_path)
    assert result["reference"]["status"] == "test_failed"
    assert result["native_test_eval"]["status"] == "measured"
    assert result["defects"]["constant-result"]["status"] == "test_failed"
    assert result["sensitivity"] == {"detected": None, "survived": None, "inconclusive": None, "planned": 2}


def test_publisher_failure_preserves_valid_independent_results(
    evidence: tuple[bytes, Path, dict[str, Any]],
) -> None:
    plan, capture_path, capture = evidence
    capture["publisher"]["stdout"] = report(capture_path.parent / "publisher.stdout", b"Unexpected terminal output")
    write_json(capture_path, capture)
    result = grader.grade(plan, capture_path)
    assert result["native_test_eval"] == {"status": "report_invalid", "exit_code": 0, "metrics": None}
    assert result["sensitivity"]["detected"] == 1


@pytest.mark.parametrize("field", ["plan", "suite", "variant", "stream", "source", "program", "exit"])
def test_refuses_evidence_that_has_drifted_from_its_experimental_inputs(
    evidence: tuple[bytes, Path, dict[str, Any]], field: str
) -> None:
    plan, capture_path, capture = evidence
    if field == "plan":
        plan += b" "
    elif field == "suite":
        capture["variants"]["reference"]["subject_suite_sha256"] = "2" * 64
    elif field == "variant":
        del capture["variants"]["constant-result"]
    elif field == "stream":
        (capture_path.parent / "reference.xml").write_bytes(junit("failure"))
    elif field == "source":
        capture["publisher"]["source"]["evaluator_sha256"] = "2" * 64
    elif field == "program":
        capture["variants"]["reference"]["program_sha256"] = "2" * 64
    else:
        capture["variants"]["reference"]["exit_code"] = False
    write_json(capture_path, capture)
    with pytest.raises(ValueError, match="(?i)plan|capture|bytes changed|native exit"):
        grader.grade(plan, capture_path)


def test_plugin_identity_and_missing_case_evidence(evidence, tmp_path, capsys):
    plan, path, capture = evidence
    plan_path = tmp_path / "input.json"
    plan_path.write_bytes(plan)
    assert grader.main(["--plan", str(plan_path), "--capture", str(path), "--require-plugin"]) == 1
    assert "plugin identity" in capsys.readouterr().err
    capture["pytest_plugin_sha256"] = "0" * 64
    write_json(path, capture)
    with pytest.raises(ValueError, match="plugin identity"):
        grader.grade(plan, path)
    capture["pytest_plugin_sha256"] = grader.sha256(grader.XPASS_PLUGIN)
    write_json(path, capture)
    result = grader.grade(plan, path)
    assert result["reference"]["status"] == "report_invalid"
    assert result["sensitivity"]["detected"] is None


def test_check_mode_recomputes_stored_result(
    tmp_path: Path, evidence: tuple[bytes, Path, dict[str, Any]], capsys: pytest.CaptureFixture[str]
) -> None:
    plan, capture, _ = evidence
    expected = tmp_path / "grade.json"
    result = grader.grade(plan, capture)
    argv = ["--plan", str(tmp_path / "plan.json"), "--capture", str(capture)]
    assert grader.main(argv) == 0
    expected.write_text(capsys.readouterr().out, encoding="utf-8")
    argv.extend(["--check", str(expected)])
    assert grader.main(argv) == 0
    assert json.loads(capsys.readouterr().out)["result"] == result
    result["task_id"] = -1
    old = write_json(expected, {"ok": True, "result": result})
    assert grader.main(argv) == 1
    assert "differs" in json.loads(capsys.readouterr().err)["error"]
    assert expected.read_bytes() == old


@pytest.mark.parametrize("fails", [True, False])
def test_order_drift_cannot_establish_detection_or_survival(evidence, fails):
    plan_bytes, path, capture = evidence
    plan = json.loads(plan_bytes)
    plan["pytest_cases"] = ["suite::test_a", "suite::test_z"]
    plan_bytes = write_json(path.parent / "plan.json", plan)
    capture["plan_sha256"] = grader.sha256(plan_bytes)
    for name, stage in capture["variants"].items():
        reordered = name == "wrong-order"
        failure = name == "constant-result" or (reordered and fails)
        stage["exit_code"] = int(failure)
        names = ["a", "z"] if reordered else ["z", "a"]
        rows = "".join(
            f'<testcase classname="suite" name="test_{key}">'
            + ("<failure/>" if key == "a" and failure else "")
            + "</testcase>"
            for key in names
        )
        xml = f'<testsuite tests="2" errors="0" failures="{int(failure)}" skipped="0">{rows}</testsuite>'
        stage["junit"] = report(path.parent / f"{name}.xml", xml.encode())
    write_json(path, capture)
    result = grader.grade(plan_bytes, path)
    assert result["reference"]["status"] == "passed"
    assert result["defects"]["constant-result"]["status"] == "test_failed"
    changed = result["defects"]["wrong-order"]
    assert changed["status"] == "pytest_order_mismatch"
    assert changed["counts"]["failures"] == int(fails)
    assert result["sensitivity"] == {"detected": 1, "survived": 0, "inconclusive": 1, "planned": 2}
    assert result["native_test_eval"]["metrics"]["line_coverage"] == 1
