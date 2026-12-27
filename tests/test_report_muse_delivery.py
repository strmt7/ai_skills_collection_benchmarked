"""Check the replay without exposing task text or treating routing as a model score."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import report_muse_delivery as audit
from _package_ranking import Document, rank_task


def test_recovery_is_by_identity_and_keeps_misses() -> None:
    docs = [
        Document("actual", "logging", "receipt", "keep"),
        Document("another", "logging", "levels", "filter"),
    ]
    queries = ("receipt", "filter", "logging")
    result = audit.rank_checks(docs, queries, "actual")
    assert result["assigned_id_positions"] == [1, None, 1]
    assert result["first"] == result["first_five"] == 2
    assert result["queries"] == 3


def test_numeric_sensitivity_matches_independent_rankings() -> None:
    docs = [
        Document("a", "writer", "export", "data"),
        Document("b", "format", "format", "2024 2024"),
    ]
    queries = ("export 2024 2024 2024", "format 2024", "export")
    before = [rank_task(docs, query)[0] for query in queries]
    after = [rank_task(docs, query.replace("2024", ""))[0] for query in queries]
    assert before != after
    result = audit.rank_checks(docs, queries, "b")
    assert result["first_changes_without_decimal_terms"] == sum(x != y for x, y in zip(before, after, strict=True))


def test_absent_identity_and_missing_queries_fail() -> None:
    docs = [Document("id", "log", "time", "one")]
    for identity, queries in (("id", ()), ("other", ("log",)), ("id", ("none",))):
        with pytest.raises(ValueError):
            audit.rank_checks(docs, queries, identity)


def test_published_counts_follow_the_public_chart() -> None:
    published = json.loads(audit.REPORT.read_bytes())
    assert published["catalog_revision"] == audit.REVISION and published["model_invocations"] == 0
    studies = audit.cards.all_studies()
    assert published["chart"].keys() == studies.keys()
    for name, row in published["chart"].items():
        outcome = studies[name]["metrics"]["primary"]
        assert row["portable_body_match"] == (name in audit.cards.FAMILIES[:2])
        for key in ("measured_pairs", "default", "collection", "wins", "losses", "unresolved"):
            assert row[key] == outcome[key]
    assert published["paired_tasks"] == 140 and published["matched_body_pairs"] == 24
    for variant in ("original", "maintained"):
        search = published["search"][variant]
        records = search["python_requests"]
        ranks = records["assigned_id_positions"]
        assert len(ranks) == records["queries"] == 24
        assert records["first"] == ranks.count(1)
        assert records["first_five"] == sum(p is not None and 1 <= p <= 5 for p in ranks)
        assert all(p is None or 1 <= p <= search["entries"] for p in ranks)


def test_verification_fails_privately_on_stale_observations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    original: dict[str, Any] = json.loads(audit.REPORT.read_bytes())
    monkeypatch.setattr(audit, "replay", lambda _: original)
    args = ["--assets", str(tmp_path), "--check", "--json"]
    assert audit.main(args) == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    original["matched_body_pairs"] += 1
    assert audit.main(args) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}
