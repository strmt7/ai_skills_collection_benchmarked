import json
from pathlib import Path

import pytest
from report_publisher_cohort import PREFLIGHT, SELECTION, TOPOLOGY, report


def test_report_retains_frozen_slots_and_ordered_publisher_evaluators() -> None:
    result = report()
    selection = json.loads(SELECTION.read_bytes())
    assert (result["planned_tasks"], result["planned_slots"]) == (12, 36)
    assert (result["tasks_admitted_in_preflight"], result["counted_attempts_in_preflight"]) == (0, 0)
    for task, frozen in zip(result["tasks"], selection["selected"], strict=True):
        assert task["task_id"] == frozen["task_id"]
        assert [slot["condition"] for slot in task["scheduled_slots"]] == frozen["condition_order"]
        assert [slot["position"] for slot in task["scheduled_slots"]] == [1, 2, 3]
    stages = {
        task["task_id"].rsplit("/", 1)[1]: [stage["method"] for stage in task["ordered_evaluators"]]
        for task in result["tasks"]
        if len(task["ordered_evaluators"]) > 1
    }
    assert stages == {
        name: ["build_check", "unit_test"]
        for name in ("prometheus-configuration", "vector-index-tuning", "nx-workspace-patterns")
    }
    bats = next(task for task in result["tasks"] if task["task_id"].endswith("/bats-shell-testing"))
    assert bats["source_modes"]["100755"] == 32 and bats["source_modes"]["120000"] == 10
    assert sum(task["source_modes"].get("100755", 0) > 0 for task in result["tasks"]) == 11
    assert sum(task["source_modes"].get("120000", 0) > 0 for task in result["tasks"]) == 5
    assert [task.rsplit("/", 1)[-1] for task in result["source_trees_over_capture_file_ceiling"]] == [
        "clojure-write",
        "gitlab-ci-patterns",
    ]


@pytest.mark.parametrize("changed_identity", ["digest", "order", "task"])
def test_report_rejects_a_mismatched_preflight(tmp_path: Path, changed_identity: str) -> None:
    recorded = json.loads(PREFLIGHT.read_bytes())
    if changed_identity == "digest":
        recorded["selection_sha256"] = "0" * 64
    elif changed_identity == "order":
        recorded["tasks"][0]["condition_order"].reverse()
    else:
        recorded["tasks"][0]["task_id"] = "other-task"
    preflight = tmp_path / "preflight.json"
    preflight.write_text(json.dumps(recorded), encoding="utf-8")
    with pytest.raises(ValueError, match="differs"):
        report(SELECTION, preflight)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("config_sha256", "invalid-digest", "configuration digest"),
        ("config_sha256", 42, "configuration digest"),
        ("counted_attempts", -3, "attempt count"),
        ("counted_attempts", True, "attempt count"),
        ("counted_attempts", "0", "attempt count"),
    ],
)
def test_report_rejects_invalid_preflight_summary(tmp_path: Path, field: str, value: object, message: str) -> None:
    recorded = json.loads(PREFLIGHT.read_bytes())
    recorded[field] = value
    preflight = tmp_path / "preflight.json"
    preflight.write_text(json.dumps(recorded), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        report(preflight_path=preflight)


@pytest.mark.parametrize("field", ["source_commit", "tree", "modes"])
def test_report_rejects_invalid_source_topology(tmp_path: Path, field: str) -> None:
    recorded = json.loads(TOPOLOGY.read_bytes())
    recorded["projects"][0][field] = {"source_commit": "0" * 40, "tree": "unknown", "modes": {"100644": 1}}[field]
    topology = tmp_path / "topology.json"
    topology.write_text(json.dumps(recorded), encoding="utf-8")
    with pytest.raises(ValueError, match="differs from the pinned project"):
        report(topology_path=topology)
