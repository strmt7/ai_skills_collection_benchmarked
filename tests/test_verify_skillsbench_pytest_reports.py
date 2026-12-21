from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path

import pytest
from verify_skillsbench_pytest_reports import MAX_REPORT_BYTES, _grouped_outcomes, main, verify_reports

NODE_IDS = (
    "test_metrics.py::test_total[empty - document]",
    "test_metrics.py::test_total[one]",
    "test_metrics.py::test_summary",
)
INVENTORY = hashlib.sha256("\n".join(NODE_IDS).encode()).hexdigest()


@pytest.mark.parametrize("width", [2, 3])
def test_grouping_matches_native_reporter_across_all_ordered_outcomes(width):
    evidence = Path(__file__).resolve().parents[1] / "artifacts/research/2026-12-18/ctrf-outcomes/observations.json"
    observed = json.loads(evidence.read_bytes())[str(width)]
    labels = {"P": "passed", "F": "failed", "S": "skipped", "E": "error"}
    cases = {}
    for sequence in itertools.product(labels, repeat=width):
        name = "test_matrix.py::test_" + "".join(sequence)
        for suffix, code in zip("abc"[:width], sequence, strict=True):
            cases[f"{name}[{suffix}]"] = labels[code]
    assert hashlib.sha256("\n".join(cases).encode()).hexdigest() == observed["ordered_node_ids_sha256"]
    expected = {"test_matrix.py::test_" + k: v for k, v in observed["outcomes"].items()}
    assert _grouped_outcomes(cases) == expected


def test_interleaved_parameter_groups_retain_independent_outcomes():
    cases = {"a[1]": "skipped", "b[1]": "passed", "a[2]": "failed", "b[2]": "error"}
    assert _grouped_outcomes(cases) == {"a": "skipped", "b": "failed"}


@pytest.fixture
def reports():
    pytest_output = (
        "platform linux -- Python 3.12.8, pytest-8.3.4, pluggy-1.7.0 -- /tmp/grader/bin/python\n"
        "rootdir: /verifier\n"
        "plugins: json-ctrf-0.3.6\n"
        "collecting ... collected 3 items\n"
        f"../verifier/{NODE_IDS[0]} FAILED [ 33%]\n"
        f"../verifier/{NODE_IDS[1]} PASSED [ 66%]\n"
        f"../verifier/{NODE_IDS[2]} PASSED [100%]\n"
        "================ short test summary info ================\n"
        f"PASSED ../verifier/{NODE_IDS[1]}\n"
        f"PASSED ../verifier/{NODE_IDS[2]}\n"
        f"FAILED ../verifier/{NODE_IDS[0]} - AssertionError\n"
        "================ 1 failed, 2 passed in 0.10s ================\n"
    )
    ctrf = {
        "results": {
            "tool": {"name": "pytest", "version": "8.3.4"},
            "summary": {"tests": 2, "passed": 1, "failed": 1, "skipped": 0, "pending": 0, "other": 0},
            "tests": [
                {"name": "test_metrics.py::test_total", "status": "failed"},
                {"name": "test_metrics.py::test_summary", "status": "passed"},
            ],
        }
    }
    return {
        "ctrf": json.dumps(ctrf).encode(),
        "pytest_output": pytest_output.encode(),
        "reward": b"0.5\n",
        "expected_node_ids_sha256": INVENTORY,
        "pytest_version": "8.3.4",
    }


def test_later_pass_does_not_erase_a_parameter_failure(reports):
    result = verify_reports(**reports)
    assert result["official_grouped_reward"] == 0.5
    assert result["ctrf"] == {"tests": 2, "passed": 1, "failed": 1}
    assert result["pytest"] == {"tests": 3, "passed": 2, "failed": 1}
    assert result["ordered_node_ids_sha256"] == INVENTORY
    assert result["report_sha256"]["ctrf"] == hashlib.sha256(reports["ctrf"]).hexdigest()


@pytest.mark.parametrize(
    "key,replacement,message",
    [
        ("expected_node_ids_sha256", "0" * 64, "frozen digest"),
        ("pytest_version", "8.4.0", "declared verifier profile"),
        ("reward", b"0.667\n", "grouped result"),
        ("reward", b"NaN\n", "malformed"),
        ("ctrf", b"", "empty"),
        ("ctrf", b"x" * (MAX_REPORT_BYTES + 1), "size bound"),
    ],
)
def test_unbound_or_invalid_evidence_stays_unscored(reports, key, replacement, message):
    reports[key] = replacement
    with pytest.raises(ValueError, match=message):
        verify_reports(**reports)


@pytest.mark.parametrize(
    "old,replacement,message",
    [
        (b"collected 3", b"collected 4", "inventory is incomplete"),
        (b"rootdir:", b"=== 1 failed in 0.1s ===\nrootdir:", "terminal summary"),
        (b"rootdir:", b"collecting ... collected 4 items / 1 deselected\nrootdir:", "collection"),
        (b"[ 66%]", b"[ 33%]", "progress percentage"),
        (b"[100%]", b"[101%]", "progress percentage"),
        (b"[100%]", b"[100%]\n../verifier/extra.py::test_other FAILED [???]", "malformed progress"),
        (b"PASSED ../verifier/", b"FAILED ../verifier/missing\nPASSED ../verifier/", "invalid or ambiguous"),
        (b"PASSED ../verifier/", b"SKIPPED [0] ../verifier/extra.py:1: bad\nPASSED ../verifier/", "malformed"),
        (b"1 failed, 2 passed", b"3 passed", "terminal counts disagree"),
        (b"================ short test summary info", b"================ interrupted", "terminal summary"),
        (b"FAILED ../verifier/test_metrics.py", b"PASSED ../verifier/test_metrics.py", "short summary disagree"),
    ],
)
def test_rejects_incomplete_or_contradictory_native_pytest(reports, old, replacement, message):
    reports["pytest_output"] = reports["pytest_output"].replace(old, replacement)
    with pytest.raises(ValueError, match=message):
        verify_reports(**reports)


def test_rejects_progress_before_collection(reports):
    lines = reports["pytest_output"].splitlines(keepends=True)
    index = lines.index(b"collecting ... collected 3 items\n")
    lines[index], lines[index + 1] = lines[index + 1], lines[index]
    reports["pytest_output"] = b"".join(lines)
    with pytest.raises(ValueError, match="before collection"):
        verify_reports(**reports)


def test_rejects_consistent_report_using_wrong_group_reducer(reports):
    ctrf = json.loads(reports["ctrf"])
    ctrf["results"]["tests"][0]["status"] = "passed"
    ctrf["results"]["summary"].update(passed=2, failed=0)
    reports.update(ctrf=json.dumps(ctrf).encode(), reward=b"1.0\n")
    with pytest.raises(ValueError, match="grouped outcomes"):
        verify_reports(**reports)


def test_rejects_duplicate_ctrf_names_even_with_matching_count(reports):
    ctrf = json.loads(reports["ctrf"])
    ctrf["results"]["tests"][1]["name"] = ctrf["results"]["tests"][0]["name"]
    reports["ctrf"] = json.dumps(ctrf).encode()
    with pytest.raises(ValueError, match="duplicate"):
        verify_reports(**reports)


def test_exit_zero_and_reward_alone_cannot_be_scored(tmp_path, capsys):
    reward = tmp_path / "reward.txt"
    reward.write_bytes(b"0\n")
    code = main(
        [
            "--reward",
            str(reward),
            "--pytest-output",
            str(tmp_path / "pytest_output.txt"),
            "--ctrf",
            str(tmp_path / "ctrf.json"),
            "--expected-node-ids-sha256",
            INVENTORY,
            "--pytest-version",
            "8.3.4",
        ]
    )
    result = json.loads(capsys.readouterr().out)
    assert code == 2
    assert result["status"] == "unscored"
    assert "official_grouped_reward" not in result


@pytest.fixture
def missing_submission_reports(reports):
    pytest_output = (
        "platform linux -- Python 3.12.8, pytest-8.3.4, pluggy-1.7.0 -- /tmp/grader/bin/python\n"
        "rootdir: /verifier\n"
        "plugins: json-ctrf-0.3.6\n"
        "collecting ... collected 3 items\n"
        f"../verifier/{NODE_IDS[0]} ERROR [ 33%]\n"
        f"../verifier/{NODE_IDS[1]} ERROR [ 66%]\n"
        f"../verifier/{NODE_IDS[2]} SKIPPED (artifact missing) [100%]\n"
        "================ short test summary info ================\n"
        "SKIPPED [1] ../verifier/test_metrics.py:24: artifact missing\n"
        f"ERROR ../verifier/{NODE_IDS[0]} - FileNotFoundError\n"
        f"ERROR ../verifier/{NODE_IDS[1]}\n"
        "================ 1 skipped, 2 errors in 0.10s ================\n"
    )
    ctrf = json.loads(reports["ctrf"])
    ctrf["results"]["summary"].update(passed=0, failed=1, skipped=1)
    ctrf["results"]["tests"][0]["status"] = "failed"
    ctrf["results"]["tests"][1]["status"] = "skipped"
    return {**reports, "ctrf": json.dumps(ctrf).encode(), "pytest_output": pytest_output.encode(), "reward": b"0.0\n"}


def test_native_zero_keeps_individual_errors_and_skips(missing_submission_reports):
    result = verify_reports(**missing_submission_reports)
    assert result["official_grouped_reward"] == 0.0
    assert result["ctrf"] == {"tests": 2, "passed": 0, "failed": 1, "skipped": 1}
    assert result["pytest"] == {"tests": 3, "passed": 0, "failed": 0, "errors": 2, "skipped": 1}
    assert result["ordered_node_ids_sha256"] == INVENTORY


@pytest.mark.parametrize(
    "old,replacement,message",
    [
        (b"SKIPPED [1]", b"SKIPPED [2]", "grouped skips disagree"),
        (b"test_metrics.py:24:", b"test_others.py:24:", "grouped skips disagree"),
        (b"1 skipped, 2 errors", b"1 skipped, 1 error", "terminal counts disagree"),
        (b"ERROR ../verifier/test_metrics.py", b"FAILED ../verifier/test_metrics.py", "short summary disagree"),
    ],
)
def test_rejects_contradictory_errors_and_skips(missing_submission_reports, old, replacement, message):
    missing_submission_reports["pytest_output"] = missing_submission_reports["pytest_output"].replace(
        old, replacement, 1
    )
    with pytest.raises(ValueError, match=message):
        verify_reports(**missing_submission_reports)


def test_grouped_report_cannot_convert_an_individual_skip_to_a_failure(missing_submission_reports):
    ctrf = json.loads(missing_submission_reports["ctrf"])
    ctrf["results"]["tests"][1]["status"] = "failed"
    ctrf["results"]["summary"].update(failed=2, skipped=0)
    missing_submission_reports["ctrf"] = json.dumps(ctrf).encode()
    with pytest.raises(ValueError, match="grouped outcomes"):
        verify_reports(**missing_submission_reports)
