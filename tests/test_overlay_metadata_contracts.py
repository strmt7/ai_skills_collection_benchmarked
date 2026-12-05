"""Direct metadata contracts for maintained overlay selection and catalog records."""

import copy

import pytest
from validate_improved_skills import refresh_packages, validate


@pytest.mark.parametrize("selection", ["abc", ("abc",), [1], [None], [" "], [[]]])
def test_refresh_requires_explicit_nonempty_string_selection(tmp_path, selection):
    manifest = {"manifest_version": 1, "skills": [{"skill_id": "abc"}]}
    with pytest.raises(ValueError, match="overlay skill ID"):
        refresh_packages(manifest, selection, tmp_path)


def test_refresh_rejects_duplicate_selected_records_before_reading_files(tmp_path):
    manifest = {"manifest_version": 1, "skills": [{"skill_id": "abc"}] * 2}
    original = copy.deepcopy(manifest)
    with pytest.raises(ValueError, match="unique manifest records"):
        refresh_packages(manifest, ["abc", "abc"], tmp_path)
    assert manifest == original


@pytest.mark.parametrize(
    ("catalog", "message"),
    [
        (None, "catalog must be a list"),
        ({}, "catalog must be a list"),
        ([None], "nonempty id and commit_sha"),
        ([{"id": "x"}], "nonempty id and commit_sha"),
        ([{"id": [], "commit_sha": "a" * 40}], "nonempty id and commit_sha"),
        ([{"id": "x", "commit_sha": []}], "nonempty id and commit_sha"),
        ([{"id": " ", "commit_sha": "a" * 40}], "nonempty id and commit_sha"),
        ([{"id": "x", "commit_sha": " "}], "nonempty id and commit_sha"),
        (
            [{"id": "x", "commit_sha": "a" * 40}, {"id": "x", "commit_sha": "b" * 40}],
            "duplicate catalog skill: x",
        ),
    ],
)
def test_validate_reports_ambiguous_catalog_metadata(tmp_path, catalog, message):
    manifest = {"manifest_version": 1, "skills": [{"skill_id": "x"}]}
    errors = validate(manifest, catalog, tmp_path)
    assert len(errors) == 1 and message in errors[0]
