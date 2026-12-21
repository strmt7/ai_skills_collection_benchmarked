"""A workflow assignment must retain the right category, source and evaluation contract."""

import json

import pytest
import run_static_benchmarks as static
import validate_catalog as catalog


@pytest.fixture
def registry():
    return {
        name: catalog.load(f"data/{name}.json")
        for name in ("skills_catalog", "benchmark_tracks", "benchmark_scenarios", "benchmark_assignments")
    }


def check(registry):
    report = catalog.Report()
    catalog.validate_benchmark_registry(
        report,
        registry["skills_catalog"],
        registry["benchmark_tracks"],
        registry["benchmark_scenarios"],
        registry["benchmark_assignments"],
    )
    return report.errors


def test_registry_is_keyed_by_identity_and_accepts_reordered_json(registry):
    registry["benchmark_scenarios"].reverse()
    registry["benchmark_assignments"].reverse()
    row = registry["benchmark_scenarios"][0]
    row["input_selector"] = dict(reversed(row["input_selector"].items()))
    assert not check(registry)


def test_matching_totals_do_not_qualify_substituted_workflows(registry):
    entry = registry["skills_catalog"][0]
    proof, first, second, third = entry["benchmark_scenarios"]
    other = next(row for row in registry["skills_catalog"] if row["category"] != entry["category"])
    other_proof, other_workflow, *_ = other["benchmark_scenarios"]
    rows = {r["id"]: r for r in registry["benchmark_scenarios"]}
    for target, replacement in ((first, other_workflow), (second, other_proof)):
        rows[target].update(rows[replacement], id=target, dataset_track_id=rows[target]["dataset_track_id"])
    rows[proof]["input_selector"]["commit_sha"] = "0" * 40
    rows[third]["real_data_or_workflow"] = 1

    errors = check(registry)
    assert len(errors) == 4
    for identity, field in (
        (first, "category"),
        (second, "evaluator_path"),
        (proof, "input_selector"),
        (third, "real_data_or_workflow"),
    ):
        assert any(message.startswith(identity + " ") and field in message for message in errors)


def test_category_assignments_need_three_workflows_besides_the_proof(registry):
    entries = registry["skills_catalog"]
    assigned = {r["skill_id"]: r for r in registry["benchmark_assignments"]}
    first, second, third, fourth = entries[:4]
    foreign = next(row for row in entries if row["category"] != third["category"])
    for entry, replacement in (
        (first, None),
        (second, first["benchmark_scenarios"][0]),
        (third, foreign["benchmark_scenarios"][1]),
    ):
        ids = entry["benchmark_scenarios"][:-1]
        if replacement is not None:
            ids.append(replacement)
        assigned[entry["id"]]["scenario_ids"] = entry["benchmark_scenarios"] = ids
    fourth["scenario_covered_candidate"] = False
    errors = check(registry)
    for entry in (first, second, third):
        assert f"{entry['id']} has insufficient distinct scenarios" in errors
    assert f"{fourth['id']} invalid scenario_covered_candidate" in errors


def test_registry_collects_missing_extra_and_duplicate_records(registry):
    items = registry["benchmark_scenarios"]
    removed = items.pop()
    items.extend([items[0], {**removed, "id": "unregistered"}])
    missing = registry["benchmark_assignments"].pop()
    errors = check(registry)
    assert f"duplicate scenario id {items[0]['id']}" in errors
    assert f"scenario registry is missing {removed['id']}" in errors
    assert "scenario registry contains unexpected unregistered" in errors
    assert f"missing assignment for {missing['skill_id']}" in errors


def test_changed_grading_fields_report_once_per_template(registry):
    scenario = next(row for row in registry["benchmark_scenarios"] if not row["id"].startswith("skill-proof-"))
    del scenario["required_artifacts"]
    scenario["unexpected"] = True
    scenario["expected_output_schema"]["required"].pop()
    scenario["objective_checks"] = ["always accept"]
    assert check(registry) == [
        f"{scenario['id']} differs from generated scenario in expected_output_schema, "
        "objective_checks, required_artifacts, unexpected"
    ]


@pytest.mark.parametrize("args", [[], ["--check"]])
def test_bad_input_stops_both_static_modes_before_artifact_collection(registry, args, tmp_path, monkeypatch, capsys):
    registry["benchmark_scenarios"][0]["input_selector"] = {}
    data = tmp_path / "data"
    data.mkdir()
    for name, records in registry.items():
        (data / f"{name}.json").write_text(json.dumps(records), encoding="utf-8")
    monkeypatch.setattr(static, "ROOT", tmp_path)
    monkeypatch.setattr(static, "_read_artifacts", lambda _: pytest.fail("read artifacts with invalid assignments"))
    monkeypatch.setattr(static, "_check_all", lambda _: pytest.fail("checked outputs against an invalid registry"))
    monkeypatch.setattr(static, "_write_all", lambda _: pytest.fail("published invalid registry"))
    assert static.main(args) == 1
    captured = capsys.readouterr()
    assert "input_selector" in captured.err and not captured.out


def test_report_distinguishes_assignments_from_templates(registry):
    results = catalog.load("data/static_benchmark_results.json")
    rows = registry["benchmark_scenarios"]
    workflows = {row["id"] for row in rows if row["dataset_track_id"] != "source-skill-repository"}
    assigned = sum(s in workflows for a in registry["benchmark_assignments"] for s in a["scenario_ids"])
    report = static.render_results(results)
    assert f"{len(workflows)} distinct workflow templates" in report
    assert f"{assigned:,} skill assignments" in report
    assert f"{len(rows) - len(workflows):,} source proofs" in report
