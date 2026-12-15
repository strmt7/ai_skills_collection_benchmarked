"""Keep catalog and lock verification consistent about each mirrored file's bytes."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import build_catalog
import pytest
import validate_catalog
import validate_source_lock


@pytest.fixture
def mirror(tmp_path, monkeypatch):
    group = ("Example", "Tests", "entry")
    entry = {
        "id": "example",
        "name": "Example",
        "description": "Check a local fixture",
        "install_name": group[2],
        "category": group[0],
        "subcategory": group[1],
        "mirrored_path": build_catalog.skill_mirror_path(*group),
        "agent_ready_path": build_catalog.skill_agent_ready_path(*group),
        "commit_sha": "a" * 40,
        "source_repo": "example/example",
        "source_path": "skill/SKILL.md",
        "source_url": "https://example.org/skill",
        "immutable_source_url": "https://example.org/pinned/skill",
        "source_tier": "example",
        "source_group": "example",
        "selected_ref": "main",
        "selection_policy": "example",
        "selected_subset": False,
        "has_required_frontmatter": False,
        "benchmark_status": "artifact_gated",
        "benchmark_scenarios": ["example-task"],
    }
    folder = tmp_path / entry["mirrored_path"]
    folder.mkdir(parents=True)
    skill = folder / "SKILL.md"
    skill.write_bytes(b"Example\r\n")
    resource = folder / "example.txt"
    resource.write_bytes(b"Independent resource\n")
    modes = {"SKILL.md": "100644", "example.txt": "100644"}
    entry["file_modes"] = modes
    entry["skill_file_sha256"] = build_catalog.sha256_file(skill)
    entry["skill_dir_sha256"] = build_catalog.sha256_tree(folder, file_modes=modes)
    wrapper = tmp_path / entry["agent_ready_path"]
    wrapper.parent.mkdir(parents=True)
    wrapper.write_bytes(build_catalog.render_agent_ready_skill(entry).encode("utf-8"))
    data = tmp_path / "data"
    data.mkdir()
    (data / "skills_catalog.json").write_text(json.dumps([entry]), encoding="utf-8")
    monkeypatch.setattr(validate_catalog, "ROOT", tmp_path)
    monkeypatch.setattr(validate_source_lock, "ROOT", tmp_path)
    return entry, skill, resource


@pytest.fixture
def reads(monkeypatch):
    counts: Counter[Path] = Counter()
    read = build_catalog.sanitized_file_bytes

    def observe(path: Path, **options) -> bytes:
        counts[path] += 1
        return read(path, **options)

    monkeypatch.setattr(build_catalog, "sanitized_file_bytes", observe)
    return counts


def check_mirror(validator, entry):
    if validator == "catalog":
        return validate_catalog._collect_entry_errors(entry, {})
    report = validate_source_lock.Report()
    validate_source_lock.validate_mirrors({"sources": [{"skills": [entry]}]}, report)
    return report.errors


@pytest.mark.parametrize("validator", ["catalog", "lock"])
def test_verify_each_resource_once_and_recheck_next_invocation(mirror, reads, validator):
    entry, skill, resource = mirror
    assert check_mirror(validator, entry) == []
    assert reads == {skill: 1, resource: 1}
    resource.write_bytes(b"Different resource\n")
    errors = check_mirror(validator, entry)
    assert len(errors) == 1 and "directory hash mismatch" in errors[0]
    assert reads == {skill: 2, resource: 2}
    skill.write_bytes(b"Changed\n")
    errors = check_mirror(validator, entry)
    assert len(errors) == 2 and "SKILL.md hash mismatch" in errors[0] and "directory hash mismatch" in errors[1]
    assert reads == {skill: 3, resource: 3}


@pytest.mark.parametrize("validator", ["catalog", "lock"])
@pytest.mark.parametrize("failing", ["SKILL.md", "example.txt"])
def test_resource_read_failure_is_a_scoped_diagnostic(mirror, monkeypatch, validator, failing):
    entry, skill, _ = mirror
    read = build_catalog.sanitized_file_bytes

    def unavailable(path: Path, **options) -> bytes:
        if path == skill.parent / failing:
            raise OSError("interrupted resource read")
        return read(path, **options)

    monkeypatch.setattr(build_catalog, "sanitized_file_bytes", unavailable)
    errors = check_mirror(validator, entry)
    assert len(errors) == 1
    assert entry["id"] in errors[0] and "interrupted resource read" in errors[0]


def test_staged_source_uses_the_same_entrypoint_digest(mirror, reads, monkeypatch):
    entry, skill, resource = mirror
    checkout = skill.parent.parent
    source = {
        "repo": entry["source_repo"],
        "commit_sha": entry["commit_sha"],
        "tree_sha": "b" * 40,
        "local_dir": checkout.name,
        "origin_url": "https://github.com/example/example.git",
        "skills": [{**entry, "source_path": skill.relative_to(checkout).as_posix()}],
    }
    git_results = {
        ("rev-parse", "--show-toplevel"): str(checkout),
        ("rev-parse", "HEAD"): source["commit_sha"],
        ("rev-parse", "HEAD^{tree}"): source["tree_sha"],
        ("config", "--get", "remote.origin.url"): source["origin_url"],
    }
    monkeypatch.setattr(validate_source_lock, "run_git", lambda root, *args: git_results[args])
    lock = {"lock_version": 2, "sources": [source]}
    report = validate_source_lock.Report()
    validate_source_lock.validate_live_checkouts(lock, checkout.parent, strict=False, report=report)
    assert not report.errors and report.checked_source_skills == 1
    assert reads == {skill: 1, resource: 1}
    skill.write_bytes(b"Changed entrypoint\n")
    validate_source_lock.validate_live_checkouts(lock, checkout.parent, strict=False, report=report)
    assert report.errors == ["example: upstream SKILL.md hash mismatch", "example: upstream directory hash mismatch"]


def test_entrypoint_policy_and_content_use_one_read_per_path(mirror, tmp_path, monkeypatch):
    entry = mirror[0]
    actual = tmp_path / entry["agent_ready_path"]
    extra = tmp_path / "included/agent-ready/orphan/SKILL.md"
    extra.parent.mkdir()
    extra.write_bytes(b"Use a parallel agent")
    actual.write_bytes(b"subagent")
    observed: Counter[Path] = Counter()
    read = Path.read_bytes

    def counted(path):
        observed[path] += 1
        return read(path)

    monkeypatch.setattr(Path, "read_bytes", counted)
    report = validate_catalog.Report()
    validate_catalog._check_entrypoints(report, [entry])
    assert observed == {extra: 1, actual: 1}
    assert sorted(error.split(": ")[-1] for error in report.errors if "delegated" in error) == [
        "parallel agent",
        "subagent",
    ]
    assert any("differs from the canonical layout" in error for error in report.errors)
    assert any("unexpected agent-ready entrypoint" in error for error in report.errors)

    actual.unlink()
    extra.write_bytes(b"\xff")
    missing = validate_catalog.Report()
    validate_catalog._check_entrypoints(missing, [entry])
    assert any("missing agent-ready SKILL.md" in error for error in missing.errors)
    assert any("cannot read agent-ready SKILL.md" in error for error in missing.errors)
