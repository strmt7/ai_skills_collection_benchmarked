"""Ordinary catalog identity, installation name and conflict-map contracts."""

import copy

import build_catalog as catalog
import pytest


def entry(skill_id, *, name="guide"):
    return {
        "id": skill_id,
        "name": name,
        "source_repo": "example/handbook",
        "source_path": "guides/handbook/SKILL.md",
        "category": "Documents",
        "subcategory": "Reference",
    }


@pytest.mark.parametrize("operation", [catalog.assign_install_names, catalog.name_conflict_groups])
def test_duplicate_skill_identity_is_not_silently_projected(operation):
    entries = [entry("same"), entry("same", name="different")]
    original = copy.deepcopy(entries)
    with pytest.raises(ValueError, match="duplicate catalog skill identity"):
        operation(entries)
    assert entries == original


@pytest.mark.parametrize("skill_id", ["", " ", None, 1, []])
@pytest.mark.parametrize("operation", [catalog.assign_install_names, catalog.name_conflict_groups])
def test_nonempty_string_identity_is_required(operation, skill_id):
    entries = [entry(skill_id)]
    original = copy.deepcopy(entries)
    with pytest.raises(ValueError, match="nonempty string skill IDs"):
        operation(entries)
    assert entries == original


def test_invalid_late_metadata_does_not_partially_update_entries():
    entries = [entry("a", name="first"), entry("z", name="second")]
    del entries[1]["subcategory"]
    original = copy.deepcopy(entries)
    with pytest.raises(KeyError, match="subcategory"):
        catalog.assign_install_names(entries)
    assert entries == original


def test_name_exhaustion_does_not_partially_update_entries():
    entries = [entry(str(index)) for index in range(6)]
    original = copy.deepcopy(entries)
    with pytest.raises(ValueError, match="could not allocate unique install_name"):
        catalog.assign_install_names(entries)
    assert entries == original


def test_preserved_name_assignment_and_conflicts_remain_deterministic():
    first = entry("a")
    second = entry("b")
    second["source_repo"] = "example/tutorial"
    entries = [second, first]
    catalog.assign_install_names(entries, preserved_names={"a": "locked-guide"})
    assert first["install_name"] == "locked-guide"
    assert first["agent_ready_path"].endswith("/locked-guide/SKILL.md")
    assert catalog.name_conflict_groups(entries) == {"b": "guide", "a": "guide"}
    replay = [record.copy() for record in reversed(entries)]
    catalog.assign_install_names(replay, preserved_names={"a": "locked-guide"})
    assert replay == list(reversed(entries))


def test_legacy_name_requires_source_path():
    with pytest.raises(ValueError, match="source path is required"):
        catalog.install_name("example/handbook")
