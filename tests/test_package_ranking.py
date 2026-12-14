from __future__ import annotations

import json
import runpy
import shutil
from pathlib import Path

import pytest
from _package_ranking import Document, TaskIndex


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
