"""Independent controls for the portable pull request inventory example."""

import runpy
from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parents[1] / "included/improved/skills/explain-pull-request/examples/pr_inventory.py"
inspect_changes = runpy.run_path(str(EXAMPLE))["inspect_changes"]
URL = "https://api.github.com/repos/example/project/pulls/42"
PR = {
    "url": URL,
    "base": {"sha": "a" * 40},
    "head": {"sha": "b" * 40},
    "changed_files": 2,
    "additions": 2,
    "deletions": 1,
}
TEXT = {
    "filename": "docs/Δ\nnotes.md",
    "additions": 2,
    "deletions": 1,
    "patch": "@@ -1 +1 @@ heading\n-old\n+new\n@@ -8,0 +9 @@\n+tail\n\\ No newline at end of file",
}
OTHER = {"filename": "docs/δ\nnotes.md", "additions": 0, "deletions": 0}


def test_missing_last_page_is_visible_even_when_line_counts_match():
    result = inspect_changes(PR, [[TEXT]], PR)
    assert result["line_totals_match"] and not result["file_count_matches"]
    result = inspect_changes(PR, iter([[TEXT], [OTHER]]), PR)
    assert result["file_count_matches"] and result["line_totals_match"]
    assert result["without_patch"] == [OTHER["filename"]]
    assert result["patch_count_mismatch"] == []
    with pytest.raises(ValueError, match="repeated"):
        inspect_changes(PR, [[TEXT], [TEXT]], PR)


@pytest.mark.parametrize(
    "change",
    [
        {"url": URL + "0"},
        {"head": PR["base"]},
        {"base": PR["head"]},
        {"changed_files": 3},
        {"additions": 3},
        {"deletions": 0},
    ],
)
def test_mixed_snapshots_are_rejected(change):
    with pytest.raises(ValueError, match="changed"):
        inspect_changes(PR, [[OTHER, TEXT]], PR | change)


@pytest.mark.parametrize(
    "patch",
    [
        "@@ -1 +1,2 @@\n-old\n+new",
        "@@ -1 +1 @@\n-old\n+new\n+extra",
        "@@ -1,2 +1,3 @@\n-old\n+new\n+extra",
        "@@ -1,2 +1,2 @@\n-old\n+new\n@@ -3,0 +3 @@\n+tail",
        "@@ -1 +1,2 @@\n-old\n+new\n+extra\n...",
        "@@ -1 +1,2 @@\n\\ No newline at end of file\n-old\n+new\n+extra",
        "@@@ -1 -2 +1 @@@\n-old\n+new\n+extra",
        "not a patch",
        12,
    ],
)
def test_suspect_patch_does_not_hide_inventory_or_other_gaps(patch):
    result = inspect_changes(PR, [[dict(TEXT, patch=patch), OTHER]], PR)
    assert result["file_count_matches"] and result["line_totals_match"]
    assert result["patch_count_mismatch"] == [TEXT["filename"]]
    assert result["without_patch"] == [OTHER["filename"]]


def test_empty_context_and_diff_like_content_are_counted_as_data():
    patch = "@@ -10,2 +10,3 @@\n \n--- old\n+++ new\n+@@ hunk text\n"
    result = inspect_changes(PR, [[dict(TEXT, patch=patch), OTHER]], PR)
    assert result["patch_count_mismatch"] == []
    changed = dict(TEXT, additions=3, patch=patch)
    result = inspect_changes(PR, [[changed, OTHER]], PR)
    assert not result["line_totals_match"]
    assert result["patch_count_mismatch"] == [TEXT["filename"]]


@pytest.mark.parametrize("value", [True, -1, None, "1", 1.0])
def test_malformed_totals_are_never_treated_as_zero(value):
    with pytest.raises(ValueError, match="integer"):
        inspect_changes(PR, [[dict(OTHER, additions=value)]], PR)
    with pytest.raises(ValueError, match="integer"):
        inspect_changes(dict(PR, changed_files=value), [], PR)


def test_empty_and_malformed_records_are_distinct():
    empty = dict(PR, changed_files=0, additions=0, deletions=0)
    assert inspect_changes(empty, [], empty)["file_count_matches"]
    with pytest.raises(ValueError, match="file record"):
        inspect_changes(PR, [[None]], PR)
    with pytest.raises(ValueError, match="filename"):
        inspect_changes(PR, [[dict(OTHER, filename="")]], PR)
    with pytest.raises(ValueError, match="revision"):
        inspect_changes(dict(PR, head={"sha": "123"}), [], PR)
    with pytest.raises(ValueError, match="URL"):
        inspect_changes(dict(PR, url=""), [], PR)
