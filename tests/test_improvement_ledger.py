from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import manage_improvement_ledger as ledger
import pytest
from build_catalog import sha256_file, sha256_tree


def entry(skill_id="one", commit="a" * 40):
    return {
        "id": skill_id,
        "commit_sha": commit,
        "skill_dir_sha256": "b" * 64,
        "skill_file_sha256": "c" * 64,
        "category": "coding",
        "source_repo": "example/skills",
        "mirrored_path": f"included/skills/{skill_id}",
    }


def pinned_entry(root: Path, skill_id: str = "one", commit: str = "a" * 40) -> dict[str, str]:
    record = entry(skill_id, commit)
    mirror = root / record["mirrored_path"]
    return {**record, "skill_dir_sha256": sha256_tree(mirror), "skill_file_sha256": sha256_file(mirror / "SKILL.md")}


def test_phase_totals_include_zeroes_and_keep_inapplicable_separate():
    data = ledger.synchronize([entry(), {**entry("two"), "category": "documents"}], {})
    data["skills"]["one"]["research"]["status"] = "complete"
    data["skills"]["two"]["revision"]["status"] = "not_applicable"
    data["skills"]["one"]["evaluation"]["status"] = "in_progress"
    totals = ledger.summary(data)["phase_totals"]
    assert totals["research"] == {"complete": 1, "pending": 1, "in_progress": 0, "not_applicable": 0}
    assert totals["revision"]["not_applicable"] == 1
    assert totals["evaluation"]["in_progress"] == 1
    assert totals["evaluation"]["complete"] == 0
    assert all(sum(counts.values()) == 2 for counts in totals.values())


def test_inventory_covers_each_skill_without_claiming_research():
    result = ledger.synchronize([entry("two"), entry()], {})
    assert list(result["skills"]) == ["one", "two"]
    assert ledger.summary(result)["categories"]["coding"]["research"] == {"pending": 2}
    assert ledger.synchronize([entry(), entry("two")], result) == result


def test_open_reviews_filters_phase_category_and_pages_in_progress_first():
    data = ledger.synchronize(
        [entry("first"), entry("second"), entry("third"), {**entry("fourth"), "category": "documents"}], {}
    )
    skills = data["skills"]
    skills["third"]["revision"]["status"] = "in_progress"
    skills["first"]["revision"]["status"] = "complete"
    report = ledger.open_reviews(data, "revision", "coding", 0, 1)
    assert report["total"] == 2
    assert report["skills"] == [
        {
            "id": "third",
            "category": "coding",
            "source_repo": "example/skills",
            "source_signature": skills["third"]["source_signature"],
            "mirrored_path": "included/skills/third",
            "status": "in_progress",
            "research_resources": None,
        }
    ]
    assert [row["id"] for row in ledger.open_reviews(data, "revision", "coding", 1, 1)["skills"]] == ["second"]
    assert ledger.open_reviews(data, "revision", "coding", 2, 1)["skills"] == []
    assert ledger.open_reviews(data, "research", None, 0, 25)["total"] == 4
    with pytest.raises(ValueError, match="Unknown or empty category"):
        ledger.open_reviews(data, "research", "missing", 0, 25)


def test_changed_inputs_invalidate_reviews_without_losing_previous_work():
    previous = ledger.synchronize([entry()], {})
    previous["skills"]["one"]["research"] = {"status": "complete", "evidence": [{"path": "evidence.json"}]}
    result = ledger.synchronize([entry(commit="d" * 40)], previous)
    assert result["skills"]["one"]["research"]["status"] == "pending"
    assert result["superseded_reviews"][0]["review"]["research"]["status"] == "complete"
    assert previous["skills"]["one"]["research"]["status"] == "complete"


def test_removed_and_restored_skills_preserve_review_state():
    previous = ledger.synchronize([entry()], {})
    previous["skills"]["one"]["revision"]["status"] = "in_progress"
    retired = ledger.synchronize([], previous)
    assert not retired["skills"]
    assert "one" in retired["retired_skills"]
    restored = ledger.synchronize([entry()], retired)
    assert restored["skills"]["one"]["revision"]["status"] == "in_progress"
    assert not restored["retired_skills"]


def test_duplicate_catalog_ids_rejected():
    with pytest.raises(ValueError, match="duplicate"):
        ledger.synchronize([entry(), entry()], {})


def test_time_gate_opens_only_at_exact_restriction_boundary():
    data = {"time_gates": [{"id": "other-repositories", "not_before_utc": "2026-10-02T12:47:13Z"}]}
    assert not ledger.gate_open(data, "other-repositories", ledger.parse_utc("2026-10-02T12:47:12Z"))
    assert ledger.gate_open(data, "other-repositories", ledger.parse_utc("2026-10-02T12:47:13Z"))
    with pytest.raises(ValueError, match="exactly one"):
        ledger.gate_open(data, "unknown", datetime.now(UTC))
    with pytest.raises(ValueError, match="aware"):
        ledger.gate_open(data, "other-repositories", datetime(2026, 10, 2))


@pytest.mark.parametrize("value", ["2026-10-02T12:47:13", "2026-10-02T14:47:13+02:00"])
def test_gate_rejects_ambiguous_or_non_utc_timestamps(value):
    with pytest.raises(ValueError, match="explicit UTC"):
        ledger.parse_utc(value)


def test_finished_status_requires_existing_unchanged_evidence(tmp_path):
    data = ledger.synchronize([entry()], {})
    record = data["skills"]["one"]["revision"]
    record["status"] = "complete"
    assert any("requires evidence" in error for error in ledger.validate(data, tmp_path))
    proof = tmp_path / "research.json"
    proof.write_text("independent evidence", encoding="utf-8")
    record["evidence"] = [{"path": "research.json", "sha256": hashlib.sha256(proof.read_bytes()).hexdigest()}]
    assert not ledger.validate(data, tmp_path)
    proof.write_text("changed", encoding="utf-8")
    assert any("hash mismatch" in error for error in ledger.validate(data, tmp_path))
    record["evidence"] = [{"path": "../outside.json", "sha256": "a" * 64}]
    assert any("external evidence" in error for error in ledger.validate(data, tmp_path))


def test_shared_evidence_is_read_once_and_each_reference_is_checked(tmp_path, monkeypatch):
    data = ledger.synchronize([entry()], {})
    proof = tmp_path / "shared.json"
    proof.write_bytes(b"first result\n")
    expected = hashlib.sha256(proof.read_bytes()).hexdigest()
    review = data["skills"]["one"]
    review["revision"]["evidence"] = [{"path": proof.name, "sha256": expected}]
    review["evaluation"]["evidence"] = [{"path": proof.name, "sha256": "0" * 64}]
    original_open = Path.open
    reads = []

    def observe_open(path, *args, **kwargs):
        mode = args[0] if args else kwargs.get("mode", "r")
        if path == proof and mode == "rb":
            reads.append(path)
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", observe_open)
    assert ledger.validate(data, tmp_path) == ["one/evaluation: evidence hash mismatch"]
    assert reads == [proof]
    proof.write_bytes(b"second result\n")
    assert ledger.validate(data, tmp_path) == [
        "one/revision: evidence hash mismatch",
        "one/evaluation: evidence hash mismatch",
    ]
    assert reads == [proof, proof]


@pytest.mark.parametrize(
    "bad", [[], {"skills": []}, {"skills": {"one": []}}, {"time_gates": {}}, {"time_gates": [None]}]
)
def test_malformed_ledger_returns_validation_errors(bad, tmp_path):
    assert ledger.validate(bad, tmp_path)


def test_invalid_phase_status_does_not_crash_or_overwrite_ledger(tmp_path, capsys):
    data = ledger.synchronize([entry()], {})
    data["skills"]["one"]["research"]["status"] = ["complete"]
    path = tmp_path / "ledger.json"
    original = json.dumps(data)
    path.write_text(original, encoding="utf-8")
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps([entry()]), encoding="utf-8")
    assert ledger.main(["--ledger", str(path), "--catalog", str(catalog), "--json"]) == 1
    assert "invalid status" in capsys.readouterr().out
    assert path.read_text(encoding="utf-8") == original


@pytest.mark.parametrize(
    "bad",
    [
        [],
        {"time_gates": {}},
        {"time_gates": [None]},
        {"time_gates": [{"id": "gate"}]},
        {"time_gates": [{"id": "gate", "not_before_utc": None}]},
    ],
)
def test_malformed_gate_fails_closed(bad):
    with pytest.raises(ValueError):
        ledger.gate_open(bad, "gate", datetime.now(UTC))


def resource_ledger(tmp_path):
    data = ledger.synchronize([entry()], {})
    mirror = tmp_path / data["skills"]["one"]["mirrored_path"]
    mirror.mkdir(parents=True)
    for name in ["SKILL.md", "helper.py"]:
        (mirror / name).write_text("controlled resource", encoding="utf-8")
    data["skills"]["one"]["research"]["resources"] = {
        name: {"sha256": hashlib.sha256((mirror / name).read_bytes()).hexdigest(), "status": "pending"}
        for name in ["SKILL.md", "helper.py"]
    }
    return data, mirror


@pytest.mark.parametrize("change", ["replace", "add", "remove"])
def test_canonical_revalidation_binds_package_to_catalog_source(tmp_path, change):
    mirror = tmp_path / entry()["mirrored_path"]
    mirror.mkdir(parents=True)
    (mirror / "SKILL.md").write_bytes(b"Pinned skill instructions\n")
    helper = mirror / "helper.py"
    helper.write_bytes(b"result = 2 + 2\n")
    data = ledger.synchronize([pinned_entry(tmp_path)], {})
    data, added = ledger.inventory_skills(data, tmp_path, ["one"])
    assert added == 1 and not ledger.validate(data, tmp_path)

    resources = data["skills"]["one"]["research"]["resources"]
    if change == "replace":
        helper.write_bytes(b"result = 3 + 3\n")
        resources["helper.py"]["sha256"] = sha256_file(helper)
    elif change == "add":
        extra = mirror / "extra.txt"
        extra.write_bytes(b"new fixture resource\n")
        resources[extra.name] = {"sha256": sha256_file(extra), "status": "pending"}
    else:
        helper.unlink()
        del resources["helper.py"]

    assert ledger.validate(data, tmp_path) == ["one: mirrored package differs from the catalog source signature"]


def test_resource_inventory_is_pending_and_covers_helpers(tmp_path):
    data, mirror = resource_ledger(tmp_path)
    assert not ledger.validate(data, tmp_path)
    assert data["skills"]["one"]["research"]["status"] == "pending"
    del data["skills"]["one"]["research"]["resources"]["helper.py"]
    assert any("complete mirrored package" in e for e in ledger.validate(data, tmp_path))
    assert (mirror / "helper.py").exists()


def test_resource_review_detects_changed_helpers(tmp_path):
    data, mirror = resource_ledger(tmp_path)
    (mirror / "helper.py").write_text("changed helper", encoding="utf-8")
    assert any("resource hash mismatch" in e for e in ledger.validate(data, tmp_path))


def test_explicit_canonical_resource_hashes_survive_git_line_endings(tmp_path):
    from build_catalog import sha256_file

    data, mirror = resource_ledger(tmp_path)
    (mirror / "helper.py").write_bytes(b"first = 1\r\nsecond = 2\r\n")
    state = data["skills"]["one"]
    pinned = pinned_entry(tmp_path)
    for key in ("skill_dir_sha256", "skill_file_sha256"):
        state["source_signature"][key] = pinned[key]
    research = state["research"]
    research["resource_hash_policy"] = "catalog-canonical-v1"
    for name, record in research["resources"].items():
        file = mirror / name
        record["captured_raw_sha256"] = hashlib.sha256(file.read_bytes()).hexdigest()
        record["sha256"] = sha256_file(file)
    for file in mirror.iterdir():
        file.write_bytes(file.read_bytes().replace(b"\r\n", b"\n"))
    assert not ledger.validate(data, tmp_path)
    helper = mirror / "helper.py"
    helper.write_bytes(helper.read_bytes() + b"\nchanged = True\n")
    assert any("resource hash mismatch" in error for error in ledger.validate(data, tmp_path))


def test_unknown_resource_hash_policy_fails_closed(tmp_path):
    data, _ = resource_ledger(tmp_path)
    data["skills"]["one"]["research"]["resource_hash_policy"] = "unknown"
    assert any("unsupported resource hash policy" in error for error in ledger.validate(data, tmp_path))


@pytest.mark.parametrize("name", ["../outside", "./SKILL.md", "C:/absolute", "helper\\file.py", ""])
def test_resource_paths_are_canonical_and_contained(tmp_path, name):
    data, _ = resource_ledger(tmp_path)
    data["skills"]["one"]["research"]["resources"][name] = {"status": "pending", "sha256": "a" * 64}
    assert any("noncanonical" in e for e in ledger.validate(data, tmp_path))


def test_reviewed_resource_requires_scope_and_complete_review_rejects_pending(tmp_path):
    data, _ = resource_ledger(tmp_path)
    research = data["skills"]["one"]["research"]
    research["resources"]["SKILL.md"]["status"] = "reviewed"
    assert any("concrete review scope" in e for e in ledger.validate(data, tmp_path))
    research["resources"]["SKILL.md"]["review_scope"] = "Complete text and activation contract reviewed"
    assert not ledger.validate(data, tmp_path)
    research["status"] = "complete"
    assert any("pending resources" in e for e in ledger.validate(data, tmp_path))


def test_completed_research_requires_inventory_of_the_entire_package(tmp_path):
    data, _ = resource_ledger(tmp_path)
    research = data["skills"]["one"]["research"]
    resources = research.pop("resources")
    proof = tmp_path / "review.json"
    proof.write_text("Review notes", encoding="utf-8")
    research["status"] = "complete"
    research["evidence"] = [{"path": proof.name, "sha256": hashlib.sha256(proof.read_bytes()).hexdigest()}]

    assert ledger.validate(data, tmp_path) == ["one/research: completed research requires a resource inventory"]

    for resource in resources.values():
        resource.update(status="reviewed", review_scope="Complete controlled resource reviewed")
    research["resources"] = resources
    assert ledger.validate(data, tmp_path) == []


@pytest.mark.parametrize("record", [[], {"status": []}, {"status": "invented"}])
def test_malformed_resource_status_is_reported(tmp_path, record):
    data, _ = resource_ledger(tmp_path)
    data["skills"]["one"]["research"]["resources"]["helper.py"] = record
    assert any("invalid resource status" in e for e in ledger.validate(data, tmp_path))


def test_category_inventory_preserves_existing_work_and_tracks_each_file(tmp_path):
    first = tmp_path / "included/skills/one"
    second = tmp_path / "included/skills/two"
    first.mkdir(parents=True)
    second.mkdir(parents=True)
    (first / "SKILL.md").write_text("first\n", encoding="utf-8")
    (first / "refs").mkdir()
    (first / "refs/example.txt").write_text("example\n", encoding="utf-8")
    cache = first / "refs/__pycache__"
    cache.mkdir()
    (cache / "generated.pyc").write_bytes(b"runtime cache")
    (second / "SKILL.md").write_text("second\n", encoding="utf-8")
    data = ledger.synchronize([pinned_entry(tmp_path), pinned_entry(tmp_path, "two")], {})
    data["skills"]["one"]["research"]["status"] = "in_progress"
    updated, added = ledger.inventory_category(data, tmp_path, "coding")
    assert added == 2
    assert "resources" not in data["skills"]["one"]["research"]
    research = updated["skills"]["one"]["research"]
    assert research["status"] == "in_progress"
    assert set(research["resources"]) == {"SKILL.md", "refs/example.txt"}
    assert all(record["status"] == "pending" for record in research["resources"].values())
    assert not ledger.validate(updated, tmp_path)
    (cache / "generated.pyc").write_bytes(b"changed runtime cache")
    assert not ledger.validate(updated, tmp_path)
    again, added = ledger.inventory_category(updated, tmp_path, "coding")
    assert added == 0
    assert again == updated
    (first / "refs/example.txt").write_text("changed\n", encoding="utf-8")
    assert any("hash mismatch" in error for error in ledger.validate(updated, tmp_path))


def test_category_inventory_refuses_finished_or_unknown_category_without_modification(tmp_path):
    data = ledger.synchronize([entry()], {})
    with pytest.raises(ValueError, match="Unknown or empty category"):
        ledger.inventory_category(data, tmp_path, "missing")
    data["skills"]["one"]["research"]["status"] = "complete"
    with pytest.raises(ValueError, match="finished research"):
        ledger.inventory_category(data, tmp_path, "coding")
    assert "resources" not in data["skills"]["one"]["research"]


def test_inventory_cli_writes_only_after_validation(tmp_path, monkeypatch, capsys):
    root = tmp_path / "repo"
    mirror = root / "included/skills/one"
    mirror.mkdir(parents=True)
    guide = mirror / "SKILL.md"
    guide.write_bytes(b"first\n")
    pinned = pinned_entry(root)
    guide.write_bytes(b"first\r\n")
    catalog = root / "catalog.json"
    catalog.write_text(json.dumps([pinned]), encoding="utf-8")
    path = root / "ledger.json"
    data = ledger.synchronize([pinned], {})
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(ledger, "ROOT", root)
    arguments = ["--ledger", str(path), "--catalog", str(catalog)]
    assert ledger.main([*arguments, "--inventory-category", "coding", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["resource_inventories_added"] == 1
    committed = path.read_bytes()
    assert ledger.main([*arguments, "--check", "--json"]) == 0
    capsys.readouterr()
    assert path.read_bytes() == committed
    assert ledger.main([*arguments, "--inventory-category", "unknown", "--json"]) == 1
    capsys.readouterr()
    assert path.read_bytes() == committed


def test_selected_skill_inventory_is_scoped_and_idempotent(tmp_path):
    for skill_id in ("one", "two"):
        mirror = tmp_path / "included/skills" / skill_id
        mirror.mkdir(parents=True)
        (mirror / "SKILL.md").write_text(skill_id, encoding="utf-8")
    data = ledger.synchronize([pinned_entry(tmp_path), pinned_entry(tmp_path, "two")], {})
    updated, added = ledger.inventory_skills(data, tmp_path, ["two", "two"])
    assert added == 1
    assert "resources" not in updated["skills"]["one"]["research"]
    assert updated["skills"]["two"]["research"]["resources"]["SKILL.md"]["status"] == "pending"
    assert not ledger.validate(updated, tmp_path)
    assert ledger.inventory_skills(updated, tmp_path, ["two"]) == (updated, 0)
    with pytest.raises(ValueError, match="Unknown or empty skill selection"):
        ledger.inventory_skills(data, tmp_path, ["two", "unknown"])
    assert "resources" not in data["skills"]["two"]["research"]


def test_selected_skill_inventory_cli_refuses_unknown_without_writing(tmp_path, monkeypatch, capsys):
    root = tmp_path / "repo"
    mirror = root / "included/skills/one"
    mirror.mkdir(parents=True)
    (mirror / "SKILL.md").write_text("first\n", encoding="utf-8")
    pinned = pinned_entry(root)
    catalog = root / "catalog.json"
    catalog.write_text(json.dumps([pinned]), encoding="utf-8")
    path = root / "ledger.json"
    path.write_text(json.dumps(ledger.synchronize([pinned], {})), encoding="utf-8")
    monkeypatch.setattr(ledger, "ROOT", root)
    arguments = ["--ledger", str(path), "--catalog", str(catalog)]
    before = path.read_bytes()
    assert ledger.main([*arguments, "--inventory-skill", "one", "--inventory-skill", "unknown", "--json"]) == 1
    assert path.read_bytes() == before
    capsys.readouterr()
    assert ledger.main([*arguments, "--inventory-skill", "one", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["resource_inventories_added"] == 1
    assert ledger.main([*arguments, "--check", "--json"]) == 0


@pytest.mark.parametrize(
    ("resource", "diagnostic"),
    [
        ("helper.py", "catalog source signature"),
        ("SKILL.md", "catalog source signature"),
        ("nested/SKILL.md", "catalog package boundary"),
    ],
)
def test_inventory_cli_rejects_changed_mirror_without_writes(tmp_path, monkeypatch, capsys, resource, diagnostic):
    entries = []
    for skill_id in ("one", "two"):
        mirror = tmp_path / "included/skills" / skill_id
        mirror.mkdir(parents=True)
        (mirror / "SKILL.md").write_text("Original guide\n", encoding="utf-8")
        (mirror / "helper.py").write_text("value = 1\n", encoding="utf-8")
        entries.append(pinned_entry(tmp_path, skill_id))
    catalog = tmp_path / "catalog.json"
    path = tmp_path / "ledger.json"
    directory = ledger.review_directory(path)
    directory.mkdir()
    ledger.write_json(catalog, entries)
    ledger.write_json(path, ledger.synchronize(entries, {}))
    before = path.read_bytes()
    changed = tmp_path / "included/skills/two" / resource
    changed.parent.mkdir(parents=True, exist_ok=True)
    changed.write_text("Changed file\n", encoding="utf-8")
    monkeypatch.setattr(ledger, "ROOT", tmp_path)

    assert ledger.main(["--ledger", str(path), "--catalog", str(catalog), "--inventory-category", "coding"]) == 1
    assert diagnostic in capsys.readouterr().out
    assert path.read_bytes() == before
    assert not list(directory.iterdir())


@pytest.fixture
def review_workspace(tmp_path, monkeypatch):
    mirror = tmp_path / entry()["mirrored_path"]
    mirror.mkdir(parents=True)
    (mirror / "SKILL.md").write_text("First source\n", encoding="utf-8")
    pinned = pinned_entry(tmp_path)
    data = ledger.synchronize([pinned], {})
    path = tmp_path / "ledger.json"
    catalog = tmp_path / "catalog.json"
    ledger.write_json(path, data)
    ledger.write_json(catalog, [pinned])
    directory = ledger.review_directory(path)
    directory.mkdir()
    monkeypatch.setattr(ledger, "ROOT", tmp_path)
    return data, path, catalog, directory, ["--ledger", str(path), "--catalog", str(catalog)]


def test_list_open_uses_effective_reviews_without_writing(review_workspace, tmp_path, capsys):
    data, path, catalog, directory, args = review_workspace
    updated, _ = ledger.inventory_skills(data, tmp_path, ["one"])
    research = updated["skills"]["one"]["research"]
    research["status"] = "in_progress"
    research["resources"]["SKILL.md"].update(status="reviewed", review_scope="Read the exact fixture source")
    review_path = directory / "one.json"
    ledger.write_json(review_path, ledger.review_record(data["skills"]["one"], {"research": research}))
    ledger_bytes, review_bytes = path.read_bytes(), review_path.read_bytes()

    assert ledger.main([*args, "--list-open", "research"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["total"] == 1
    assert report["limit"] == 25
    [row] = report["skills"]
    assert row["status"] == "in_progress"
    assert row["research_resources"] == {"inventoried": 1, "reviewed": 1}
    assert ledger.main([*args, "--list-open", "research", "--summary"]) == 0
    compact = json.loads(capsys.readouterr().out)
    assert compact == {
        **report,
        "skills": [{name: row[name] for name in ("id", "category", "status", "research_resources")}],
    }

    ledger.write_json(catalog, [pinned_entry(tmp_path, commit="d" * 40)])
    assert ledger.main([*args, "--list-open", "research"]) == 1
    assert "ledger coverage is stale" in json.loads(capsys.readouterr().out)["errors"][0]
    assert path.read_bytes() == ledger_bytes and review_path.read_bytes() == review_bytes
    assert not (tmp_path / ".venv").exists()


@pytest.mark.parametrize(
    "flags",
    [
        ["--limit", "3"],
        ["--summary"],
        ["--list-open", "revision", "--limit", "0"],
        ["--list-open", "evaluation", "--offset", "-1"],
        ["--list-open", "research", "--gate", "example"],
    ],
)
def test_list_open_rejects_misused_filters_before_any_write(flags, review_workspace, tmp_path, capsys):
    _, path, _, directory, args = review_workspace
    original = path.read_bytes()
    with pytest.raises(SystemExit) as exc:
        ledger.main([*args, *flags])
    assert exc.value.code == 2
    assert "error:" in capsys.readouterr().err
    assert path.read_bytes() == original
    assert not list(directory.iterdir()) and not (tmp_path / ".venv").exists()


@pytest.mark.parametrize(
    "flags",
    [
        ["--at", "2026-10-02T12:47:13Z"],
        ["--check", "--gate", "example"],
        ["--inventory-skill", "one", "--gate", "example"],
        ["--show-skill", "one", "--at", "2026-10-02T12:47:13Z"],
    ],
)
def test_gate_options_reject_wrong_modes_without_writes(flags, review_workspace, tmp_path, capsys):
    _, path, _, directory, args = review_workspace
    original = path.read_bytes()
    with pytest.raises(SystemExit) as exc:
        ledger.main([*args, *flags])
    assert exc.value.code == 2
    assert "error:" in capsys.readouterr().err
    assert path.read_bytes() == original
    assert not list(directory.iterdir()) and not (tmp_path / ".venv").exists()


@pytest.mark.parametrize("flags", [["--gate", ""], ["--gate", "example", "--at", ""]])
def test_explicit_empty_gate_arguments_never_select_synchronization(flags, review_workspace, tmp_path, capsys):
    _, path, _, directory, args = review_workspace
    original = path.read_bytes()
    assert ledger.main([*args, *flags]) == 1
    assert json.loads(capsys.readouterr().out)["errors"]
    assert path.read_bytes() == original
    assert not list(directory.iterdir()) and not (tmp_path / ".venv").exists()


def test_gate_cli_checks_exact_boundary_without_catalog_or_review_writes(review_workspace, tmp_path, capsys):
    data, path, catalog, directory, args = review_workspace
    data["time_gates"] = [{"id": "example", "not_before_utc": "2026-10-02T12:47:13Z"}]
    ledger.write_json(path, data)
    original = path.read_bytes()
    catalog.unlink()

    for timestamp, exit_code, eligible in [
        ("2026-10-02T12:47:12Z", 3, False),
        ("2026-10-02T12:47:13Z", 0, True),
    ]:
        assert ledger.main([*args, "--gate", "example", "--at", timestamp]) == exit_code
        assert json.loads(capsys.readouterr().out) == {"gate": "example", "eligible": eligible}
    assert path.read_bytes() == original
    assert not list(directory.iterdir()) and not (tmp_path / ".venv").exists()


def test_review_file_activates_complete_research_and_validates_evidence(review_workspace, tmp_path, capsys):
    data, path, _, directory, args = review_workspace
    updated, _ = ledger.inventory_skills(data, tmp_path, ["one"])
    research = updated["skills"]["one"]["research"]
    proof = tmp_path / "review.txt"
    proof.write_bytes(b"Scoped review")
    research["resources"]["SKILL.md"].update(status="reviewed", review_scope="Read the exact fixture source")
    research.update(
        status="complete", evidence=[{"path": proof.name, "sha256": hashlib.sha256(proof.read_bytes()).hexdigest()}]
    )
    record = ledger.review_record(data["skills"]["one"], {"research": research})
    ledger.write_json(directory / "one.json", record)
    before = path.read_bytes()

    assert ledger.main([*args, "--show-skill", "one"]) == 0
    assert json.loads(capsys.readouterr().out)["research"] == research
    assert ledger.main([*args, "--check", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["categories"]["coding"]["research"] == {"complete": 1}
    assert ledger.main(args) == 0
    assert path.read_bytes() == before
    assert ledger.read_ledger(path) == updated
    capsys.readouterr()
    proof.write_bytes(b"Unreviewed replacement")
    assert ledger.main([*args, "--check", "--json"]) == 1
    assert "evidence hash mismatch" in capsys.readouterr().out


def test_review_file_rejects_a_conflicting_baseline_or_unknown_source(review_workspace, capsys):
    data, path, _, directory, args = review_workspace
    state = data["skills"]["one"]
    record = ledger.review_record(state, {"revision": {"status": "in_progress", "evidence": []}})
    review_path = directory / "one.json"
    ledger.write_json(review_path, record)
    state["revision"]["status"] = "complete"
    ledger.write_json(path, data)
    before = path.read_bytes()
    assert ledger.main(args) == 1
    assert "changed baseline phases" in capsys.readouterr().out
    assert path.read_bytes() == before

    record["source_signature"] = {**record["source_signature"], "commit_sha": "d" * 40}
    ledger.write_json(review_path, record)
    assert ledger.main([*args, "--check", "--json"]) == 1
    assert "active or archived source" in capsys.readouterr().out


@pytest.mark.parametrize("remove", [False, True])
def test_source_synchronization_keeps_the_review_in_history(review_workspace, remove, capsys):
    data, path, catalog, directory, args = review_workspace
    revision = {"status": "in_progress", "evidence": []}
    review_path = directory / "one.json"
    ledger.write_json(review_path, ledger.review_record(data["skills"]["one"], {"revision": revision}))
    original_review = review_path.read_bytes()
    ledger.write_json(catalog, [] if remove else [pinned_entry(path.parent, commit="d" * 40)])
    assert ledger.main([*args, "--check"]) == 1
    assert "error" in capsys.readouterr().out
    assert ledger.main(args) == 0
    effective = ledger.read_ledger(path)
    if remove:
        assert effective["retired_skills"]["one"]["revision"] == revision
        ledger.write_json(catalog, [pinned_entry(path.parent)])
        assert ledger.main(args) == 0
        assert ledger.read_ledger(path)["skills"]["one"]["revision"] == revision
    else:
        assert effective["skills"]["one"]["revision"]["status"] == "pending"
        assert effective["superseded_reviews"][0]["review"]["revision"] == revision
    assert ledger.main([*args, "--check"]) == 0
    assert review_path.read_bytes() == original_review


def test_review_inventory_updates_one_record_and_serializes_writers(review_workspace, capsys):
    data, path, _, directory, args = review_workspace
    revision = {"status": "in_progress", "evidence": []}
    review_path = directory / "one.json"
    ledger.write_json(review_path, ledger.review_record(data["skills"]["one"], {"revision": revision}))
    before = (path.read_bytes(), review_path.read_bytes())
    staging = directory.parent / ".venv" / directory.name
    staging.mkdir(parents=True)
    with ledger._writer_guard(staging):
        assert ledger.main([*args, "--inventory-skill", "one"]) == 1
    assert (path.read_bytes(), review_path.read_bytes()) == before
    capsys.readouterr()

    assert ledger.main([*args, "--inventory-skill", "one", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["resource_inventories_added"] == 1
    after = review_path.read_bytes()
    assert path.read_bytes() == before[0]
    effective = ledger.read_ledger(path)["skills"]["one"]
    assert effective["revision"] == revision
    assert effective["research"]["resources"]["SKILL.md"]["status"] == "pending"
    assert ledger.main([*args, "--inventory-skill", "one", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["resource_inventories_added"] == 0
    assert review_path.read_bytes() == after


def test_review_record_is_independent_of_mutated_inputs():
    base = ledger.synchronize([entry()], {})["skills"]["one"]
    replacement: dict[str, Any] = {
        "revision": {"status": "in_progress", "evidence": [{"path": "evidence.json", "sha256": "a" * 64}]}
    }
    record = ledger.review_record(base, replacement)
    expected = json.loads(json.dumps(record))
    base["source_signature"]["commit_sha"] = "b" * 40
    replacement["revision"]["evidence"][0]["sha256"] = "c" * 64
    assert record == expected


def test_synchronize_rejects_overlapping_active_and_retired_ids(tmp_path):
    data = ledger.synchronize([entry()], {})
    data["retired_skills"]["one"] = json.loads(json.dumps(data["skills"]["one"]))
    before = json.loads(json.dumps(data))
    with pytest.raises(ValueError, match="active and retired skill IDs must be disjoint"):
        ledger.synchronize([entry()], data)
    assert data == before
    assert "active and retired skill IDs must be disjoint" in ledger.validate(data, tmp_path)


def test_apply_reviews_requires_object_even_when_no_overlays():
    with pytest.raises(ValueError, match="ledger root must be an object"):
        ledger.apply_reviews(json.loads("[]"), {})


@pytest.mark.parametrize("version", [True, 1.0, "1"])
def test_validate_requires_exact_integer_ledger_version(tmp_path, version):
    assert ledger.validate({"ledger_version": version, "skills": {}, "time_gates": []}, tmp_path) == [
        "unsupported ledger_version"
    ]


@pytest.mark.parametrize(
    "phase,category,offset,limit",
    [
        ("unknown", None, 0, 1),
        ("research", None, -1, 1),
        ("research", None, 0, 0),
        ("research", None, True, 1),
        ("research", None, 0, True),
        ("research", 4, 0, 1),
    ],
)
def test_direct_open_reviews_rejects_invalid_page_contract(phase, category, offset, limit):
    data = ledger.synchronize([entry()], {})
    with pytest.raises(ValueError):
        ledger.open_reviews(data, phase, category, offset, limit)


def test_review_cursor_visits_each_entry_once_across_page_sizes():
    data = ledger.synchronize([entry(str(i)) for i in range(13)], {})
    data["skills"]["7"]["revision"]["status"] = "in_progress"
    data["skills"]["2"]["revision"]["status"] = "complete"
    page = ledger.open_reviews(data, "revision", None, 0, 3, summary_only=True)
    ids = [row["id"] for row in page["skills"]]
    data["skills"] = dict(reversed(data["skills"].items()))
    while page["next_cursor"] is not None:
        page = ledger.open_reviews(data, "revision", None, 0, 5, cursor=page["next_cursor"])
        assert page["offset"] == len(ids)
        ids.extend(row["id"] for row in page["skills"])
    assert ids == ["7", "0", "1", "10", "11", "12", "3", "4", "5", "6", "8", "9"]


@pytest.mark.parametrize("change", ["status", "replacement", "source", "scope", "phase", "category", "position"])
def test_review_cursor_rejects_drift_even_at_same_count(change):
    data = ledger.synchronize([entry("a"), entry("b"), entry("c")], {})
    cursor = ledger.open_reviews(data, "research", None, 0, 1)["next_cursor"]
    phase, category = "research", None
    if change == "status":
        data["skills"]["c"]["research"]["status"] = "in_progress"
    elif change == "replacement":
        data["skills"]["d"] = data["skills"].pop("a")
    elif change == "source":
        data["skills"]["b"]["source_signature"]["commit_sha"] = "e" * 40
    elif change == "scope":
        data["skills"]["a"]["research"]["open_work"] = ["Review the revised sample."]
    elif change == "phase":
        phase = "revision"
    elif change == "category":
        category = "coding"
    else:
        cursor = "2" + cursor[1:]
    with pytest.raises(ValueError, match="cursor"):
        ledger.open_reviews(data, phase, category, 0, 1, cursor=cursor)


@pytest.mark.parametrize("bad", ["", "0", "2:", "1:" + "g" * 64, "9" * 5000 + ":" + "f" * 64, True])
def test_review_cursor_rejects_invalid_values(bad):
    with pytest.raises(ValueError, match="cursor"):
        ledger.open_reviews(ledger.synchronize([entry()], {}), "revision", None, 0, 1, cursor=bad)


def test_batch_lookup_and_cursor_read_effective_evidence_once(review_workspace, tmp_path, capsys, monkeypatch):
    _, path, catalog, directory, args = review_workspace
    entries = [pinned_entry(tmp_path), entry("two"), entry("three")]
    data = ledger.synchronize(entries, {})
    ledger.write_json(catalog, entries)
    ledger.write_json(path, data)
    updated, _ = ledger.inventory_skills(data, tmp_path, ["one"])
    phase = updated["skills"]["one"]["research"]
    phase["status"] = "in_progress"
    ledger.write_json(directory / "one.json", ledger.review_record(data["skills"]["one"], {"research": phase}))
    validated = []
    validate = ledger.validate

    def track(*args, **kwargs):
        validated.append(1)
        return validate(*args, **kwargs)

    monkeypatch.setattr(ledger, "validate", track)
    assert ledger.main([*args, "--show-skills", "two", "one"]) == 0
    assert validated == [1]
    result = json.loads(capsys.readouterr().out)
    assert result == {k: updated["skills"][k] for k in ("one", "two")}
    for bad in (["one", "unknown"], ["one", "one"]):
        assert ledger.main([*args, "--show-skills", *bad]) == 1
        assert list(json.loads(capsys.readouterr().out)) == ["errors"]
    lookup = [*args, "--list-open", "research"]
    assert ledger.main([*lookup, "--limit", "1"]) == 0
    cursor = json.loads(capsys.readouterr().out)["next_cursor"]
    assert ledger.main([*lookup, "--cursor", cursor, "--summary"]) == 0
    assert [row["id"] for row in json.loads(capsys.readouterr().out)["skills"]] == ["three", "two"]
    assert ledger.main([*lookup, "--cursor", "wrong"]) == 1
    assert list(json.loads(capsys.readouterr().out)) == ["errors"]
    assert not (tmp_path / ".venv").exists()


@pytest.mark.parametrize("flags", [["--cursor", "a"], ["--list-open", "revision", "--offset", "0", "--cursor", "a"]])
def test_cursor_requires_list_open_without_offset(flags):
    with pytest.raises(SystemExit) as exc:
        ledger.main(flags)
    assert exc.value.code == 2
