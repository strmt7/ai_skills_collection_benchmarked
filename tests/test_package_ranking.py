from __future__ import annotations

import json
import runpy
import shutil
from pathlib import Path

import _package_library as library
import pytest
from _package_ranking import Document, TaskIndex, _Field, rank_task


def test_each_field_is_length_normalized_and_rare_terms_score_higher():
    index = TaskIndex(
        [
            Document("x", "stable", "", "select"),
            Document("y", "stable", "", "select " + "extra " * 20),
            Document("z", "stable", "", "specific"),
        ]
    )
    assert index.rank("select") == ["x", "y"]
    assert index.rank("specific stable")[0] == "z"
    assert index.rank("SELECT stable")[0] == "x"
    assert index.rank("the and of") == []
    assert index.rank("unrelated") == []


def test_heading_pairs_and_repetition_have_deterministic_order():
    docs = [Document("b", "table join", "", ""), Document("a", "join table", "", "")]
    for order in (docs, reversed(docs)):
        index = TaskIndex(order)
        assert index.rank("join table") == ["a", "b"]
        assert index.rank("table join") == ["b", "a"]
        assert index.rank("table table") == ["a", "b"]


def test_matches_instruction_vocabulary_and_respects_language_suffixes():
    index = TaskIndex([Document("a", "", "", "CAFÉ C++"), Document("b", "", "", "C#")])
    assert index.rank("cafe\u0301") == ["a"]
    assert index.rank("C#") == ["b"]
    assert index.rank("C++") == ["a"]
    assert index.rank("C") == []


def test_duplicates_are_invalid_and_empty_indexes_are_searchable():
    doc = Document("x", "", "", "")
    with pytest.raises(ValueError, match="Duplicate"):
        TaskIndex([doc, doc])
    assert TaskIndex([doc]).rank("example") == []
    assert TaskIndex([]).rank("anything") == []


def test_single_request_keeps_normalization_adjacency_and_frequency():
    docs = [
        Document("a", "join extra table", "", "ignore " * 20),
        Document("z", "join table extra", "", ""),
        Document("b", "", "join table", "join join"),
        Document("c", "", "join table", "join join"),
        Document("d", "CAFÉ", "C++", "C#"),
        Document("e", "", "", "unrelated"),
    ]
    reference = TaskIndex(docs)
    for query in ("join table", "table join join", "cafe\u0301 c++", "C#", "missing", "a the", ""):
        assert rank_task(reversed(docs), query) == reference.rank(query)
    assert rank_task(iter(docs[:2]), "join table") == ["z", "a"]
    assert rank_task(iter(()), "join") == []


def test_query_filter_retains_only_requested_postings_and_full_lengths():
    field = _Field()
    selected: set[str | tuple[str, str]] = {"join", "table", ("join", "table")}
    field.add("x", ["join", "extra", "table", "join"], phrases=True, selected=selected)
    field.add("y", ["join", "table"], phrases=True, selected=selected)
    field.add("z", ["missing"], phrases=True, selected=selected)
    assert field.lengths == {"x": 4, "y": 2, "z": 1}
    assert field.postings == {
        "join": [("x", 2), ("y", 1)],
        "table": [("x", 1), ("y", 1)],
        ("join", "table"): [("y", 1)],
    }


def test_single_request_validates_even_unmatched_documents():
    doc = Document("x", "", "", "")
    with pytest.raises(ValueError, match="Duplicate"):
        rank_task(iter([doc, doc]), "the")


def test_library_accepts_complete_search_builds_only():
    current = dict(library.SEARCH_FILES.values())
    original = library._ORIGINAL_SEARCH
    assert current.keys() == original.keys()
    for build in (original, current):
        files = {path: {"git_blob": "0" * 40, "sha256": digest} for path, digest in build.items()}
        library.verify_search_program(files)
        for path in files:
            mixed = {**files, path: {**files[path], "sha256": (current if build is original else original)[path]}}
            with pytest.raises(ValueError, match="search program"):
                library.verify_search_program(mixed)


STUDY = Path(__file__).resolve().parents[1] / "artifacts/research/2026-12-14/skillret-discovery"


def test_retrieval_comparisons_reconstruct_paired_metrics():
    verify = runpy.run_path(str(STUDY / "verify.py"))["verify"]
    pilot, first = verify("pilot")
    transfer, second = verify("transfer")
    assert pilot["inputs"] == transfer["inputs"]
    assert first.keys().isdisjoint(second)


@pytest.mark.parametrize("defect", ["impossible", "repeated", "outcome", "contrast"])
def test_retrieval_comparison_refuses_invalid_evidence(tmp_path, defect):
    for name in ("pilot.json", "pilot.tsv", "verify.py"):
        shutil.copyfile(STUDY / name, tmp_path / name)
    if defect in {"impossible", "repeated"}:
        path = tmp_path / "pilot.tsv"
        rows = path.read_text(encoding="utf-8").splitlines()
        if defect == "impossible":
            rows[1] = rows[1].rsplit("\t", 1)[0] + "\t65536"
        else:
            rows[2] = rows[1]
        path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    else:
        path = tmp_path / "pilot.json"
        report = json.loads(path.read_bytes())
        if defect == "outcome":
            report["reports"]["fusion"]["metrics"]["NDCG@5"] += 0.1
        else:
            report["paired"]["publisher-full"]["NDCG@5"]["ties"] += 1
        path.write_text(json.dumps(report), encoding="utf-8")
    verify = runpy.run_path(str(tmp_path / "verify.py"))["verify"]
    with pytest.raises(ValueError):
        verify("pilot")
