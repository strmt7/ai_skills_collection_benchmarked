"""Replay and boundary checks for the split-request retrieval study."""

import itertools
import runpy
from pathlib import Path

import pytest
from _package_ranking import Document, _Ranking, _tokens

STUDY = Path(__file__).resolve().parents[1] / "artifacts/research/2026-12-28/split-requests"
audit = runpy.run_path(str(STUDY / "verify.py"))


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("v1.2 tool.example", []),
        ("One. Two? Three! Four;five\nsix\r\nseven", ["One.", "Two?", "Three!", "Four", "five", "six", "seven"]),
        ("one;two;three;four;five;six;seven;eight", []),
        (" ; one; ; \n", []),
    ],
)
def test_split_preserves_identifiers_and_batch_limit(query, expected):
    assert audit["parts"](query) == expected


def test_separate_winners_require_availability_and_a_heading_match():
    group = audit["group"]
    other = next(str(i) for i in range(100) if group(str(i)) != group("one"))
    same = next(str(i) for i in range(100) if group(str(i)) == group("one"))
    for identity, heading, separate in itertools.product((same, other), ("backup", ""), (False, True)):
        docs = [Document("one", "compile", "", "compile"), Document(identity, heading, "", "backup")]
        pieces = ["compile compile", "backup"] if separate else ["compile compile backup", "unmatched"]
        query = [" ".join(pieces), *pieces]
        first, second, n, offered = audit["choices"](_Ranking(docs, None), [_tokens(x) for x in query])
        assert n == 2 and {first[0], second[0]} == {"one", identity}
        assert offered == (identity == other and bool(heading) and separate)


def test_scoring_rejects_prediction_changes_before_accessing_labels(tmp_path):
    with pytest.raises(ValueError, match="Prediction drift"):
        audit["grade"](tmp_path, {"changed": []})
    with pytest.raises(ValueError, match="Full replay requires"):
        audit["verify"](data=tmp_path)
    fake = tmp_path / "ids"
    fake.write_bytes(b"")
    with pytest.raises(ValueError, match="roster"):
        audit["selected"](fake)


def test_scores_account_for_every_linked_condition():
    results, roster = audit["verify"]()
    assert roster is None
    for name in ("first", "second", "both"):
        panel = results[name]
        all_rows = panel["all"]
        assert all_rows["requests"] == panel["single"]["requests"] + panel["multiple"]["requests"]
        assert all_rows["requests"] == (4096 if name == "both" else 2048)
        for group in panel.values():
            assert group["split"]["offers"] <= group["second"]["offers"]
            for option in ("winner", "second", "split"):
                counts = group[option]
                base = group["winner"] if option != "winner" else {}
                assert counts["offers"] == counts["hits"] + counts["unjudged"]
                assert 0 <= counts["no_label_available"] <= counts["unjudged"]
                assert 0 <= counts["total_missed_available"] <= group["available"]
                assert counts["total_abstentions"] + base.get("offers", 0) + counts["offers"] == group["requests"] * 12
                assert counts["total_missed_available"] + base.get("hits", 0) + counts["hits"] == group["available"]
                if counts["offers"]:
                    low, high = counts["interval"]
                    assert 0 <= low <= counts["labeled_share"] <= high <= 1


@pytest.mark.parametrize("defect", ["duplicate", "unavailable", "replacement", "unsplit"])
def test_consistency_checks_reject_malformed_outcomes(defect):
    lines = (STUDY / "hits.tsv").read_text("ascii").splitlines()
    key = lines[1].split("\t")[0]
    if defect == "duplicate":
        lines[1] = lines[2]
    else:
        invalid = {
            "unavailable": "1\t1\t2\tH\tU\t.",
            "replacement": "2\t2\t2\tH\tU\tH",
            "unsplit": "2\t2\t0\tH\tH\tH",
        }
        lines[1] = key + "\t" + invalid[defect]
    with pytest.raises(ValueError):
        audit["summarize"]("\n".join(lines).encode())


@pytest.mark.parametrize(
    ("hits", "unjudged", "clears"),
    [(30, 19, False), (25, 25, False), (26, 24, True), (30, 20, True)],
)
def test_manual_review_screen_requires_both_sample_size_and_majority(hits, unjudged, clears):
    split = {"hits": hits, "unjudged": unjudged, "offers": hits + unjudged}
    panel = {"split": split, "second": {"hits": 40, "offers": 100}}
    assert audit["passes"](panel) == clears
    assert not audit["passes"]({"split": split, "second": split})


def test_retired_requests_never_appear_in_next_roster(tmp_path, monkeypatch):
    remaining = audit["remaining"]
    previous = tmp_path / "ids"
    original = "0" * 64
    unused = "1" * 64
    previous.write_bytes(f"{original}\n{unused}\n".encode())
    raw = f"query\n{original[:16]}\n".encode()
    monkeypatch.setitem(remaining.__globals__, "selected", lambda _: [original])
    monkeypatch.setitem(remaining.__globals__, "NEXT", audit["digest"](unused + "\n"))
    assert remaining(previous, raw) == (unused + "\n").encode()
    with pytest.raises(ValueError, match="assignment"):
        remaining(previous, raw.replace(b"0", b"1"))
    previous.write_bytes(previous.read_bytes() + b"bad\n")
    with pytest.raises(ValueError, match="remaining"):
        remaining(previous, raw)
