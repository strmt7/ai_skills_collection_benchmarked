"""Verify the three-condition chart against independent inputs."""

from xml.etree import ElementTree

import pytest
import render_multi_task_chart as chart
from _trial_summary import aggregate

from tests.test_summarize_multi_task_trials import three_condition_report


def fixture():
    passed, failed = "task_passed", "task_failed"
    row, definitions = three_condition_report("a", [passed, failed], [passed, "timed_out"], [passed, failed])
    return {**aggregate([row], [definitions]), "plan_sha256": "a" * 64}


def test_joint_chart_shows_task_counts_and_rejects_an_invented_lead():
    report = fixture()
    root = ElementTree.fromstring(chart.render_joint_svg(report))
    labels = [node.text for node in root.findall(".//{*}text")]
    assert "Strictly best" in labels and "Tied for best" in labels and "Below best" in labels
    assert "candidate — strictly best on 0 to 1 tasks" in root.findtext("{*}desc", "")
    report["joint_outcomes"]["task_pass_rates"]["candidate"]["strictly_best"]["lower"] = 1
    with pytest.raises(ValueError, match="Joint outcomes"):
        chart.render_joint_svg(report)


def test_chart_preserves_unknowns_and_describes_the_graph():
    report = fixture()
    svg = chart.render_joint_svg(report)
    assert svg == chart.render_joint_svg(report)
    root = ElementTree.fromstring(svg)
    assert root.get("role") == "img"
    assert root.get("aria-labelledby") == "title description"
    description = root.findtext("{*}desc")
    assert description and "default, candidate, karpathy" in description
    assert "1 × Pass / Pass / Pass" in description
    assert "Fail / Unscored / Fail" in description
    assert "0 to 1/2" in description
    assert "Unscored" in [node.text for node in root.findall(".//{*}text")]


@pytest.mark.parametrize("change", ["claim", "order", "count", "bounds", "attempt", "duplicate", "task", "status"])
def test_joint_chart_refuses_inconsistent_evidence(change):
    report = fixture()
    joint = report["joint_outcomes"]
    if change == "claim":
        report["quality_superiority_established"] = True
    elif change == "order":
        joint["condition_order"].reverse()
    elif change == "count":
        joint["pooled_block_counts"]["PPP"] = True
    elif change == "bounds":
        joint["equal_task_weight"]["candidate"]["only_pass"]["upper"]["numerator"] = 0
    elif change == "attempt":
        report["tasks"][0]["attempts"][0]["status"] = "task_failed"
    elif change == "duplicate":
        report["tasks"][0]["attempts"].append(report["tasks"][0]["attempts"][0])
    elif change == "status":
        report["tasks"][0]["attempt_status_counts"]["candidate"]["timed_out"] = 0
    else:
        report["task_count"] = 2
    with pytest.raises(ValueError):
        chart.render_joint_svg(report)


def test_cli_checks_exact_bytes_and_does_not_project_a_baseline(tmp_path, monkeypatch):
    monkeypatch.setattr(chart, "run_plan", lambda path: fixture())
    out = tmp_path / "joint.svg"
    args = ["--view", "joint", "--plan", "fixture", "--output", str(out)]
    assert chart.main(args) == 0
    assert chart.main([*args, "--check"]) == 0
    out.write_bytes(b"edited")
    assert chart.main([*args, "--check"]) == 1
    assert chart.main([*args, "--baseline", "karpathy"]) == 1
    assert out.read_bytes() == b"edited"


def test_long_fractions_round_outward_and_preserve_exact_text():
    from fractions import Fraction

    sizes = [11, 13, 17, 19, 23]
    tasks = []
    for size in sizes:
        failed = ["task_failed"] * size
        candidate = ["task_passed", "timed_out", *failed[2:]]
        task, definitions = three_condition_report(str(size), failed, candidate, failed)
        tasks.append(task)
    report = aggregate(tasks, [definitions] * len(sizes))
    report["plan_sha256"] = "b" * 64
    root = ElementTree.fromstring(chart.render_joint_svg(report))
    low = sum(Fraction(1, n) for n in sizes) / len(sizes)
    assert f"{low} to {2 * low}" in root.findtext("{*}desc", "")
    [visible] = [node.text for node in root.findall(".//{*}text") if "% to " in (node.text or "")]
    assert visible
    lower, upper = [Fraction(value.rstrip("%")) / 100 for value in visible.split(" to ")]
    assert lower <= low <= 2 * low <= upper
