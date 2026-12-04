import copy
import json
import tempfile
from pathlib import Path

import check_benchmark_artifact
import pytest
import report_local_markdown_link_failures
import run_static_benchmarks
from _source_history import resolve_entry
from helpers import ROOT, complete_artifacts, load


def _complete_provenance_fixture(tmp: Path):
    catalog = load("data/skills_catalog.json")
    entry = catalog[0]
    scenario_id = entry["benchmark_scenarios"][0]
    (tmp / "transcript.txt").write_text("commands and transcript", encoding="utf-8")
    (tmp / "result.json").write_text("{}", encoding="utf-8")
    artifact = {
        "artifact_version": "1.0",
        "artifact_kind": "provenance_check",
        "skill_id": entry["id"],
        "scenario_id": scenario_id,
        "catalog_commit": "0" * 40,
        "source_commit": entry["commit_sha"],
        "source_repo": entry["source_repo"],
        "source_path": entry["source_path"],
        "runner": {
            "timestamp_utc": "2026-04-17T00:00:00Z",
            "tool": "pytest",
            "model_or_runtime": "local",
        },
        "scenario_requirements": {
            "visual_or_browser": False,
            "context_memory": False,
            "token_efficiency_claim": False,
        },
        "input_snapshot": {
            "kind": "source",
            "identifier": entry["immutable_source_url"],
            "is_real": True,
        },
        "execution": {
            "fresh_session": True,
            "commands_or_transcript_path": "transcript.txt",
        },
        "outputs": {"path": "result.json"},
        "metrics": {"checks": 1},
        "independence": {
            "task_defined_outside_skill": False,
            "evaluator_defined_outside_skill": True,
            "expected_result_defined_outside_skill": False,
            "uses_exact_skill_content_for_expected_result": True,
            "skill_content_usage": "source text used for provenance check only",
        },
        "evidence": {
            "artifact_paths": ["result.json"],
            "citations_or_paths": [entry["source_path"]],
        },
        "objective_checks": ["source citations present"],
    }
    return artifact


def assert_real_dataset_snapshot_resolved(snapshot):
    assert snapshot["resolved"] is True
    if snapshot["kind"] == "real-github-repository-tree":
        assert snapshot["tree_path_count"] > 0
    else:
        assert 200 <= snapshot["status"] < 400


def test_deleted_skill_and_scenario_use_exact_historical_definitions(tmp_path, monkeypatch):
    import hashlib

    artifact = _complete_provenance_fixture(tmp_path)
    entry = copy.deepcopy(load("data/skills_catalog.json")[0])
    entry.update(commit_sha="a" * 40, benchmark_scenarios=["retired-proof"])
    content = b"Historical instructions for integrity checks only\n"
    entry["skill_file_sha256"] = hashlib.sha256(content).hexdigest()
    name = "artifacts/source-history/retired/SKILL.md"
    snapshot = tmp_path / name
    snapshot.parent.mkdir(parents=True)
    snapshot.write_bytes(content)
    data = tmp_path / "data"
    data.mkdir()
    record = {
        "entry": entry,
        "observed_catalog_revision": "b" * 40,
        "observed_catalog_sha256": "c" * 64,
        "observed_scenarios_sha256": "d" * 64,
        "skill_snapshot": name,
        "skill_snapshot_sha256": hashlib.sha256(content).hexdigest(),
        "scenarios": [{"id": "retired-proof", "dataset_track_id": "source-skill-repository"}],
    }
    (data / "catalog_source_history.json").write_text(
        json.dumps({"schema_version": 1, "versions": [record]}), encoding="utf-8"
    )
    catalog_file, scenario_file = data / "skills_catalog.json", data / "benchmark_scenarios.json"
    catalog_file.write_text("[]", encoding="utf-8")
    scenario_file.write_text("[]", encoding="utf-8")
    artifact.update(source_commit=entry["commit_sha"], scenario_id="retired-proof")
    path = tmp_path / "artifact.json"
    path.write_text(json.dumps(artifact), encoding="utf-8")
    monkeypatch.setattr(check_benchmark_artifact, "ROOT", tmp_path)
    result = check_benchmark_artifact.validate_artifact(path, catalog_file, scenario_file)
    assert result["verdict"] == "artifact_complete", result
    assert any("historical source" in item for item in result["warnings"])
    artifact["artifact_kind"] = "independent_benchmark"
    artifact["independence"].update(
        task_defined_outside_skill=True,
        evaluator_defined_outside_skill=True,
        expected_result_defined_outside_skill=True,
        uses_exact_skill_content_for_expected_result=False,
    )
    path.write_text(json.dumps(artifact), encoding="utf-8")
    result = check_benchmark_artifact.validate_artifact(path, catalog_file, scenario_file)
    assert result["verdict"] == "artifact_incomplete"
    assert "source-skill-repository scenarios are provenance checks, not independent benchmarks" in result["errors"]


@pytest.mark.parametrize("line_endings", ["missing_final_newline", "crlf"])
def test_static_benchmark_check_reports_line_ending_drift(tmp_path, monkeypatch, capsys, line_endings):
    report = run_static_benchmarks.RESULTS_DOC
    text = report.read_text(encoding="utf-8")
    assert text.endswith("\n")
    modified = tmp_path / report.name
    changed = text.removesuffix("\n") if line_endings == "missing_final_newline" else text.replace("\n", "\r\n")
    modified.write_bytes(changed.encode("utf-8"))
    results = load("data/static_benchmark_results.json")
    monkeypatch.setattr(run_static_benchmarks, "RESULTS_DOC", modified)
    monkeypatch.setattr(run_static_benchmarks, "run", lambda *, verbose=False: results)

    assert run_static_benchmarks.main(["--check"]) == 1
    captured = capsys.readouterr()
    assert not captured.out
    assert "docs/benchmark-results.md: stale" in captured.err
    assert "line endings or final newline differ" in captured.err


def test_static_benchmark_results_are_real_and_current():
    results = load("data/static_benchmark_results.json")
    catalog = load("data/skills_catalog.json")
    artifacts = complete_artifacts()
    runtime_paths = {
        path.relative_to(ROOT).as_posix()
        for path, artifact, _ in artifacts
        if artifact["artifact_kind"] == "independent_benchmark"
    }
    provenance_paths = {
        path.relative_to(ROOT).as_posix()
        for path, artifact, _ in artifacts
        if artifact["artifact_kind"] == "provenance_check"
    }
    assert results["summary"]["skill_count"] == len(catalog)
    assert results["summary"]["runtime_artifacts_recorded"] == len(runtime_paths)
    assert results["summary"]["runtime_artifacts_recorded"] >= 10
    assert results["summary"]["runtime_artifacts_passed"] + results["summary"]["runtime_artifacts_failed"] == len(
        runtime_paths
    )
    assert results["summary"]["provenance_artifacts_recorded"] == len(provenance_paths)
    assert results["summary"]["provenance_artifacts_recorded"] >= 10
    assert {item["artifact_path"] for item in results["runtime_artifacts"]} == runtime_paths
    assert {item["artifact_path"] for item in results["provenance_artifacts"]} == provenance_paths
    for item in results["runtime_artifacts"]:
        assert item["artifact_kind"] == "independent_benchmark"
        assert item["benchmark_verdict"] in {"passed", "failed"}
        assert isinstance(item["score_percent"], (int, float))
    assert sum(track["runtime_artifacts_recorded"] for track in results["tracks"]) == len(runtime_paths)
    assert sum(
        item["runtime_artifacts_recorded"] + item["historical_runtime_artifacts_recorded"] for item in results["skills"]
    ) + len(results["retired_skill_runtime_artifacts"]) == len(runtime_paths)
    assert {item["skill_id"] for item in results["skills"]} == {entry["id"] for entry in catalog}
    assert sum(item["static_checks_passed"] for item in results["skills"]) == results["summary"]["static_checks_passed"]
    assert (
        sum(item["quality_fix_point_count"] for item in results["skills"]) == results["summary"]["quality_fix_points"]
    )
    text = (ROOT / "docs" / "benchmark-results.md").read_text(encoding="utf-8")
    assert "Static packaging checks passed" in text
    assert "Independent artifacts reporting a pass" in text
    assert "Independent artifacts reporting a failure" in text
    assert "does not execute the assigned scenario, run SWE-bench tasks, or compare coding agents" in text
    assert "Source-proof artifacts are provenance checks" in text
    quality_text = (ROOT / "docs" / "skill-quality-findings.md").read_text(encoding="utf-8")
    assert "| Skill | Category | Packaging completion % | Failed checks | Review prompts |" in quality_text
    assert "prompts are not independently verified findings" in quality_text


@pytest.mark.parametrize(
    "runner,expected",
    [
        (
            {
                "tool": "tools/create_independent_runtime_batch.py",
                "model_or_runtime": "local-deterministic-runtime-readiness-runner",
            },
            "Package readiness",
        ),
        (
            {"tool": "tools/create_independent_runtime_batch.py", "model_or_runtime": "another-runner"},
            "Other; inspect artifact",
        ),
        (
            {"tool": "another-runner", "model_or_runtime": "local-deterministic-runtime-readiness-runner"},
            "Other; inspect artifact",
        ),
        ({}, "Other; inspect artifact"),
        (None, "Other; inspect artifact"),
    ],
)
def test_report_labels_only_the_known_readiness_runner(runner, expected):
    assert run_static_benchmarks._evidence_kind({"runner": runner}) == expected


def test_report_keeps_an_unclassified_artifact_visible_without_calling_it_a_model_trial():
    results = load("data/static_benchmark_results.json")
    readiness_count = sum(
        run_static_benchmarks._evidence_kind(item) == "Package readiness" for item in results["runtime_artifacts"]
    )
    unknown_count = len(results["runtime_artifacts"]) - readiness_count
    unknown = copy.deepcopy(results["runtime_artifacts"][0])
    unknown["artifact_path"] = "fixture/unknown.json"
    unknown["runner"] = {"tool": "unreviewed", "model_or_runtime": "unreviewed"}
    results["runtime_artifacts"].append(unknown)
    results["summary"]["runtime_artifacts_recorded"] += 1
    results["summary"]["runtime_artifacts_failed"] += 1
    text = run_static_benchmarks.render_results(results)
    assert f"Known deterministic package-readiness artifacts: `{readiness_count}`" in text
    assert f"Other independent artifacts requiring inspection: `{unknown_count + 1}`" in text
    assert "`fixture/unknown.json`" in text
    assert "Other; inspect artifact" in text
    assert "Other artifacts are unclassified here" in text


def test_independent_runtime_batch_is_separate_and_scored():
    manifest = load("artifacts/benchmark-runs/2026-04-17-independent-runtime-readiness-batch-01/manifest.json")
    tasks = load("benchmarks/independent-runtime-readiness/batch-01/tasks.json")
    scenarios = {item["id"]: item for item in load("data/benchmark_scenarios.json")}
    assert manifest["artifact_kind"] == "independent_benchmark"
    assert manifest["summary"]["artifact_count"] == 10
    assert manifest["summary"]["passed"] == 0
    assert manifest["summary"]["failed"] == 10
    assert tasks["task_count"] == manifest["summary"]["artifact_count"]
    assert "excluding visual/browser categories" in tasks["selection_policy"]
    task_by_id = {task["task_id"]: task for task in tasks["tasks"]}
    for item in manifest["artifacts"]:
        artifact_path = ROOT / item["artifact_path"]
        artifact = load(item["artifact_path"])
        result = load(item["result_path"])
        assert artifact_path.is_file()
        assert artifact["artifact_kind"] == "independent_benchmark"
        assert artifact["independence"]["task_defined_outside_skill"] is True
        assert artifact["independence"]["evaluator_defined_outside_skill"] is True
        assert artifact["independence"]["expected_result_defined_outside_skill"] is True
        assert artifact["independence"]["uses_exact_skill_content_for_expected_result"] is False
        assert artifact["scenario_id"] == item["scenario_id"]
        assert scenarios[item["scenario_id"]]["dataset_track_id"] != "source-skill-repository"
        task = task_by_id[result["inputs"]["task_id"]]
        assert task["expected_result"]["all_required_checks_pass"] is True
        assert task["skill_id"] == item["skill_id"]
        assert result["metrics"]["benchmark_verdict"] == item["benchmark_verdict"]
        assert result["metrics"]["score_percent"] == item["score_percent"]
        assert result["outputs"]["blocking_failures"] == item["blocking_failures"]
        assert_real_dataset_snapshot_resolved(result["inputs"]["dataset_snapshot"])


def test_independent_runtime_batch_02_is_category_spread_and_non_overlapping():
    batch_01 = load("artifacts/benchmark-runs/2026-04-17-independent-runtime-readiness-batch-01/manifest.json")
    batch_02 = load("artifacts/benchmark-runs/2026-04-18-independent-runtime-readiness-batch-02/manifest.json")
    tasks = load("benchmarks/independent-runtime-readiness/batch-02/tasks.json")
    catalog = {entry["id"]: entry for entry in load("data/skills_catalog.json")}
    scenarios = {item["id"]: item for item in load("data/benchmark_scenarios.json")}
    batch_01_skill_ids = {item["skill_id"] for item in batch_01["artifacts"]}
    batch_02_skill_ids = {item["skill_id"] for item in batch_02["artifacts"]}

    assert batch_02["artifact_kind"] == "independent_benchmark"
    assert batch_02["summary"]["artifact_count"] == 12
    assert batch_02["summary"]["passed"] == 0
    assert batch_02["summary"]["failed"] == 12
    assert tasks["task_count"] == batch_02["summary"]["artifact_count"]
    assert "category-spread" in tasks["selection_policy"]
    assert "excluding skills already covered" in tasks["selection_policy"]
    assert not (batch_01_skill_ids & batch_02_skill_ids)
    assert (
        len(
            {
                resolve_entry(
                    ROOT, catalog.get(item["skill_id"]), item["skill_id"], load(item["artifact_path"])["source_commit"]
                )[0]["category"]
                for item in batch_02["artifacts"]
            }
        )
        >= 8
    )

    task_by_id = {task["task_id"]: task for task in tasks["tasks"]}
    for item in batch_02["artifacts"]:
        artifact = load(item["artifact_path"])
        result = load(item["result_path"])
        task = task_by_id[result["inputs"]["task_id"]]
        assert artifact["artifact_kind"] == "independent_benchmark"
        assert artifact["runner"]["batch_name"] == batch_02["batch_name"]
        assert artifact["independence"]["uses_exact_skill_content_for_expected_result"] is False
        assert artifact["scenario_id"] == item["scenario_id"]
        assert scenarios[item["scenario_id"]]["dataset_track_id"] != "source-skill-repository"
        assert task["skill_id"] == item["skill_id"]
        assert result["metrics"]["benchmark_verdict"] == item["benchmark_verdict"]
        assert result["metrics"]["score_percent"] == item["score_percent"]
        assert result["outputs"]["blocking_failures"] == item["blocking_failures"]
        assert_real_dataset_snapshot_resolved(result["inputs"]["dataset_snapshot"])


def test_independent_runtime_batch_03_is_next_non_overlapping_group():
    batch_01 = load("artifacts/benchmark-runs/2026-04-17-independent-runtime-readiness-batch-01/manifest.json")
    batch_02 = load("artifacts/benchmark-runs/2026-04-18-independent-runtime-readiness-batch-02/manifest.json")
    batch_03 = load("artifacts/benchmark-runs/2026-04-18-independent-runtime-readiness-batch-03/manifest.json")
    tasks = load("benchmarks/independent-runtime-readiness/batch-03/tasks.json")
    scenarios = {item["id"]: item for item in load("data/benchmark_scenarios.json")}
    earlier_skill_ids = {item["skill_id"] for item in batch_01["artifacts"] + batch_02["artifacts"]}
    batch_03_skill_ids = {item["skill_id"] for item in batch_03["artifacts"]}

    assert batch_03["artifact_kind"] == "independent_benchmark"
    assert batch_03["summary"]["artifact_count"] == 12
    assert batch_03["summary"]["passed"] == 0
    assert batch_03["summary"]["failed"] == 12
    assert tasks["task_count"] == batch_03["summary"]["artifact_count"]
    assert "category-spread" in tasks["selection_policy"]
    assert "excluding skills already covered" in tasks["selection_policy"]
    assert not (earlier_skill_ids & batch_03_skill_ids)

    task_by_id = {task["task_id"]: task for task in tasks["tasks"]}
    blocking_failures = set()
    for item in batch_03["artifacts"]:
        artifact = load(item["artifact_path"])
        result = load(item["result_path"])
        task = task_by_id[result["inputs"]["task_id"]]
        assert artifact["artifact_kind"] == "independent_benchmark"
        assert artifact["runner"]["batch_name"] == batch_03["batch_name"]
        assert artifact["independence"]["uses_exact_skill_content_for_expected_result"] is False
        assert artifact["scenario_id"] == item["scenario_id"]
        assert scenarios[item["scenario_id"]]["dataset_track_id"] != "source-skill-repository"
        assert task["skill_id"] == item["skill_id"]
        assert result["inputs"]["risk_level"] == "likely_non_working"
        assert result["metrics"]["benchmark_verdict"] == item["benchmark_verdict"]
        assert result["metrics"]["score_percent"] == item["score_percent"]
        assert result["outputs"]["blocking_failures"] == item["blocking_failures"]
        blocking_failures.update(item["blocking_failures"])
        assert_real_dataset_snapshot_resolved(result["inputs"]["dataset_snapshot"])
    assert blocking_failures == {"local_markdown_links_resolve", "required_frontmatter_present"}


def test_local_markdown_link_failure_report_is_current():
    report_text = (ROOT / "docs" / "local-markdown-link-failures.md").read_text(encoding="utf-8")
    expected_text = report_local_markdown_link_failures.render_report()
    assert report_text == expected_text
    assert "Runtime artifacts scanned: `34`" in report_text
    assert "Runtime artifacts with local-link failures: `31`" in report_text
    assert "Unique missing targets: `70`" in report_text
    assert "`REPO_URL/blob/BRANCH/file`" in report_text


@pytest.mark.parametrize("invalid_record", ["[]", '{"outputs": {}, "outputs": {}}'])
def test_link_report_keeps_previous_output_if_a_record_is_invalid(
    invalid_record: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    batch = tmp_path / "artifacts" / "benchmark-runs" / "example"
    batch.mkdir(parents=True)
    (batch / "artifact.json").write_text(
        '{"artifact_kind": "independent_benchmark", "outputs": {"path": "result.json"}}', encoding="utf-8"
    )
    (batch / "result.json").write_text(invalid_record, encoding="utf-8")
    report = tmp_path / "report.md"
    report.write_bytes(b"Retained report\n")
    monkeypatch.setattr(report_local_markdown_link_failures, "ROOT", tmp_path)
    monkeypatch.setattr(report_local_markdown_link_failures, "REPORT_PATH", report)

    assert report_local_markdown_link_failures.main([]) == 1
    assert report.read_bytes() == b"Retained report\n"
    assert "Could not report recorded Markdown links" in capsys.readouterr().err


def test_extract_local_links_finds_true_positives():
    text = "See [guide](docs/guide.md) and [api](../api/index.md) for details."
    assert report_local_markdown_link_failures.extract_local_links(text) == [
        "docs/guide.md",
        "../api/index.md",
    ]


def test_extract_local_links_strips_anchors_and_queries():
    text = "[a](page.md#section) and [b](other.md?ref=1) and [c](t.md?x=1#y)"
    assert report_local_markdown_link_failures.extract_local_links(text) == [
        "page.md",
        "other.md",
        "t.md",
    ]


def test_extract_local_links_ignores_urls_images_and_mailto():
    text = (
        "[ext](https://example.com/x) and "
        "![img](images/cover.png) and "
        "[mail](mailto:user@example.com) and "
        "[local](docs/ok.md)"
    )
    # Images and autolinks/URLs/mailto must not be reported as broken-local
    # candidates. Only the final local link survives.
    assert report_local_markdown_link_failures.extract_local_links(text) == ["docs/ok.md"]


def test_local_links_ignore_case_in_external_schemes():
    text = "[guide](hTTps://example.com/guide) [mail](mAiLtO:operator@example.com) [local](Docs/Guide.md#start)"
    assert report_local_markdown_link_failures.extract_local_links(text) == ["Docs/Guide.md"]


@pytest.mark.parametrize(
    ("contents", "offset"),
    [(b"daf\xc3\xa9\nsecond\n", 1), (b"caf\xc3\xa9\r\nsecond\r\n", 6), (b"caf\xc3\xa9\nsecond\n+", 14)],
)
def test_link_report_check_identifies_the_first_differing_byte(tmp_path, monkeypatch, capsys, contents, offset):
    module = report_local_markdown_link_failures
    output = tmp_path / "report.md"
    output.write_bytes(contents)
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "REPORT_PATH", output)
    monkeypatch.setattr(module, "render_report", lambda: "café\nsecond\n")

    assert module.main(["--check"]) == 1
    assert capsys.readouterr().err == f"FAIL: report.md is stale (first differing byte: {offset})\n"
    assert output.read_bytes() == contents


def test_extract_local_links_is_idempotent_and_deterministic():
    text = "[one](a.md) [two](b.md) [one-again](a.md)"
    first = report_local_markdown_link_failures.extract_local_links(text)
    second = report_local_markdown_link_failures.extract_local_links(text)
    assert first == second == ["a.md", "b.md", "a.md"]


def test_render_report_is_deterministic_across_runs():
    """Running render_report twice in the same process yields identical output."""
    a = report_local_markdown_link_failures.render_report()
    b = report_local_markdown_link_failures.render_report()
    assert a == b
    # The report must count real-on-disk artifacts, not hardcoded numbers.
    runtime_results = report_local_markdown_link_failures.iter_runtime_results()
    assert f"Runtime artifacts scanned: `{len(runtime_results)}`" in a


def test_benchmark_artifact_checker_accepts_complete_artifact_and_rejects_incomplete_visual():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        artifact = _complete_provenance_fixture(base)
        artifact_path = base / "artifact.json"
        artifact_path.write_text(json.dumps(artifact), encoding="utf-8")
        assert check_benchmark_artifact.validate_artifact(artifact_path)["verdict"] == "artifact_complete"
        artifact["scenario_requirements"]["visual_or_browser"] = True
        artifact_path.write_text(json.dumps(artifact), encoding="utf-8")
        result = check_benchmark_artifact.validate_artifact(artifact_path)
        assert result["verdict"] == "artifact_incomplete"
        assert any("visual" in error for error in result["errors"])


def test_benchmark_artifact_checker_rejects_missing_required_field():
    """True-positive: dropping a required top-level field must be flagged."""
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        artifact = _complete_provenance_fixture(base)
        del artifact["metrics"]
        artifact_path = base / "artifact.json"
        artifact_path.write_text(json.dumps(artifact), encoding="utf-8")
        result = check_benchmark_artifact.validate_artifact(artifact_path)
        assert result["verdict"] == "artifact_invalid"
        assert any("metrics" in error for error in result["errors"])


def test_benchmark_artifact_checker_rejects_wrong_type_with_json_pointer():
    """True-positive: wrong-typed field is reported with a JSON-Pointer path."""
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        artifact = _complete_provenance_fixture(base)
        artifact["evidence"]["artifact_paths"] = "result.json"  # should be a list
        artifact_path = base / "artifact.json"
        artifact_path.write_text(json.dumps(artifact), encoding="utf-8")
        result = check_benchmark_artifact.validate_artifact(artifact_path)
        assert result["verdict"] == "artifact_incomplete"
        assert any(error.startswith("/evidence/artifact_paths:") for error in result["errors"]), result["errors"]


def test_benchmark_artifact_checker_rejects_bad_sha_pattern():
    """True-positive: a catalog_commit that is not a 40-char hex SHA is rejected."""
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        artifact = _complete_provenance_fixture(base)
        artifact["catalog_commit"] = "not-a-sha"
        artifact_path = base / "artifact.json"
        artifact_path.write_text(json.dumps(artifact), encoding="utf-8")
        result = check_benchmark_artifact.validate_artifact(artifact_path)
        assert result["verdict"] == "artifact_incomplete"
        assert any("catalog_commit" in error for error in result["errors"])


def test_benchmark_artifact_checker_accepts_lookalike_benign_extra_keys():
    """True-negative: extra unknown keys at additionalProperties:true levels are fine."""
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        artifact = _complete_provenance_fixture(base)
        artifact["notes"] = "human-readable context, not schema-defined"
        artifact["metrics"]["custom_score"] = 0.0
        artifact_path = base / "artifact.json"
        artifact_path.write_text(json.dumps(artifact), encoding="utf-8")
        result = check_benchmark_artifact.validate_artifact(artifact_path)
        assert result["verdict"] == "artifact_complete", result


def test_benchmark_artifact_checker_is_idempotent():
    """Running the validator twice on the same artifact yields identical results."""
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        artifact = _complete_provenance_fixture(base)
        artifact_path = base / "artifact.json"
        artifact_path.write_text(json.dumps(artifact), encoding="utf-8")
        a = check_benchmark_artifact.validate_artifact(artifact_path)
        b = check_benchmark_artifact.validate_artifact(artifact_path)
    assert a == b


@pytest.mark.parametrize(
    "field",
    [
        "skill_id",
        "scenario_id",
        "artifact_kind",
        "input_snapshot",
        "execution",
        "runner",
        "independence",
        "evidence",
        "metrics",
        "outputs",
        "scenario_requirements",
    ],
)
def test_artifact_malformed_field_is_rejected_without_crashing(tmp_path, field):
    artifact = _complete_provenance_fixture(tmp_path)
    artifact[field] = []
    path = tmp_path / "artifact.json"
    path.write_text(json.dumps(artifact), encoding="utf-8")
    result = check_benchmark_artifact.validate_artifact(path)
    assert result["verdict"] != "artifact_complete"
    assert result["errors"]


def test_artifact_empty_required_source_path_rejected(tmp_path):
    artifact = _complete_provenance_fixture(tmp_path)
    artifact["source_path"] = ""
    path = tmp_path / "artifact.json"
    path.write_text(json.dumps(artifact), encoding="utf-8")
    result = check_benchmark_artifact.validate_artifact(path)
    assert any(error.startswith("/source_path:") for error in result["errors"])


def test_artifact_missing_schema_fails_closed(tmp_path, monkeypatch):
    artifact = _complete_provenance_fixture(tmp_path)
    path = tmp_path / "artifact.json"
    path.write_text(json.dumps(artifact), encoding="utf-8")
    monkeypatch.setattr(check_benchmark_artifact, "SCHEMA_PATH", tmp_path / "missing.schema.json")
    result = check_benchmark_artifact.validate_artifact(path)
    assert result["verdict"] != "artifact_complete"
    assert any("schema" in error for error in result["errors"])


@pytest.mark.parametrize(
    "constraint,instance,valid",
    [
        ({"type": "string", "maxLength": 3}, "abcd", False),
        ({"type": "string", "maxLength": 3}, "abc", True),
        ({"enum": [1]}, True, False),
        ({"if": {"required": ["x"]}, "then": {"required": ["y"]}}, {"x": 1}, False),
        ({"if": {"required": ["x"]}, "then": {"required": ["y"]}}, {"x": 1, "y": 2}, True),
        ({"$defs": {"value": {"maxLength": 1}}, "$ref": "#/$defs/value"}, "ab", False),
    ],
)
def test_schema_validation_uses_draft_2020_12(tmp_path, monkeypatch, constraint, instance, valid):
    schema = tmp_path / "schema.json"
    schema.write_text(
        json.dumps({"$schema": "https://json-schema.org/draft/2020-12/schema", **constraint}), encoding="utf-8"
    )
    monkeypatch.setattr(check_benchmark_artifact, "SCHEMA_PATH", schema)
    assert bool(check_benchmark_artifact._schema_errors(instance)) is not valid


@pytest.mark.parametrize("constraint", [{"type": "badtype"}, {"$schema": "http://json-schema.org/draft-07/schema#"}])
def test_invalid_or_wrong_dialect_schema_fails_closed(tmp_path, monkeypatch, constraint):
    schema = tmp_path / "schema.json"
    schema.write_text(
        json.dumps({"$schema": "https://json-schema.org/draft/2020-12/schema", **constraint}), encoding="utf-8"
    )
    monkeypatch.setattr(check_benchmark_artifact, "SCHEMA_PATH", schema)
    assert check_benchmark_artifact._schema_errors({})


def test_schema_does_not_fetch_external_references(tmp_path, monkeypatch):
    import socket

    schema = tmp_path / "schema.json"
    schema.write_text(
        json.dumps(
            {"$schema": "https://json-schema.org/draft/2020-12/schema", "$ref": "https://invalid.example/schema"}
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(check_benchmark_artifact, "SCHEMA_PATH", schema)

    def no_network(*args, **kwargs):
        raise AssertionError("schema validation must not use the network")

    monkeypatch.setattr(socket, "socket", no_network)
    assert check_benchmark_artifact._schema_errors({})


def test_schema_errors_use_escaped_json_pointers(tmp_path, monkeypatch):
    schema = tmp_path / "schema.json"
    schema.write_text(
        json.dumps(
            {
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "type": "object",
                "properties": {"a/b": {"type": "string", "maxLength": 1}},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(check_benchmark_artifact, "SCHEMA_PATH", schema)
    assert check_benchmark_artifact._schema_errors({"a/b": "too long"})[0].startswith("/a~1b:")


def test_required_errors_identify_each_missing_field(tmp_path, monkeypatch):
    schema = tmp_path / "schema.json"
    schema.write_text(
        json.dumps(
            {
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "type": "object",
                "properties": {"a/b": {"type": "object", "required": ["x", "y"]}},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(check_benchmark_artifact, "SCHEMA_PATH", schema)
    assert check_benchmark_artifact._schema_errors({"a/b": {}}) == [
        "/a~1b/x: missing required field",
        "/a~1b/y: missing required field",
    ]


def test_artifact_validation_enforces_new_schema_constraints(tmp_path, monkeypatch):
    artifact = _complete_provenance_fixture(tmp_path)
    path = tmp_path / "artifact.json"
    path.write_text(json.dumps(artifact), encoding="utf-8")
    schema = json.loads(check_benchmark_artifact.SCHEMA_PATH.read_text(encoding="utf-8"))
    schema["properties"]["skill_id"]["maxLength"] = 1
    modified = tmp_path / "schema.json"
    modified.write_text(json.dumps(schema), encoding="utf-8")
    monkeypatch.setattr(check_benchmark_artifact, "SCHEMA_PATH", modified)
    result = check_benchmark_artifact.validate_artifact(path)
    assert result["verdict"] != "artifact_complete"
    assert any(error.startswith("/skill_id:") for error in result["errors"])


@pytest.mark.parametrize("number", ["NaN", "Infinity", "-Infinity", "1e999"])
def test_artifact_rejects_nonfinite_numbers(tmp_path, number):
    artifact = _complete_provenance_fixture(tmp_path)
    artifact["metrics"]["custom_score"] = "number-token"
    data = json.dumps(artifact).replace('"number-token"', number)
    path = tmp_path / "artifact.json"
    path.write_text(data, encoding="utf-8")
    result = check_benchmark_artifact.validate_artifact(path)
    assert result["verdict"] == "artifact_invalid"
    assert any("non-finite" in error for error in result["errors"])


def test_artifact_rejects_duplicate_object_keys(tmp_path):
    artifact = _complete_provenance_fixture(tmp_path)
    data = json.dumps(artifact)
    path = tmp_path / "artifact.json"
    path.write_text(data[:-1] + ', "artifact_version": "1.0"}', encoding="utf-8")
    result = check_benchmark_artifact.validate_artifact(path)
    assert result["verdict"] == "artifact_invalid"
    assert any("duplicate" in error for error in result["errors"])


def test_benchmark_artifact_validate_all_passes_on_recorded_artifacts():
    """All real artifacts under artifacts/benchmark-runs must validate."""
    artifact_root = ROOT / "artifacts" / "benchmark-runs"
    total, failed, failures = check_benchmark_artifact._validate_all(
        artifact_root,
        ROOT / "data" / "skills_catalog.json",
        ROOT / "data" / "benchmark_scenarios.json",
    )
    assert failed == 0, failures
    assert total >= 10


def test_benchmark_artifact_all_real_artifacts_preserve_verdict_keys():
    """Every returned verdict dict must carry the stable public keys."""
    for _path, _, result in complete_artifacts():
        assert set(result.keys()) >= {"verdict", "errors", "warnings"}
        assert result["verdict"] == "artifact_complete"
        assert isinstance(result["errors"], list)
        assert isinstance(result["warnings"], list)
