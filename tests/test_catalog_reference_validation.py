from __future__ import annotations

import json

import build_catalog
import pytest
import validate_catalog


def test_catalog_reports_independent_reference_drift_in_one_diagnostic_report(monkeypatch, capsys):
    load = validate_catalog.load
    catalog_file = "data/skills_catalog.json"
    ready_file = "included/agent-ready/manifest.json"
    mirror_file = "included/skills/manifest.json"
    lock_file = "data/source_lock.json"
    selected_file = "included/selected/manifest.json"
    assignment_file = "data/benchmark_assignments.json"

    catalog = load(catalog_file)
    assignments = load(assignment_file)
    assignment = assignments[0]
    first_id = assignment["skill_id"]
    first = next(item for item in catalog if item["id"] == first_id)
    first["benchmark_status"] = "owned-invalid-evidence-state"
    second_id, third_id = [item["id"] for item in catalog if item["id"] != first_id][:2]

    agent_ready = load(ready_file)
    duplicate = next(item for item in agent_ready if item["id"] != first_id)
    mirror = load(mirror_file)
    source_lock = load(lock_file)
    for source in source_lock["sources"]:
        source["skills"] = [item for item in source["skills"] if item["id"] != second_id]

    selected = load(selected_file)
    unexpected_id = "owned-unselected-record-control"
    unexpected = {**selected[0], "id": unexpected_id, "bulk_install_safe": None}

    assignment["scenario_ids"] = ["", 1]
    drifted = {
        catalog_file: catalog,
        ready_file: [item for item in agent_ready if item["id"] != first_id] + [duplicate, {"id": []}],
        mirror_file: [item for item in mirror if item["id"] != third_id],
        lock_file: source_lock,
        selected_file: [*selected, unexpected],
        assignment_file: assignments,
    }
    monkeypatch.setattr(validate_catalog, "load", lambda path: drifted[path] if path in drifted else load(path))

    assert validate_catalog.main(["--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] is False
    assert report["catalog_entries"] == len(catalog)
    assert report["error_count"] == len(report["errors"])
    assert {
        f"agent-ready manifest is missing {first_id}",
        f"duplicate agent-ready manifest id {duplicate['id']}",
        f"agent-ready manifest row {len(agent_ready) + 1} requires a nonempty id",
        f"included skills manifest is missing {third_id}",
        f"source lock is missing {second_id}",
        f"selected manifest contains unexpected {unexpected_id}",
        f"{unexpected_id} invalid bulk_install_safe",
        f"assignment {first_id} requires a list of nonempty scenario IDs",
        f"{first_id} benchmark_status must remain artifact-gated until validated runtime artifacts exist",
    } <= set(report["errors"])


def test_catalog_readme_checks_the_snapshot_and_two_click_evidence_routes(monkeypatch, tmp_path):
    root = validate_catalog.ROOT
    original = (root / "README.md").read_text(encoding="utf-8")
    catalog = validate_catalog.load("data/skills_catalog.json")
    scenario_count = len(validate_catalog.load("data/benchmark_scenarios.json"))
    guide = tmp_path / "docs/README.md"
    guide.parent.mkdir()
    guide.write_bytes((root / "docs/README.md").read_bytes())
    monkeypatch.setattr(validate_catalog, "ROOT", tmp_path)

    valid = validate_catalog.Report()
    validate_catalog.validate_readme(valid, original, catalog, scenario_count)
    assert valid.ok(), valid.errors

    changed = original.replace(f"| Scenario templates | {scenario_count} |", "| Scenario templates | 0 |")
    guide.write_text("# Evidence\n", encoding="utf-8")
    stale = validate_catalog.Report()
    validate_catalog.validate_readme(stale, changed, catalog, scenario_count)
    assert stale.errors == [
        "README Scenario templates is stale",
        "README missing skill risk link",
        "README missing immutable audit model link",
    ]


def test_catalog_requires_distinct_scenarios_even_when_all_references_exist(monkeypatch, capsys):
    load = validate_catalog.load
    catalog_path = "data/skills_catalog.json"
    assignment_path = "data/benchmark_assignments.json"
    catalog = load(catalog_path)
    assignments = load(assignment_path)
    covered = next(row for row in catalog if row["scenario_covered_candidate"])
    identity = covered["id"]
    first, second, *_ = covered["benchmark_scenarios"]
    assigned = next(row for row in assignments if row["skill_id"] == identity)
    assigned["scenario_ids"] = covered["benchmark_scenarios"] = [first, second, second]
    overrides = {catalog_path: catalog, assignment_path: assignments}
    monkeypatch.setattr(validate_catalog, "load", lambda path: overrides[path] if path in overrides else load(path))

    assert validate_catalog.main(["--json"]) == 1
    errors = json.loads(capsys.readouterr().out)["errors"]
    assert f"{identity} repeats a benchmark scenario" in errors
    assert f"{identity} has insufficient distinct scenarios" in errors
    assert not any("unknown scenario" in error for error in errors)


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (None, "required input missing:"),
        (b"{", "invalid JSON in input:"),
        (b'[{"id": 0, "id": 1}]', "invalid JSON in input:"),
        (b'[{"id": NaN}]', "invalid JSON in input:"),
        (b"\xff", "invalid UTF-8 in required input:"),
        ("directory", "required input unreadable:"),
    ],
)
def test_catalog_input_failures_use_the_json_envelope(monkeypatch, tmp_path, capsys, content, message):
    monkeypatch.setattr(validate_catalog, "ROOT", tmp_path)
    path = tmp_path / "data/skills_catalog.json"
    path.parent.mkdir()
    if content == "directory":
        path.mkdir()
    elif content is not None:
        path.write_bytes(content)

    assert validate_catalog.main(["--json"]) == 1
    captured = capsys.readouterr()
    result = json.loads(captured.out)
    assert not result["ok"] and result["error_count"] == 1
    assert result["catalog_entries"] == result["tracks"] == result["scenarios"] == 0
    assert result["errors"][0].startswith(message) and not captured.err


def test_negative_diagnostic_limit_is_rejected_before_validation(monkeypatch, capsys):
    def unexpected(_report):
        pytest.fail("catalog validation ran with an invalid display limit")

    monkeypatch.setattr(validate_catalog, "validate_catalog", unexpected)
    with pytest.raises(SystemExit) as error:
        validate_catalog.main(["--max-errors", "-1"])
    assert error.value.code == 2
    assert "--max-errors must be nonnegative" in capsys.readouterr().err


def test_manifest_projection_covers_every_field_and_global_conflict():
    first, second = validate_catalog.load("data/skills_catalog.json")[:2]
    first.update(name="same", selected_subset=True, has_required_frontmatter=True)
    second.update(name="same", selected_subset=False)
    rows = [first, second]
    mirrors = {e["id"]: build_catalog.mirror_manifest_entry(e, "same") for e in rows}
    ready = {e["id"]: build_catalog.agent_ready_manifest_entry(e) for e in rows}
    identity = first["id"]
    selected = {identity: build_catalog.skill_manifest_entry(first, "same")}
    assert not selected[identity]["bulk_install_safe"]
    valid = validate_catalog.Report()
    validate_catalog._check_manifests(valid, rows, mirrors, selected, ready)
    assert valid.ok(), valid.errors

    selected[identity].update(bulk_install_safe=True, name_conflict_group=None, benchmark_scenarios=[])
    ready[identity].update(benchmark_status="passed", source_mirrored_path=second["mirrored_path"])
    mirrors[identity].update(has_required_frontmatter=1, unexpected=None)
    del mirrors[identity]["source_group"]
    drift = validate_catalog.Report()
    validate_catalog._check_manifests(drift, rows, mirrors, selected, ready)
    expected = {
        "skills": ("has_required_frontmatter", "source_group", "unexpected"),
        "selected": ("benchmark_scenarios", "bulk_install_safe", "name_conflict_group"),
        "agent-ready": ("benchmark_status", "source_mirrored_path"),
    }
    assert drift.errors == [
        f"{identity} {role} manifest {key} mismatch" for role, keys in expected.items() for key in keys
    ]


def test_catalog_comparison_keeps_order_and_nested_types():
    assert not validate_catalog._different_fields({"x": {"a": 1, "b": False}}, {"x": {"b": False, "a": 1}})
    assert validate_catalog._different_fields({"x": [{"a": 1}]}, {"x": [{"a": True}]}) == {"x"}
    rows = validate_catalog.load("data/skills_catalog.json")[:2]
    for entry in rows:
        entry["selected_subset"] = False
    conflicts = build_catalog.name_conflict_groups(rows)
    mirrors = {e["id"]: build_catalog.mirror_manifest_entry(e, conflicts[e["id"]]) for e in rows}
    ready = {e["id"]: build_catalog.agent_ready_manifest_entry(e) for e in reversed(rows)}
    del rows[0]["source_group"]
    ready[rows[1]["id"]]["category"] = None
    report = validate_catalog.Report()
    validate_catalog._check_manifests(report, rows, mirrors, {}, ready)
    assert report.errors == [
        "agent-ready manifest order differs from catalog",
        f"catalog {rows[0]['id']} missing manifest input source_group",
        f"{rows[1]['id']} agent-ready manifest category mismatch",
    ]


def test_staging_verifies_real_catalog_selection_before_publication(tmp_path):
    root = validate_catalog.ROOT
    entry = next(row for row in validate_catalog.load("data/skills_catalog.json") if row["selected_subset"])
    entries = [entry]
    lock = validate_catalog.load("data/source_lock.json")
    build_catalog.write_catalog_outputs(
        entries, build_catalog.build_scenarios(entries), lock, output_root=tmp_path, retained_root=root
    )
    verify = build_catalog.verify_generated_outputs
    verify(tmp_path, entries, lock)
    for relative in (
        "data/benchmark_tracks.json",
        "data/benchmark_scenarios.json",
        "data/benchmark_assignments.json",
        "data/best_practice_sources.json",
        "data/skills_catalog.json",
        "data/source_lock.json",
        "included/selected/manifest.json",
        "included/skills/manifest.json",
        "included/agent-ready/manifest.json",
    ):
        path = tmp_path / relative
        original = path.read_bytes()
        data = json.loads(original)
        if relative == "included/selected/manifest.json":
            data.append(data[0])
        else:
            (data[0] if isinstance(data, list) else data)["unexpected"] = True
        build_catalog.write_json(path, data)
        with pytest.raises(ValueError, match=relative):
            verify(tmp_path, entries, lock)
        if relative == "included/selected/manifest.json":
            with pytest.raises(ValueError, match="duplicate catalog skill identity"):
                build_catalog._verify_refresh_inputs(tmp_path, entries)
        path.write_bytes(original)
    (tmp_path / entry["agent_ready_path"]).write_bytes(b"stale")
    with pytest.raises(ValueError, match="staged agent entrypoint differs"):
        verify(tmp_path, entries, lock)
