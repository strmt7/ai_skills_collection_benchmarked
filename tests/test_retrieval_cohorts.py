"""Independent retrieval panel selection across publisher families and ranker inputs."""

from __future__ import annotations

import hashlib
import itertools
import json
import runpy
from pathlib import Path

import pytest
from _retrieval_cohorts import Request, cohort


def key(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def test_hidden_bridge_excludes_the_whole_component_regardless_of_order():
    # A previous task and an otherwise new prompt are linked only by their siblings.
    chain = [
        Request("used", "A", "isolate dependencies"),
        Request("link", "A", "Parse the XML"),
        Request("other", "B", "ＰＡＲＳＥ_xml"),
        Request("new", "B", "write tests"),
        Request("candidate", "C", "restore backups"),
    ]
    for items in itertools.permutations(chain):
        result = cohort(items, {key("used")[:16]})
        assert result.exposed == {key(item.id) for item in chain[:4]}
        assert result.representatives == {key("candidate")}


def test_select_one_representative_per_connected_family_without_using_labels():
    rows = [
        Request("first", "a", "C++ export"),
        Request("second", "b", "c++ EXPORT"),
        Request("third", "b", "different wording"),
        Request("single", "c", "C# export"),
        Request("long", "d", "x" * 4097),
        Request("stop", "e", "the and"),
    ]
    assert cohort(rows, set()).representatives == {min(key(row.id) for row in rows[:3]), key("single")}
    assert cohort(reversed(rows), {key("third")}).representatives == {key("single")}


def test_input_limits_never_remove_a_link_to_an_exposed_request():
    rows = [
        Request("used", "a", "previous"),
        Request("long", "a", "next" + " " * 4093),
        Request("target", "b", "next"),
    ]
    assert not cohort(rows, {key("used")}).representatives


@pytest.mark.parametrize("record", [Request("", "a", "x"), Request("b", "", "x"), Request("b", "a", "")])
def test_bad_identity_or_missing_text_is_not_eligible(record):
    with pytest.raises(ValueError):
        cohort([record], set())


def test_prior_identity_must_resolve_exactly_and_uniquely():
    item = Request("query", "A", "export")
    for previous in [{key("missing")}, {key("query")[:8]}, {key("query")[:16] + "0" * 48}]:
        with pytest.raises(ValueError):
            cohort([item], previous)
    with pytest.raises(ValueError, match="Duplicate"):
        cohort([item, item], set())


def test_unsearchable_exact_duplicates_still_connect_their_families():
    items = [
        Request("used", "a", "initial"),
        Request("hidden", "a", "the and"),
        Request("copied", "b", "The   AND"),
        Request("linked", "b", "other task"),
        Request("unrelated", "c", "but"),
        Request("allowed", "c", "third task"),
    ]
    assert cohort(items, {key("used")}).representatives == {key("allowed")}


def test_frozen_development_rosters_reproduce_the_catalog_totals():
    directory = Path(__file__).resolve().parents[1] / "artifacts/research/2026-12-28/retrieval-cohorts"
    audit = runpy.run_path(str(directory / "verify.py"))
    results = json.loads((directory / "results.json").read_bytes())
    original = json.loads((directory.parent / "skillret-transfer/results.json").read_bytes())
    historical = audit["read_prior"]()
    assert len(historical) == results["previous"]["count"]
    assert hashlib.sha256(audit["roster"](historical)).hexdigest() == results["previous"]["sha256"]
    cells = [results[name] for name in ("same_id", "related_only", "separate")]
    assert sum(c["requests"] for c in cells) == original["queries"]
    for column in ("top_1", "top_3", "top_5"):
        assert sum(c[column] for c in cells) == sum(row[column] for row in original["matched_labels"].values())
    assert all(0 <= c["top_1"] <= c["top_3"] <= c["top_5"] <= c["requests"] for c in cells)
