import json

import create_repaired_skill_overlays as repairs
import pytest


def prepare(monkeypatch, tmp_path, paths):
    overlays = tmp_path / "included/repaired/skills"
    artifacts = tmp_path / "artifacts/repaired-skill-readiness" / repairs.RUN_NAME
    overlays.mkdir(parents=True)
    artifacts.mkdir(parents=True)
    monkeypatch.setattr(repairs, "ROOT", tmp_path)
    monkeypatch.setattr(repairs, "REPAIRED_ROOT", overlays)
    monkeypatch.setattr(repairs, "ARTIFACT_ROOT", artifacts)
    manifest = {
        "runner": repairs.RUNNER_ID,
        "run_name": repairs.RUN_NAME,
        "repairs": [{"repaired_path": path} for path in paths],
    }
    (overlays / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return overlays, artifacts


def test_regeneration_preserves_other_maintained_repairs(monkeypatch, tmp_path):
    overlays, artifacts = prepare(monkeypatch, tmp_path, ["included/repaired/skills/legacy"])
    legacy = overlays / "legacy"
    maintained = overlays / "maintained"
    legacy.mkdir()
    maintained.mkdir()
    (legacy / "SKILL.md").write_text("old generated output", encoding="utf-8")
    (maintained / "SKILL.md").write_bytes(b"separate maintained repair\n")
    (artifacts / "old-result.json").write_text("{}", encoding="utf-8")
    repairs.clean_generated_outputs()
    assert not legacy.exists()
    assert (maintained / "SKILL.md").read_bytes() == b"separate maintained repair\n"
    assert not (artifacts / "old-result.json").exists()
    assert artifacts.is_dir()


@pytest.mark.parametrize("escape", ["../outside", "included/repaired/skills", "included/repaired/skills/../../outside"])
def test_invalid_target_stops_before_any_deletion(monkeypatch, tmp_path, escape):
    overlays, artifacts = prepare(monkeypatch, tmp_path, ["included/repaired/skills/legacy", escape])
    legacy = overlays / "legacy"
    legacy.mkdir()
    sentinel = legacy / "SKILL.md"
    sentinel.write_bytes(b"preserve original\n")
    with pytest.raises(ValueError, match="escapes"):
        repairs.clean_generated_outputs()
    assert sentinel.read_bytes() == b"preserve original\n"
    assert artifacts.is_dir()


def test_unknown_generator_cannot_clean_outputs(monkeypatch, tmp_path):
    overlays, artifacts = prepare(monkeypatch, tmp_path, [])
    (overlays / "manifest.json").write_text('{"runner":"different-generator"}', encoding="utf-8")
    with pytest.raises(ValueError, match="ownership manifest"):
        repairs.clean_generated_outputs()
    assert artifacts.is_dir()


def test_artifact_parent_is_not_a_cleanup_target(monkeypatch, tmp_path):
    _, artifacts = prepare(monkeypatch, tmp_path, [])
    monkeypatch.setattr(repairs, "ARTIFACT_ROOT", artifacts.parent)
    with pytest.raises(ValueError, match="artifact cleanup target escapes"):
        repairs.clean_generated_outputs()
    assert artifacts.is_dir()


@pytest.mark.parametrize("kind", ["overlay-file", "artifact-file", "overlay-link"])
def test_cleanup_rejects_invalid_output_types_before_deleting_other_outputs(monkeypatch, tmp_path, kind):
    paths = ["included/repaired/skills/legacy", "included/repaired/skills/invalid"]
    overlays, artifacts = prepare(monkeypatch, tmp_path, paths)
    previous = overlays / "legacy" / "SKILL.md"
    previous.parent.mkdir()
    previous.write_bytes(b"earlier generated overlay\n")
    invalid = overlays / "invalid"
    if kind == "overlay-file":
        invalid.write_bytes(b"ordinary file\n")
    elif kind == "artifact-file":
        artifacts.rmdir()
        artifacts.write_bytes(b"ordinary file\n")
    else:
        unrelated = overlays / "maintained"
        unrelated.mkdir()
        (unrelated / "SKILL.md").write_bytes(b"separate maintained overlay\n")
        try:
            invalid.symlink_to(unrelated, target_is_directory=True)
        except OSError:
            pytest.skip("Directory symlinks are unavailable in this fixture")
    with pytest.raises(ValueError, match="director|linked"):
        repairs.clean_generated_outputs()
    assert previous.read_bytes() == b"earlier generated overlay\n"
    if kind == "overlay-link":
        assert invalid.is_symlink()
        assert (invalid / "SKILL.md").read_bytes() == b"separate maintained overlay\n"


@pytest.mark.parametrize("missing", ["scenarios", "track", "original"])
def test_regeneration_preflights_inputs_before_removing_outputs(monkeypatch, tmp_path, missing):
    overlays, artifacts = prepare(monkeypatch, tmp_path, ["included/repaired/skills/legacy"])
    legacy = overlays / "legacy"
    legacy.mkdir()
    previous = legacy / "SKILL.md"
    previous.write_bytes(b"existing generated overlay\n")
    retained = artifacts / "original-result.json"
    retained.write_bytes(b"{}\n")
    data = tmp_path / "data"
    data.mkdir()
    revision = "a" * 40
    candidate = {"id": "example", "commit_sha": revision, "mirrored_path": "source/example"}
    (data / "skills_catalog.json").write_text(json.dumps([candidate]), encoding="utf-8")
    scenarios = [{"id": "scenario", "dataset_track_id": "track"}]
    (data / "benchmark_scenarios.json").write_text(
        "invalid JSON" if missing == "scenarios" else json.dumps(scenarios), encoding="utf-8"
    )
    (data / "benchmark_tracks.json").write_text(
        json.dumps([] if missing == "track" else [{"id": "track"}]), encoding="utf-8"
    )
    artifact = {"skill_id": "example", "source_commit": revision, "scenario_id": "scenario"}
    source_record = {"artifact_path": tmp_path / "input.json", "artifact": artifact, "result": {"inputs": {}}}
    monkeypatch.setattr(repairs, "failed_runtime_artifacts", lambda: [source_record])
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767000000")
    monkeypatch.setenv("CATALOG_COMMIT", revision)
    outcome = {"scenarios": json.JSONDecodeError, "track": KeyError, "original": FileNotFoundError}
    with pytest.raises(outcome[missing]):
        repairs.run()
    assert previous.read_bytes() == b"existing generated overlay\n"
    assert retained.read_bytes() == b"{}\n"


def test_regeneration_uses_one_failed_artifact_scan(monkeypatch, tmp_path):
    prepare(monkeypatch, tmp_path, [])
    data = tmp_path / "data"
    data.mkdir()
    for name in ("skills_catalog.json", "benchmark_scenarios.json", "benchmark_tracks.json"):
        (data / name).write_text("[]", encoding="utf-8")
    scans = 0

    def scan_failed_artifacts():
        nonlocal scans
        scans += 1
        return []

    monkeypatch.setattr(repairs, "failed_runtime_artifacts", scan_failed_artifacts)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1767000000")
    monkeypatch.setenv("CATALOG_COMMIT", "a" * 40)
    manifest = repairs.run()
    assert manifest["repairs"] == []
    assert scans == 1
