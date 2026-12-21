from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from report_development_plan import PLAN, main, summarize


@pytest.fixture
def plan() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "objective_status": "active_and_incomplete",
        "release_hold": True,
        "requirements": {"R1": "Keep the original", "R2": "Verify maintained output"},
        "tasks": [
            {"id": "P0", "title": "Read inputs", "status": "complete", "depends_on": [], "requirements": ["R1"]},
            {
                "id": "P1",
                "title": "Verify output",
                "status": "held",
                "depends_on": ["P0"],
                "requirements": ["R2"],
                "next_action": "Complete the scoped output check.",
            },
            {"id": "P2", "title": "Audit", "status": "pending", "depends_on": ["P1"], "requirements": ["R1", "R2"]},
        ],
    }


def test_selects_one_task_with_current_prerequisite_state(plan: dict[str, Any]) -> None:
    report = summarize(plan, "P2")
    assert report["objective_status"] == "active_and_incomplete"
    assert report["release_hold"] is True
    assert report["tasks"] == [
        {
            "id": "P2",
            "title": "Audit",
            "status": "pending",
            "depends_on": [{"id": "P1", "status": "held"}],
            "requirements": ["R1", "R2"],
            "next_action": "",
        }
    ]
    assert [task["id"] for task in summarize(plan)["tasks"]] == ["P0", "P1", "P2"]


@pytest.mark.parametrize(
    ("row", "field", "replacement", "message"),
    [
        (2, "id", "P1", "duplicate task identifier"),
        (2, "depends_on", ["P9"], "Unknown prerequisites"),
        (1, "depends_on", ["P2"], "prerequisites contain a cycle"),
        (2, "depends_on", ["P1", "P1"], "Duplicate identifiers"),
        (1, "requirements", ["R9"], "Unknown requirements"),
        (2, "status", "complete", "still has open prerequisites"),
    ],
)
def test_rejects_inconsistent_development_graph(
    plan: dict[str, Any], row: int, field: str, replacement: str | list[str], message: str
) -> None:
    plan["tasks"][row][field] = replacement
    with pytest.raises(ValueError, match=message):
        summarize(plan)


def test_rejects_requirement_without_work_package(plan: dict[str, Any]) -> None:
    plan["requirements"]["R3"] = "Add an uncovered requirement"
    with pytest.raises(ValueError, match="Unassigned requirements"):
        summarize(plan)


def test_current_work_order_reconciles_every_requirement() -> None:
    order = json.loads(PLAN.read_bytes())
    report = summarize(order)
    assert set(order["requirements"]) == {item for task in report["tasks"] for item in task["requirements"]}
    audit = summarize(order, "P11")["tasks"][0]
    actual = {task["id"]: task["status"] for task in order["tasks"]}
    assert all(actual[item["id"]] == item["status"] for item in audit["depends_on"])


def test_blocking_paths_keep_one_shortest_route_and_skip_completed_tasks(plan: dict[str, Any]) -> None:
    p0, p1, p2 = plan["tasks"]
    p1["depends_on"] = [p0["id"]]
    p2["status"] = "active"
    p3 = {**p2, "id": "P3", "depends_on": ["P2", "P1", "P0"]}
    p4 = {**p2, "id": "P4", "depends_on": ["P2", "P3"]}
    plan["tasks"].extend([p3, p4])
    assert summarize(plan, "P4", blocking=True)["blocking_paths"] == [
        {"path": ["P4", "P2"], "status": "active"},
        {"path": ["P4", "P3"], "status": "active"},
        {"path": ["P4", "P2", "P1"], "status": "held"},
    ]
    assert summarize(plan, "P3", blocking=True)["blocking_paths"][1] == {"path": ["P3", "P1"], "status": "held"}
    assert summarize(plan, "P0", blocking=True)["blocking_paths"] == []
    assert "blocking_paths" not in summarize(plan, "P4")
    with pytest.raises(ValueError, match="Select one task"):
        summarize(plan, blocking=True)


def test_blocking_report_separates_holds_and_dependency_ready_work(
    plan: dict[str, Any], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    p0, p1, p2 = plan["tasks"]
    plan["tasks"].extend(
        [
            {**p1, "id": "P3", "status": "active"},
            {**p2, "id": "P4", "depends_on": ["P3", "P2", "P1"]},
            {**p0, "id": "outside", "status": "pending"},
        ]
    )
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    args = ["--plan", str(path), "--task", "P4", "--blocking"]
    assert main(args) == 0
    output = capsys.readouterr().out
    assert "excluding holds)  P3\n" in output
    assert "Held prerequisites  P1\n" in output
    assert main([*args, "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["available_prerequisites"] == ["P3"]
    assert report["held_prerequisites"] == ["P1"]
    p1["status"] = "complete"
    updated = summarize(plan, "P4", blocking=True)
    assert updated["available_prerequisites"] == ["P2", "P3"]
    assert updated["held_prerequisites"] == []
    assert summarize(plan, "P1", blocking=True)["available_prerequisites"] == []


def test_json_cli_selects_or_reports_missing_task(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], plan: dict[str, Any]
) -> None:
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    args = ["--plan", str(path), "--json", "--task"]
    assert main([*args, "P2"]) == 0
    assert json.loads(capsys.readouterr().out)["tasks"][0]["id"] == "P2"
    assert main([*args, "P9"]) == 1
    assert json.loads(capsys.readouterr().out) == {"errors": ["Unknown development task: P9"]}


@pytest.mark.parametrize(
    ("anchor", "replacement", "error"),
    [
        ('"release_hold": true', '"release_hold": true, "release_hold": false', "duplicate JSON key"),
        ('"status": "held"', '"status": "pending", "status": "held"', "duplicate JSON key"),
        ('"release_hold": true', '"release_hold": true, "observation": Infinity', "non-finite JSON number"),
    ],
)
def test_work_order_cli_rejects_ambiguous_raw_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], plan: dict[str, Any], anchor: str, replacement: str, error: str
) -> None:
    path = tmp_path / "plan.json"
    source = json.dumps(plan)
    assert source.count(anchor) == 1
    path.write_text(source.replace(anchor, replacement), encoding="utf-8")
    assert main(["--plan", str(path), "--json", "--task", "P2"]) == 1
    assert json.loads(capsys.readouterr().out) == {"errors": [error]}


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16", "utf-32"])
def test_work_order_cli_accepts_encoded_json_inputs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], plan: dict[str, Any], encoding: str
) -> None:
    path = tmp_path / "plan.json"
    path.write_bytes(json.dumps(plan).encode(encoding))
    assert main(["--plan", str(path), "--json", "--task", "P2"]) == 0
    assert json.loads(capsys.readouterr().out) == summarize(plan, "P2")


@pytest.mark.parametrize("task_id", [[], 1, ""])
def test_direct_task_identifier_requires_nonempty_text(plan: dict[str, Any], task_id: Any) -> None:
    with pytest.raises(ValueError, match="Task identifier must be nonempty text"):
        summarize(plan, task_id)


@pytest.mark.parametrize("blocking", [1, None])
def test_direct_blocking_selection_requires_boolean(plan: dict[str, Any], blocking: Any) -> None:
    with pytest.raises(ValueError, match="Blocking path selection must be boolean"):
        summarize(plan, "P2", blocking=blocking)


def test_summary_requirements_are_independent_of_the_source_plan(plan: dict[str, Any]) -> None:
    result = summarize(plan, "P2")
    result["tasks"][0]["requirements"].append("R3")
    assert plan["tasks"][2]["requirements"] == ["R1", "R2"]
    plan["tasks"][2]["requirements"].clear()
    assert result["tasks"][0]["requirements"] == ["R1", "R2", "R3"]
