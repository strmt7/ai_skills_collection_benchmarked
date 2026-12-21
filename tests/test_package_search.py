from __future__ import annotations

import _package_search
import pytest


def entry(identifier, alias, overlay=None):
    return {
        "id": identifier,
        "install_name": alias,
        "name": "Shared title",
        "category": "Web development",
        "description": "Evaluate café layouts using C++ and visual tests.",
        "source_repo": "example/user-interface",
        "maintained": {"install_name": overlay, "description": "Review contrast ratios."} if overlay else None,
    }


def lookup(items, query="", limit=5, offset=0, maintained=False):
    return _package_search.page(items, query, maintained=maintained, limit=limit, offset=offset)


def test_maintained_terms_combine_with_catalog_metadata_only_when_requested():
    item = entry("z", "visual", "alternate")
    assert lookup([item], "contrast")["total"] == 0
    assert lookup([item], "café contrast", maintained=True)["matches"] == [item]
    assert lookup([item], "contrast missing", maintained=True)["total"] == 0


def test_lookup_prioritizes_ids_then_aliases_without_losing_collisions():
    items = [entry("z", "visual"), entry("visual", "test-other"), entry("a", "web"), entry("b", "visual-checks")]
    first = lookup(reversed(items), "VISUAL", limit=2)
    assert first["total"] == 4 and first["matches"] == [items[1], items[0]]
    assert first["next_offset"] == 2
    tail = lookup(items, "visual", limit=2, offset=first["next_offset"])
    assert tail == {"total": 4, "next_offset": None, "matches": [items[3], items[2]]}
    assert lookup(items, "shared title")["total"] == 4
    assert lookup(items, offset=4)["matches"] == []


def test_discovery_matches_words_across_fields_and_filters_before_pagination():
    a, b = entry("a", "driver"), entry("b", "screens", "ui-checks")
    assert lookup([a, b], "cafe\u0301 WEB screens user_interface C++")["matches"] == [b]
    assert lookup([a, b], "ui checks")["matches"] == [b]
    assert lookup([a, b], "web", maintained=True, limit=1)["matches"] == [b]
    for query in ("C#", "C", "screen", "visual irrelevant"):
        assert not lookup([a, b], query)["matches"]


@pytest.mark.parametrize("options", [{"query": " --- "}, {"query": " "}, {"limit": 0}, {"limit": 26}, {"offset": -1}])
def test_discovery_rejects_ambiguous_or_unbounded_pages(options):
    with pytest.raises(ValueError):
        lookup([], **options)
