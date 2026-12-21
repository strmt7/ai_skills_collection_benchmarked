"""Independent arithmetic and rejection checks for the fixed SKILLRET study."""

import hashlib
import json
import runpy
from pathlib import Path

import pytest

STUDY = Path(__file__).resolve().parents[1] / "artifacts/research/2026-12-18/skillret-test"
CHECK = runpy.run_path(str(STUDY / "verify.py"))
TURNOVER = runpy.run_path(str(STUDY.with_name("skillret-turnover") / "verify.py"))


def test_publisher_scores_match_all_rank_masks() -> None:
    report = CHECK["verify"](STUDY)
    assert report["wins"] + report["ties"] + report["losses"] == 4392
    assert len(report["bm25"]) == len(report["collection"]) == 15


def test_shortlist_table_matches_frozen_rankings() -> None:
    """Count complete requests separately from individual relevant results."""
    groups: dict[int, list[tuple[int, int]]] = {}
    for line in (STUDY / "hits.tsv").read_text(encoding="ascii").splitlines():
        _, _, count, baseline, collection = line.split("\t")
        groups.setdefault(int(count), []).append((int(baseline), int(collection)))

    expected = ["| Labeled skills | Requests | BM25 top 5 | Collection top 3 | Collection top 5 | Collection top 10 |"]
    for labels, pairs in sorted(groups.items()):
        counts = [labels, len(pairs)]
        for method, cutoff in ((0, 5), (1, 3), (1, 5), (1, 10)):
            mask = (1 << cutoff) - 1
            counts.append(sum((pair[method] & mask).bit_count() == labels for pair in pairs))
        expected.append("| " + " | ".join(f"{n:,}" for n in counts) + " |")
    guide = (STUDY.parents[3] / "docs/recognized-skill-benchmarks.md").read_text(encoding="utf-8")
    (table,) = [block for block in guide.split("\n\n") if block.startswith("| Labeled skills | Requests |")]
    header, _, *rows = table.splitlines()
    assert [header, *rows] == expected


def test_precision_cutoff_and_multiple_labels() -> None:
    scores = CHECK["metrics"](0b100010, 2, 5)
    assert scores["MAP@5"] == 0.25
    assert scores["Precision@5"] == 0.2
    assert scores["Recall@5"] == 0.5
    assert scores["Completeness@5"] == 0
    assert CHECK["metrics"](0b100010, 2, 10)["Completeness@10"] == 1


@pytest.mark.parametrize("mask", ["-1", "32768", "3"])
def test_impossible_hits_cannot_score(mask: str) -> None:
    with pytest.raises(ValueError, match="invalid hit mask"):
        CHECK["summarize"](f"{'a' * 64}\t{'b' * 64}\t1\t0\t{mask}\n".encode())


def test_no_filtering_or_repeated_queries() -> None:
    rows = (STUDY / "hits.tsv").read_bytes().splitlines(keepends=True)
    with pytest.raises(ValueError, match="incomplete test split"):
        CHECK["summarize"](b"".join(rows[1:]))
    with pytest.raises(ValueError, match="invalid query"):
        CHECK["summarize"](rows[0] * 2)


def test_same_number_of_hits_can_hide_a_replacement() -> None:
    compare = TURNOVER["compare"]
    # First method finds label 1 at rank two. The other finds label 2 at rank one.
    result = compare([(2, 2, 1, "1", "2")], 5)
    assert result["both"] == result["neither"] == 0
    assert result["bm25_only"] == result["collection_only"] == 1
    assert result["equal_recall_exchange"] == result["ndcg_gain_with_loss"] == 1
    assert compare([(2, 2, 1, "1", "1")], 5)["both"] == 1


def test_labels_follow_hit_order_and_cutoff() -> None:
    rows = [(3, 33, 65, "21", "31")]
    assert TURNOVER["compare"](rows, 5)["neither"] == 1
    assert TURNOVER["compare"](rows, 10)["both"] == 1
    assert TURNOVER["compare"](rows, 10)["neither"] == 0


@pytest.mark.parametrize("column", ["11", "03", "1", "13", "-", "ab"])
def test_wrong_label_count_or_identity_is_rejected(column: str) -> None:
    with pytest.raises(ValueError):
        TURNOVER["compare"]([(2, 3, 0, column, "-")], 5)


def test_turnover_reconciles_every_labeled_pair() -> None:
    for cutoff, counts in TURNOVER["verify"]().items():
        assert sum(counts[k] for k in ("both", "neither", "bm25_only", "collection_only")) == 7187
        assert sum(counts[k] for k in ("wins", "ties", "losses")) == 4392
        if cutoff == 5:
            assert (counts["wins"], counts["ties"], counts["losses"]) == (1992, 2297, 103)
            assert counts["bm25_only"] == 38
            assert counts["collection_only"] == 1547


@pytest.mark.parametrize("change", ["missing", "changed", "swapped", "rank"])
def test_replayed_labels_require_the_same_candidates_and_order(tmp_path: Path, change: str) -> None:
    labels = tmp_path / "data/qrels/test.jsonl"
    labels.parent.mkdir(parents=True)
    labels.write_bytes(b'{"query_id":"q","skill_id":"a"}\n{"query_id":"q","skill_id":"b"}\n')
    methods = {}
    for name in ("bm25", "collection"):
        payload = json.dumps({"q": {"a": 2, "other": 1}}).encode()
        (tmp_path / f"{name}.json").write_bytes(payload)
        methods[name] = {"sha256": hashlib.sha256(payload).hexdigest()}
    scores = {"inputs": {"data/qrels/test.jsonl": hashlib.sha256(labels.read_bytes()).hexdigest()}, "methods": methods}
    key = hashlib.sha256(b"q").hexdigest()
    records = {key: (2, 1, 1, "1", "1")}
    TURNOVER["replay"](tmp_path, scores, records)
    if change == "missing":
        records.clear()
    elif change == "changed":
        (tmp_path / "collection.json").write_bytes(b"{}")
    elif change == "swapped":
        records[key] = (2, 1, 1, "1", "2")
    else:
        records[key] = (2, 2, 1, "1", "1")
    with pytest.raises(ValueError):
        TURNOVER["replay"](tmp_path, scores, records)
