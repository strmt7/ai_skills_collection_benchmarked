"""Nonblank metadata identities and unambiguous README snapshot diagnostics."""

import json

import pytest
import validate_catalog as catalog


@pytest.mark.parametrize("identity", [" ", "\t\n"])
def test_index_rejects_blank_identity_without_rewriting_valid_text(identity):
    report = catalog.Report()
    rows = [{"id": identity}, {"id": " exact identity "}]
    assert catalog._index_rows(report, rows, "id", "example") == {" exact identity ": rows[1]}
    assert report.errors == ["example row 1 requires a nonempty id"]


@pytest.mark.parametrize("text", [" ", "\t\n"])
def test_required_metadata_rejects_blank_text(text):
    report = catalog.Report()
    assert not catalog._required_text_fields(report, {"name": text}, ("name",), "entry")
    assert report.errors == ["entry requires nonempty text in name"]


@pytest.fixture
def valid_readme(monkeypatch, tmp_path):
    monkeypatch.setattr(catalog, "ROOT", tmp_path)
    return (
        "Early alpha\n\n"
        "| Collection snapshot | Count |\n"
        "| --- | --- |\n"
        "| Source-backed skills, mirrors and compact entrypoints | 1 each |\n"
        "| Skill categories | 1 |\n"
        "| Selected repository entries | 1 |\n"
        "| Scenario templates | 3 |\n"
        "| Minimum scenarios per covered skill | 3 |\n\n"
        "[Selected](docs/selected-skills.md) [Findings](docs/skill-risk-findings.md) "
        "[Audit](docs/immutable-audit-model.md)\n"
    )


@pytest.mark.parametrize(
    ("duplicate", "expected"),
    [
        ("| Scenario templates | 3 |\n", "README Scenario templates is duplicated"),
        ("| Collection snapshot | Count |\n", "README contains multiple collection snapshot headings"),
    ],
)
def test_snapshot_rejects_repeated_rows_or_headings(valid_readme, duplicate, expected):
    entries = [{"category": "Documents", "selected_subset": True}]
    report = catalog.Report()
    catalog.validate_readme(report, valid_readme, entries, 3)
    assert report.ok()
    first, separator, rest = valid_readme.partition("\n\n[Selected]")
    changed = first + "\n" + duplicate.rstrip("\n") + separator + rest
    report = catalog.Report()
    catalog.validate_readme(report, changed, entries, 3)
    assert report.errors == [expected]


def test_snapshot_heading_must_be_a_complete_line(valid_readme):
    entries = [{"category": "Documents", "selected_subset": True}]
    report = catalog.Report()
    changed = valid_readme.replace("| Collection snapshot", "Text | Collection snapshot")
    catalog.validate_readme(report, changed, entries, 3)
    assert "README Scenario templates is stale" in report.errors


def test_snapshot_detects_duplicate_even_when_one_count_is_malformed(valid_readme):
    entries = [{"category": "Documents", "selected_subset": True}]
    report = catalog.Report()
    changed = valid_readme.replace(
        "| Scenario templates | 3 |", "| Scenario templates | unknown |\n| Scenario templates | 3 |"
    )
    catalog.validate_readme(report, changed, entries, 3)
    assert report.errors == ["README Scenario templates is duplicated"]


def test_blank_assignment_is_reported_as_invalid_metadata(monkeypatch, capsys):
    load = catalog.load
    assignments = load("data/benchmark_assignments.json")
    identity = assignments[0]["skill_id"]
    assignments[0]["scenario_ids"] = [" "]
    monkeypatch.setattr(
        catalog, "load", lambda path: assignments if path == "data/benchmark_assignments.json" else load(path)
    )
    assert catalog.main(["--json"]) == 1
    errors = json.loads(capsys.readouterr().out)["errors"]
    assert f"assignment {identity} requires a list of nonempty scenario IDs" in errors
