import hashlib
import json
from pathlib import Path

import pytest
from report_publisher_cohort import PREFLIGHT, SELECTION, TOPOLOGY, main, report, verify_declarations


def test_planned_order_retains_zeros_and_stage_specific_imbalance():
    schedule = report()["planned_order"]
    total = schedule["overall"]
    assert total["tasks"] == 12
    assert total["position_counts"] == {name: [4, 4, 4] for name in ("default", "karpathy", "collection")}
    assert total["earlier_than"]["collection"] == {"default": 6, "karpathy": 6}
    groups = {
        tuple(stage["method"] for stage in item["ordered_evaluators"]): item for item in schedule["by_evaluators"]
    }
    assert set(groups) == {("build_check", "unit_test"), ("unit_test",)}
    build = groups["build_check", "unit_test"]
    assert build["tasks"] == 3
    assert build["position_counts"] == {"collection": [1, 0, 2], "default": [1, 2, 0], "karpathy": [1, 1, 1]}
    assert build["earlier_than"]["collection"] == {"default": 1, "karpathy": 1}
    for name, row in total["earlier_than"].items():
        assert name not in row
        for other, count in row.items():
            assert sum(item["earlier_than"][name][other] for item in groups.values()) == count
            for item in groups.values():
                assert item["earlier_than"][name][other] + item["earlier_than"][other][name] == item["tasks"]


def test_schedule_cli_distinguishes_plans_from_execution(capsys):
    assert main([]) == 0
    text = capsys.readouterr().out
    assert "build_check -> unit_test" in text
    assert "collection=1/0/2" in text
    assert "counted 0 attempts" in text
    assert main(["--json"]) == 0
    assert json.loads(capsys.readouterr().out) == report()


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
        ("counted_attempts", 37, "exceed the frozen publisher schedule"),
    ],
)
def test_report_rejects_invalid_preflight_summary(tmp_path: Path, field: str, value: object, message: str) -> None:
    recorded = json.loads(PREFLIGHT.read_bytes())
    recorded[field] = value
    preflight = tmp_path / "preflight.json"
    preflight.write_text(json.dumps(recorded), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        report(preflight_path=preflight)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("source_commit", "invalid", "task identity"),
        ("skill_id", [], "task identity"),
        ("repository", None, "task identity"),
        ("source_sparse_checkout", [7], "sparse checkout"),
        ("publisher_image_reference", {}, "image reference"),
    ],
)
def test_report_rejects_invalid_metadata_even_if_it_matches_across_inputs(
    tmp_path: Path,
    field: str,
    value: object,
    message: str,
) -> None:
    selection = json.loads(SELECTION.read_bytes())
    preflight = json.loads(PREFLIGHT.read_bytes())
    topology = json.loads(TOPOLOGY.read_bytes())
    task = selection["selected"][0]
    original = next(row for row in preflight["tasks"] if row["task_id"] == task["task_id"])
    project = next(row for row in topology["projects"] if row["task_id"] == task["task_id"])
    if field in {"source_commit", "skill_id", "repository"}:
        task[field] = value
        matching = "source_repository" if field == "repository" else field
        original[matching] = value
        if field != "skill_id":
            project[matching] = value
    else:
        original[field] = value
        if field == "source_sparse_checkout":
            project[field] = value
    paths = [tmp_path / name for name in ("selection.json", "preflight.json", "topology.json")]
    paths[0].write_text(json.dumps(selection), encoding="utf-8")
    digest = hashlib.sha256(paths[0].read_bytes()).hexdigest()
    preflight["selection_sha256"] = topology["selection_sha256"] = digest
    for path, data in zip(paths[1:], (preflight, topology), strict=True):
        path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        report(*paths)


@pytest.mark.parametrize("field", ["source_commit", "tree", "modes"])
def test_report_rejects_invalid_source_topology(tmp_path: Path, field: str) -> None:
    recorded = json.loads(TOPOLOGY.read_bytes())
    recorded["projects"][0][field] = {"source_commit": "0" * 40, "tree": "unknown", "modes": {"100644": 1}}[field]
    topology = tmp_path / "topology.json"
    topology.write_text(json.dumps(recorded), encoding="utf-8")
    with pytest.raises(ValueError, match="differs from the pinned project"):
        report(topology_path=topology)


@pytest.mark.parametrize(
    ("location", "field", "message"),
    [
        ("selection", "schema_version", "v1 frozen selection"),
        ("selection", "source_commit", "publisher revision"),
        ("selection", "planned_tasks", "task inventory"),
        ("selection", "planned_attempts", "frozen attempt count"),
        ("topology", "schema_version", "topology differs"),
        ("project", "entries", "topology differs from the pinned project"),
    ],
)
def test_report_requires_exact_types_for_frozen_identities_and_counts(
    tmp_path: Path, location: str, field: str, message: str
) -> None:
    selection = json.loads(SELECTION.read_bytes())
    preflight = json.loads(PREFLIGHT.read_bytes())
    topology = json.loads(TOPOLOGY.read_bytes())
    if field == "schema_version":
        (selection if location == "selection" else topology)[field] = True
    elif field == "source_commit":
        selection[field] = preflight["benchmark_source_commit"] = topology["publisher_revision"] = "invalid"
    elif location == "selection":
        selection[field] = float(selection[field])
    else:
        project = topology["projects"][0]
        project[field] = float(project[field])

    raw = json.dumps(selection).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    preflight["selection_sha256"] = topology["selection_sha256"] = digest
    selection_path = tmp_path / "selection.json"
    preflight_path = tmp_path / "preflight.json"
    topology_path = tmp_path / "topology.json"
    selection_path.write_bytes(raw)
    preflight_path.write_text(json.dumps(preflight), encoding="utf-8")
    topology_path.write_text(json.dumps(topology), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        report(selection_path, preflight_path, topology_path)


@pytest.mark.parametrize("damage", ["threshold", "command", "stages", "admission", "timeout", "image", "config"])
def test_frozen_preflight_rejects_well_formed_substitutions(tmp_path, damage):
    recorded = json.loads(PREFLIGHT.read_bytes())
    task = next(item for item in recorded["tasks"] if len(item["enabled_evaluators"]) == 2)
    if damage == "threshold":
        task["enabled_evaluators"][-1]["params"]["min_pass_rate"] = 0.1
    elif damage == "command":
        task["enabled_evaluators"][-1]["params"]["test_command"] = "echo skipped"
    elif damage == "stages":
        task["enabled_evaluators"].pop(0)
        recorded["enabled_evaluator_counts"]["build_check"] -= 1
    elif damage == "admission":
        task["common_execution_admitted"] = True
    elif damage == "timeout":
        task["publisher_limits"]["total_timeout_sec"] += 1
    elif damage == "image":
        task["publisher_image_reference"] += ":other"
    else:
        recorded["config_sha256"] = "a" * 64
    path = tmp_path / "matrix.json"
    path.write_bytes((json.dumps(recorded, indent=2, ensure_ascii=False) + "\n").encode())
    with pytest.raises(ValueError, match="reviewed publisher preflight"):
        report(preflight_path=path)


def test_frozen_topology_rejects_well_formed_tree_substitution(tmp_path):
    topology = json.loads(TOPOLOGY.read_bytes())
    topology["projects"][0]["tree"] = "a" * 40
    path = tmp_path / "source-topology.json"
    path.write_bytes(json.dumps(topology).encode())
    with pytest.raises(ValueError, match="reviewed source topology"):
        report(topology_path=path)


def test_publisher_configuration_is_bound_before_parsing(tmp_path):
    path = tmp_path / "benchmark_config.yaml"
    path.write_bytes(b"skills: []")
    with pytest.raises(ValueError, match="configuration digest"):
        report(publisher_config=path)


def test_publisher_replay_preserves_order_types_and_commands():
    task = json.loads(PREFLIGHT.read_bytes())["tasks"][0]
    environment = {
        "base_image": task["publisher_image_reference"],
        "dockerfile": "",
        "build_context": "",
        "build_args": {},
        "env_vars": {},
        "setup_commands": [],
        "pre_process": None,
        "limits": task["publisher_limits"],
        "evaluation": json.loads(json.dumps(task["enabled_evaluators"])),
    }
    source = {
        "id": task["skill_id"],
        "type": task["publisher_task_type"],
        "repo": {
            "url": "https://github.com/" + task["source_repository"].upper(),
            "commit": task["source_commit"],
            "sparse_checkout": [],
        },
        "environment": environment,
    }
    verify_declarations([source], [task])
    for field, invalid in (("build_context", False), ("build_args", []), ("build_args", {"arg": "extra"})):
        with pytest.raises(ValueError, match="build overrides"):
            verify_declarations([{**source, "environment": {**environment, field: invalid}}], [task])
    disabled = {"enabled": False}
    environment["evaluation"].append(disabled)
    verify_declarations([source], [task])
    for value in (0, 1, "false", None):
        environment["evaluation"][-1] = {"enabled": value}
        with pytest.raises(ValueError, match="boolean"):
            verify_declarations([source], [task])
    environment["evaluation"].pop()
    with pytest.raises(ValueError, match="duplicate"):
        verify_declarations([source, source], [task])
    environment["evaluation"][0]["params"]["min_pass_rate"] = True
    with pytest.raises(ValueError, match="enabled_evaluators"):
        verify_declarations([source], [task])
