"""Exercise arithmetic and schedule checks without running a model."""

from __future__ import annotations

import json

import pytest
import summarize_testeval_pilot as pilot
from grade_testeval_submission import sha256


@pytest.fixture
def report():
    _, profile, selection = pilot.load_profile()
    rows = []
    for task in selection["selected"]:
        i = task["task_num"]
        for condition in task["condition_order"]:
            rows.append(
                dict(
                    task_id=i,
                    condition=condition,
                    request_sha256=sha256(f"{i}/{condition}".encode()),
                    task_plan_sha256=sha256(str(i).encode()),
                    capture_sha256=sha256(b"same suite"),
                    reference="passed",
                    defects=["test_failed", "test_failed"],
                    publisher="measured",
                    finish_reason="stop",
                    metrics=dict.fromkeys(pilot.METRICS, 0.5),
                    prompt_tokens=30 if condition == "collection" else 10,
                    generated_tokens=5,
                )
            )
    return {"selection_sha256": profile["selection_sha256"], "observations": rows}


def test_paired_results_include_non_measurements_and_cost(report):
    by_arm = {arm: [r for r in report["observations"] if r["condition"] == arm] for arm in pilot.CONDITIONS}
    by_arm["collection"][0].update(reference="test_failed", finish_reason="length")
    by_arm["default"][1]["defects"][0] = "passed"
    by_arm["karpathy"][0]["reference"] = "test_failed"
    by_arm["karpathy"][1]["defects"][0] = "interrupted"
    by_arm["collection"][2]["reference"] = "pytest_incomplete"
    by_arm["collection"][3].update(publisher="publisher_failed", metrics=None)
    by_arm["collection"][4]["metrics"]["branch_coverage"] = 0
    result = pilot.summarize(report)
    assert result["collection_vs"] == {
        "default": dict(wins=1, losses=1, ties=9, unresolved=1),
        "karpathy": dict(wins=0, losses=0, ties=10, unresolved=2),
    }
    candidate = result["arms"]["collection"]
    assert candidate["attempts"] == 12
    assert candidate["output_limit"] == 1
    assert candidate["reference_passed"] == candidate["detected_both"] == 10
    assert candidate["unresolved"] == 1
    assert candidate["publisher_measured"] == 11
    assert candidate["publisher_means"]["branch_coverage"] == pytest.approx(5 / 11)
    assert candidate["prompt_tokens"] == 360
    assert candidate["generated_tokens"] == 60


@pytest.mark.parametrize(
    "change",
    [
        {"metrics": None},
        {"metrics": dict.fromkeys(pilot.METRICS, True)},
        {"metrics": dict.fromkeys(pilot.METRICS, float("nan"))},
        {"publisher": "timed_out"},
        {"prompt_tokens": 0},
        {"generated_tokens": True},
        {"defects": []},
        {"task_plan_sha256": "a" * 64},
        {"capture_sha256": None},
        {"task_id": 2932.0},
        {"reference": None},
        {"finish_reason": "error"},
        {"defects": ["unknown", "passed"]},
        {"publisher": "invalid", "metrics": None},
        {"raw_private_data": "private"},
    ],
)
def test_bad_row_invalidates_report(report, change):
    report["observations"][0].update(change)
    with pytest.raises(ValueError):
        pilot.summarize(report)


@pytest.mark.parametrize("case", ["order", "dropped", "duplicate", "selection", "shared_plan"])
def test_assignment_mismatch(report, case):
    rows = report["observations"]
    if case == "order":
        rows[0], rows[1] = rows[1], rows[0]
    elif case == "dropped":
        rows.pop()
    elif case == "duplicate":
        rows[0]["request_sha256"] = rows[1]["request_sha256"]
    elif case == "selection":
        report["selection_sha256"] = "a" * 64
    else:
        for row in rows[:3]:
            row["task_plan_sha256"] = rows[3]["task_plan_sha256"]
    with pytest.raises(ValueError):
        pilot.summarize(report)


def test_cli_separates_no_measurement_from_zero(report, tmp_path, capsys):
    path = tmp_path / "private.json"
    for row in report["observations"]:
        row.update(publisher="report_missing", metrics=None)
    path.write_text(json.dumps(report), encoding="utf-8")
    assert pilot.main([str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["arms"]["default"]["publisher_means"] is None
    path.write_bytes(b'{"private": 1, "private": 2}')
    assert pilot.main([str(path)]) == 1
    error = capsys.readouterr().out
    assert json.loads(error)["ok"] is False
    assert "private" not in error


def test_publisher_execution_can_disagree_with_assertions(report):
    rows = [r for r in report["observations"] if r["condition"] == "default"]
    for row, status in zip(rows[:3], ("passed", "test_failed", "pytest_incomplete"), strict=True):
        row["reference"] = status
        row["metrics"]["executable_correctness"] = 1.0
    rows[3].update(publisher="publisher_failed", metrics=None)
    result = pilot.summarize(report)
    assert result["selection_sha256"] == report["selection_sha256"]
    baseline = result["arms"]["default"]
    assert baseline["reference_statuses"] == {"passed": 10, "test_failed": 1, "pytest_incomplete": 1}
    assert baseline["reference_when_publisher_executable"] == {"passed": 1, "test_failed": 1, "pytest_incomplete": 1}


def follow_up(report):
    updated = json.loads(json.dumps(report))
    for row in updated["observations"]:
        row["request_sha256"] = sha256(row["request_sha256"].encode())
        row["generated_tokens"] = 10
    return updated


def test_two_turn_counts_charge_both_and_keep_regressions(report, tmp_path, capsys):
    final = follow_up(report)
    old = [row for row in report["observations"] if row["condition"] == "collection"]
    new = [row for row in final["observations"] if row["condition"] == "collection"]
    old[0]["reference"] = "test_failed"
    new[1]["defects"][0] = "passed"
    new[2]["reference"] = "pytest_incomplete"
    paths = [tmp_path / "first.json", tmp_path / "final.json"]
    for path, data in zip(paths, (report, final), strict=True):
        path.write_bytes(json.dumps(data).encode())
    assert pilot.main([str(paths[1]), "--first-turn", str(paths[0])]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["combined_tokens"] == {"collection": 900, "default": 420, "karpathy": 420}
    assert result["primary_changes"]["collection"] == {"gained": 1, "lost": 1, "unresolved": 1, "unchanged": 9}
    assert result["first"]["arms"]["collection"]["detected_both"] == 11
    assert result["final"]["arms"]["collection"]["detected_both"] == 10


def test_two_turn_rejects_repeated_request_or_changed_grader(report):
    with pytest.raises(ValueError, match="new request"):
        pilot.two_turn_summary(report, report)
    revised = follow_up(report)
    for row in revised["observations"][:3]:
        row["task_plan_sha256"] = "a" * 64
    with pytest.raises(ValueError, match="same grading plan"):
        pilot.two_turn_summary(report, revised)
