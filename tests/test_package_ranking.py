from __future__ import annotations

import hashlib
import itertools
import json
import runpy
import shutil
from pathlib import Path

import _package_library as library
import _package_search as search
import pytest
import report_retrieval_depth as depth
from _package_ranking import Document, TaskIndex, _BodyPairs, _Field, _length_norms, _tokens, rank_task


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


def test_instruction_pairs_prefer_the_requested_order_without_crossing_fields():
    docs = [
        Document("a", "", "", "pool connection idle"),
        Document("b", "", "", "connection idle pool"),
        Document("z", "", "", "connection pool idle"),
    ]
    for query, first in [("connection pool", "z"), ("pool connection", "a"), ("idle pool", "b")]:
        order = TaskIndex(docs).rank(query)
        assert order[0] == first
        assert rank_task(reversed(docs), query) == order
    split = [Document("a", "connection", "", "idle pool"), Document("b", "connection", "", "pool idle")]
    assert rank_task(split, "connection pool") == ["a", "b"]


def test_body_pair_counts_each_document_once_and_never_joins_filtered_neighbors():
    pairs = _BodyPairs()
    pairs.add("first", ["x", "y", "x", "y"], None)
    pairs.add("second", ["x", "y", "x", "y"], None)
    pairs.add("third", ["x", "y"], None)
    pairs.add("other", ["x", "skip", "y"], {"x", "y", ("x", "y")})
    norms = _length_norms(pairs.lengths)
    scores = pairs.scores(["x", "y"], norms)
    assert set(scores) == {"first", "second", "third"}
    assert scores["third"] > scores["first"] == scores["second"] > 0
    assert pairs.scores(["x", "y", "x", "y"], norms) == pairs.scores(["x", "y", "x"], norms)
    assert pairs.scores(["y", "x"], norms).keys() == {"first", "second"}
    assert not pairs.scores(["skip", "y"], norms)


def test_one_request_and_reusable_index_match_for_empty_unicode_and_repeated_pairs():
    docs = [
        Document("empty", "", "", ""),
        Document("x", "", "", "C++ CAFÉ C++ C++"),
        Document("a", "", "", "C++ C++ CAFÉ"),
        Document("z", "", "", "C# CAFÉ"),
    ]
    index = TaskIndex(iter(docs))
    for query in ("", "c++", "C++ C++", "C++ CAFÉ C++", "cafe\u0301 c++", "C# CAFÉ", "absent phrase"):
        assert index.rank(query) == rank_task(reversed(docs), query)


def test_checkout_search_files_match_current_package_pins():
    root = Path(__file__).resolve().parents[1]
    current = {}
    for source, (installed, expected) in library.SEARCH_FILES.items():
        digest = hashlib.sha256((root / source).read_bytes()).hexdigest()
        assert digest == expected, f"Unqualified library program: {source}"
        current[installed] = {"sha256": digest, "git_blob": "0" * 40}
    assert library.verify_search_program(current) is library.SearchVersion.SCOPE


def test_library_accepts_complete_search_builds_only():
    current = dict(library.SEARCH_FILES.values())
    original = library._ORIGINAL_SEARCH
    assert current.keys() == original.keys()
    versions = library.SearchVersion
    for build, expected in (
        (original, versions.PREVIEW),
        (library._SINGLE_REQUEST_SEARCH, versions.PREVIEW),
        (library._PREVIEW_SEARCH, versions.PREVIEW),
        (library._DETAILS_SEARCH, versions.DETAILS),
        (library._OVERLAP_SEARCH, versions.OVERLAP),
        (library._FOCUSED_SEARCH, versions.FOCUSED),
        (library._PAGED_SEARCH, versions.PAGED),
        (library._COMPATIBILITY_SEARCH, versions.PAGED),
        (library._VARIED_SEARCH, versions.VARIED),
        (library._ACTIONS_SEARCH, versions.ACTIONS),
        (library._RECOMMEND_SEARCH, versions.RECOMMEND),
        (library._TOPICS_SEARCH, versions.TOPICS),
        (library._GROUPS_SEARCH, versions.GROUPS),
        (library._BATCH_SEARCH, versions.BATCH),
        (library._REASONS_SEARCH, versions.REASONS),
        (library._PROMPT_SEARCH, versions.PROMPT),
        (library._REQUIREMENTS_SEARCH, versions.REQUIREMENTS),
        (current, versions.SCOPE),
    ):
        files = {path: {"git_blob": "0" * 40, "sha256": digest} for path, digest in build.items()}
        assert library.verify_search_program(files) is expected
        router = library.directory([], search=expected)[library.ROUTER]
        requirements = (versions.REQUIREMENTS, versions.SCOPE)
        prompt = (versions.PROMPT, *requirements)
        assert ("--require-scope" in library.search_help(expected, None)) is (expected is versions.SCOPE)
        assert (b"--require-scope" in router) is (expected is versions.SCOPE)
        reasons = (versions.REASONS, *prompt)
        batches = (versions.BATCH, *reasons)
        groups = (versions.GROUPS, *batches)
        assert ("unavailable_reason" in library.search_help(expected, None)) is (expected in reasons)
        assert ("--can read-prompt" in library.search_help(expected, None)) is (expected in prompt)
        assert ("--requirements" in library.search_help(expected, None)) is (expected in requirements)
        assert (b"--requirements" in router) is (expected in requirements)
        topics = (versions.TOPICS, *groups)
        recommendations = (versions.RECOMMEND, *topics)
        actions = (versions.ACTIONS, *recommendations)
        assert ("no_topic" in library.search_help(expected, None)) is (expected in topics)
        assert ("combination of words" in library.search_help(expected, None)) is (expected in groups)
        varied = (versions.VARIED, *actions)
        assert (b"--explain" in router) is (expected in (versions.OVERLAP, versions.FOCUSED, versions.PAGED, *varied))
        assert (b"--focused" in router) is (expected in (versions.FOCUSED, versions.PAGED, *varied))
        assert (b"--offset" in router) is (expected in (versions.PAGED, *varied))
        for flag in ("--varied", "--distinct"):
            assert (flag.encode() in router) is (expected in varied)
            assert (flag in library.search_help(expected, None)) is (expected in varied)
        for flag, supported in (("--can", actions), ("--recommend", recommendations), ("--also", batches)):
            assert (flag.encode() in router) is (expected in supported)
            assert (flag in library.search_help(expected, None)) is (expected in supported)
        assert (b"--details" in router) is (expected is not versions.PREVIEW)
        for path in files:
            mixed = {**files, path: {**files[path], "sha256": (current if build is original else original)[path]}}
            with pytest.raises(ValueError, match="search program"):
                library.verify_search_program(mixed)
        if expected is versions.DETAILS:
            for path in files:
                mixed = {**files, path: {**files[path], "sha256": current[path]}}
                with pytest.raises(ValueError, match="search program"):
                    library.verify_search_program(mixed)


STUDY = Path(__file__).resolve().parents[1] / "artifacts/research/2026-12-14/skillret-discovery"
DEPTH_STUDY = STUDY.parents[1] / "2026-12-20/retrieval-depth"


def test_retrieval_depth_distinguishes_first_hit_from_complete_retrieval():
    study = runpy.run_path(str(DEPTH_STUDY / "verify.py"))
    rows = {"first": (2, "00011", "10001"), "second": (1, "1", ""), "third": (1, "", "001")}
    scores = study["scores"](rows)
    assert scores["3"]["full"] == {"any": 2, "complete": 1, "mean_recall": 0.5}
    assert scores["3"]["full_only"] == 2 and scores["3"]["summary_only"] == 1
    assert scores["5"]["full"]["complete"] == 2
    assert scores["5"]["summary"]["complete"] == 2


def test_retrieval_depth_reconstructs_both_conditions():
    study = runpy.run_path(str(DEPTH_STUDY / "verify.py"))
    results = study["verify"](DEPTH_STUDY)
    assert results["requests"] == 4096
    for row in results["cutoffs"].values():
        assert row["full"]["any"] - row["summary"]["any"] == row["full_only"] - row["summary_only"]


def test_retrieval_depth_keeps_the_earlier_training_panels_separate():
    prior: set[str] = set()
    for path in (
        STUDY / "pilot.tsv",
        STUDY / "transfer.tsv",
        PAIR_STUDY.with_name("installed-skill-search") / "hits.tsv",
        PAIR_STUDY / "hits.tsv",
        PAIR_STUDY.with_name("window-retrieval") / "hits.tsv",
    ):
        prior.update(line.split("\t")[0] for line in path.read_text("ascii").splitlines()[1:])
    study = runpy.run_path(str(DEPTH_STUDY / "verify.py"))
    rows = study["outcomes"]((DEPTH_STUDY / "hits.tsv").read_bytes())
    assert len(prior) == 18944 and prior.isdisjoint(rows)


@pytest.mark.parametrize("defect", ["duplicate", "absent", "impossible", "nonbinary", "changed"])
def test_retrieval_depth_rejects_bad_evidence(tmp_path, defect):
    study = runpy.run_path(str(DEPTH_STUDY / "verify.py"))
    lines = (DEPTH_STUDY / "hits.tsv").read_text(encoding="ascii").splitlines()
    if defect == "duplicate":
        lines[2] = lines[1]
    elif defect == "absent":
        lines.pop()
    elif defect in ("impossible", "nonbinary"):
        mask = "11" if defect == "impossible" else "2"
        lines[1] = lines[1].split("\t")[0] + f"\t1\t-\t{mask}"
    report = json.loads((DEPTH_STUDY / "scores.json").read_bytes())
    if defect == "changed":
        report["cutoffs"]["3"]["full_only"] += 1
    (tmp_path / "scores.json").write_bytes(json.dumps(report).encode())
    (tmp_path / "hits.tsv").write_bytes(("\n".join(lines) + "\n").encode())
    with pytest.raises(ValueError):
        study["verify"](tmp_path)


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


PAIR_STUDY = STUDY.parents[1] / "2026-12-15/body-pair-ranking"
PARTIAL = PAIR_STUDY.with_name("partial-libraries")


def test_missing_skill_and_dropped_hits_are_separate_outcomes():
    study = runpy.run_path(str(PARTIAL / "verify.py"))
    results = study["verify"](PARTIAL, PAIR_STUDY)
    for groups in results.values():
        assert not groups["all"]["passes"]
        assert groups["all"]["count"] == groups["same_category"]["count"] + groups["uniform"]["count"]
    pair = study["Pair"]
    # Removing a distractor promotes the only relevant result. Dropping every
    # suggestion on the second request loses a hit even with a correct abstention.
    sample = [pair(2, 3, 0b110, 2, 0), pair(1, 1, 0, 1, 0), pair(0, 0, 0, 0, 0)]
    assert study["metrics"](sample, True) == dict(first=1, hits=1, present_empty=2, absent_empty=3, paired=1)
    assert study["metrics"](sample, False) == dict(first=1, hits=2, present_empty=1, absent_empty=1, paired=0)


@pytest.mark.parametrize("defect", ["position", "mask", "duplicate", "omitted", "metric", "swapped"])
def test_partial_library_replay_refuses_inconsistent_evidence(tmp_path, defect):
    study = runpy.run_path(str(PARTIAL / "verify.py"))
    for name in ("protocol.md", "experiment.py", "outcomes.tsv", "results.json"):
        shutil.copyfile(PARTIAL / name, tmp_path / name)
    results = tmp_path / "results.json"
    report = json.loads(results.read_bytes())
    if defect == "metric":
        report["results"]["replication"]["same_category"]["candidate"]["paired"] += 1
    else:
        path = tmp_path / "outcomes.tsv"
        lines = path.read_text().splitlines()
        if defect == "omitted":
            lines.pop()
        elif defect == "duplicate":
            lines[1] = lines[2]
        elif defect == "swapped":
            lines[1], lines[2] = lines[2], lines[1]
        else:
            fields = lines[1].split("\t")
            fields[1 if defect == "position" else 3] = "8"
            lines[1] = "\t".join(fields)
        path.write_bytes(("\n".join(lines) + "\n").encode())
        report["files"]["outcomes.tsv"] = study["sha"](path)
    results.write_bytes(json.dumps(report).encode())
    with pytest.raises(ValueError):
        study["verify"](tmp_path, PAIR_STUDY)


@pytest.mark.parametrize("order,flags", [(["a"], [1]), (["a", "a"], [True, False]), (["a"], [])])
def test_partial_library_masks_require_one_boolean_per_unique_prediction(order, flags):
    study = runpy.run_path(str(PARTIAL / "verify.py"))
    with pytest.raises(ValueError):
        study["to_mask"]([order, flags])


def test_recompute_body_pair_comparisons_and_decision():
    study = runpy.run_path(str(PAIR_STUDY / "verify.py"))
    report, observations = study["verify"](PAIR_STUDY)
    assert len(observations) == 8192
    assert report["inputs"] == json.loads((STUDY / "transfer.json").read_bytes())["protocol"]["inputs"]
    groups = report["results"]["replication"]
    for field in ("misses", "complete", "recall"):
        block = groups["all"]["5"]
        before = block["current"][field]
        block["current"][field] = block["previous"][field] + (1 if field == "misses" else -1)
        assert not study["passes_protocol"](groups)
        block["current"][field] = before
    groups["multiple"]["3"]["current"]["complete"] = 0
    assert not study["passes_protocol"](groups)


@pytest.mark.parametrize("defect", ["impossible", "duplicate", "changed_metric", "changed_design"])
def test_body_pair_comparison_rejects_bad_evidence(tmp_path, defect):
    verify = runpy.run_path(str(PAIR_STUDY / "verify.py"))["verify"]
    for file in ("hits.tsv", "results.json", "protocol.md"):
        shutil.copyfile(PAIR_STUDY / file, tmp_path / file)
    if defect == "changed_metric":
        path = tmp_path / "results.json"
        report = json.loads(path.read_bytes())
        report["results"]["development"]["two"]["10"]["ties"] += 1
        path.write_text(json.dumps(report), encoding="utf-8")
    elif defect == "changed_design":
        (tmp_path / "protocol.md").write_text("", encoding="utf-8")
    else:
        path = tmp_path / "hits.tsv"
        rows = path.read_text(encoding="utf-8").splitlines()
        rows[-1] = rows[1] if defect == "duplicate" else rows[-1].rsplit("\t", 1)[0] + "\t1024"
        path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    with pytest.raises(ValueError):
        verify(tmp_path)


def test_overlap_and_ranking_agree_with_an_independent_word_inventory():
    from _package_ranking import rank_with_overlap

    docs = [
        Document("x", "Café", "run C++", "Café C++ λ λ"),
        Document("y", "C#", "λ", "run C++"),
        Document("z", "", "", "no match"),
    ]
    for query, expected in [
        ("CAFÉ cafe\u0301 C++ λ run", {"x": (3, 1, 0), "y": (1, 2, 1)}),
        ("C# C++ C# C++", {"x": (1, 0, 1), "y": (1, 1, 0)}),
        ("unknown", {}),
        ("", {}),
    ]:
        order, counts = rank_with_overlap(iter(docs), query, limit=3)
        assert order == rank_task(iter(docs), query) == TaskIndex(docs).rank(query)
        assert set(order) == expected.keys()
        assert counts == {
            k: {"scope": scope, "instructions_only": extra, "missing": absent}
            for k, (scope, extra, absent) in expected.items()
        }
        short, first = rank_with_overlap(reversed(docs), query, limit=1)
        assert short == order
        assert list(first) == order[:1]
        assert all(counts[k] == v for k, v in first.items())


def test_focused_task_search_filters_before_pagination(tmp_path, monkeypatch):
    import _installed_search as search

    docs = [
        Document("body", "", "", "violet amber quartz"),
        Document("one", "violet", "", "amber"),
        Document("two", "amber", "", "quartz"),
    ]
    rows = {doc.identifier: {"entrypoint": doc.identifier, "preview": doc.name} for doc in docs}
    manifest = {"routing_version": 3, "variant": "maintained", "files": {}, "skills": []}
    monkeypatch.setattr(search, "_read", lambda *_: json.dumps(manifest).encode())
    monkeypatch.setattr(search, "entries", lambda _: rows)
    monkeypatch.setattr(search, "_documents", lambda *_: iter(docs))
    monkeypatch.setattr(search, "_checked", lambda *_: b"")
    query = "violet amber quartz"
    assert rank_task(docs, query)[0] == "body"
    short = search.search(tmp_path, query, exact=False, limit=1, focused=True)
    full = search.search(tmp_path, query, exact=False, limit=5, focused=True, explain=True)
    assert short["more"] and not full["more"]
    assert {row["entrypoint"] for row in full["matches"]} == {"one", "two"}
    assert short["matches"][0]["entrypoint"] == full["matches"][0]["entrypoint"]
    second = search.search(tmp_path, query, exact=False, limit=1, offset=1, focused=True, explain=True)
    assert second == {"matches": full["matches"][1:], "more": False}
    assert all(row["overlap"] == {"scope": 1, "instructions_only": 1, "missing": 1} for row in full["matches"])
    for task in ("violet violet unmatched", "the and", "quartz"):
        assert search.search(tmp_path, task, exact=False, limit=1, focused=True) == {"matches": [], "more": False}


def test_depth_report_reconstructs_paired_counts_and_chart(capsys):
    assert depth.main(["--check", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    study = runpy.run_path(str(DEPTH_STUDY / "verify.py"))
    original = study["verify"](DEPTH_STUDY)
    assert report["panel_sha256"] == original["hits_sha256"]
    rows = report["rows"]
    assert len(rows) == 27
    assert {(r["labels"], r["depth"]) for r in rows} == set(itertools.product((1, 2, 3), range(1, 10)))
    panel = study["outcomes"]((DEPTH_STUDY / "hits.tsv").read_bytes())
    for row in rows:
        k, labels = row["depth"], row["labels"]
        pairs = [(left[:k], right[:k]) for n, left, right in panel.values() if n == labels]
        complete = [{i for i, pair in enumerate(pairs) if pair[j].count("1") == labels} for j in (0, 1)]
        assert row["requests"] == len(pairs)
        assert row["any"] == sum("1" in right for _, right in pairs)
        assert row["summary_any"] == sum("1" in left for left, _ in pairs)
        assert row["summary_complete"] == len(complete[0])
        assert row["complete"] == len(complete[1])
        assert row["full_only_complete"] == len(complete[1] - complete[0])
        assert row["summary_only_complete"] == len(complete[0] - complete[1])
        changes = [right.count("1") - left.count("1") for left, right in pairs]
        assert row["more_labels"] == sum(d > 0 for d in changes)
        assert row["fewer_labels"] == sum(d < 0 for d in changes)
        assert row["same_count"] == changes.count(0)
        assert row["labels_gained"] == sum(max(d, 0) for d in changes)
        assert row["labels_lost"] == -sum(min(d, 0) for d in changes)
        assert row["labels_gained"] - row["labels_lost"] == sum(changes)
        partial = [
            right.count("1") - left.count("1")
            for left, right in pairs
            if 0 < left.count("1") < labels and 0 < right.count("1") < labels
        ]
        assert row["partial_gains"] == sum(d > 0 for d in partial)
        assert row["partial_losses"] == sum(d < 0 for d in partial)
    assert sum(r["first_hit_after_three"] for r in rows if r["depth"] == 6) == 115
    assert sum(r["partial_at_three_now_complete"] for r in rows if r["depth"] == 9) == 250
    for cutoff, recorded in original["cutoffs"].items():
        block = [r for r in rows if r["depth"] == int(cutoff)]
        assert sum(r["requests"] for r in block) == original["requests"]
        for field in ("any", "complete"):
            assert sum(r[field] for r in block) == recorded["full"][field]
            assert sum(r["summary_" + field] for r in block) == recorded["summary"][field]


def test_depth_check_preserves_mismatched_chart_and_rejects_changed_panel(tmp_path, monkeypatch, capsys):
    target = tmp_path / "chart.svg"
    monkeypatch.setattr(depth, "CHART", target)
    assert depth.main(["--write"]) == 0
    assert target.read_bytes() == (depth.ROOT / "docs/retrieval-depth.svg").read_bytes()
    target.write_bytes(b"stale")
    assert depth.main(["--check"]) == 1
    assert target.read_bytes() == b"stale"
    capsys.readouterr()
    panel = tmp_path / "hits.tsv"
    panel.write_bytes(depth.PANEL.read_bytes().replace(b"100000000", b"010000000", 1))
    monkeypatch.setattr(depth, "PANEL", panel)
    assert depth.main(["--write", "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["ok"] is False
    assert target.read_bytes() == b"stale"


DIVERSITY_STUDY = depth.ROOT / "artifacts/research/2026-12-21/skillret-diversity"


def test_diverse_shortlist_preserves_first_and_breaks_adjusted_ties_by_rank():
    diversify = runpy.run_path(str(DIVERSITY_STUDY / "verify.py"))["diversify"]
    order = ["a", "b", "c", "d"]
    scores = dict(a=10, b=8, c=6, d=4)
    masks = dict(a=1, b=1, c=2, d=4)
    assert diversify(order, scores, masks) == ["a", "c", "b", "d"]
    assert diversify(order, scores, dict.fromkeys(order, 0)) == order
    assert diversify([], {}, {}) == []


def test_diversity_report_pairs_gains_and_losses_and_rejects_drift(tmp_path):
    study = runpy.run_path(str(DIVERSITY_STUDY / "verify.py"))
    verify = study["verify"]
    scores = verify(DIVERSITY_STUDY)
    for group in scores["1"].values():
        assert group["baseline"] == group["candidate"]
        assert group["gained_complete"] == group["lost_complete"] == 0
    for blocks in scores.values():
        for group in blocks.values():
            assert group["candidate"]["complete"] - group["baseline"]["complete"] == (
                group["gained_complete"] - group["lost_complete"]
            )
    top = scores["3"]
    assert [(top[k]["gained_complete"], top[k]["lost_complete"]) for k in ("1", "2", "3")] == [
        (17, 21),
        (77, 16),
        (47, 2),
    ]
    assert top["all"]["candidate"]["any"] < top["all"]["baseline"]["any"]
    candidate = tmp_path / "candidate.txt"
    shutil.copyfile(DIVERSITY_STUDY / candidate.name, candidate)
    (tmp_path / "scores.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="Results differ"):
        verify(tmp_path)
    candidate.write_bytes(candidate.read_bytes()[10:])
    with pytest.raises(ValueError, match="Unexpected candidate"):
        verify(tmp_path)


def test_variety_preserves_full_tail_and_breaks_ties_by_original_rank():
    docs = [Document(f"a{i:02}", "parse", "", "") for i in range(60)]
    docs += [Document(f"b{i:02}", "deploy", "", "") for i in range(60)]
    query = "parse deploy"
    baseline = rank_task(docs, query)
    varied = search.rank_varied(reversed(docs), query)
    assert varied == baseline  # No deploy result is eligible within the first 50.
    docs = docs[:16] + docs[-16:]
    baseline = rank_task(docs, query)
    varied = search.rank_varied(reversed(docs), query)
    assert varied[:2] == ["a00", "b44"]
    assert varied[9:] == [key for key in baseline if key not in varied[:9]]
    assert sorted(varied) == sorted(baseline)
    assert search.rank_varied(docs, "absent") == []
    assert search.rank_varied(docs, "parse parse") == rank_task(docs, "parse parse")


TRADEOFFS = STUDY.parents[1] / "2026-12-26/retrieval-tradeoffs"


@pytest.mark.parametrize("panel", ["exploration", "confirmation"])
def test_retrieval_trial_reconstructs_paired_outcomes(tmp_path, panel):
    study = runpy.run_path(str(TRADEOFFS / "verify.py"))
    scores = study["verify"](TRADEOFFS)[panel]
    lines = (TRADEOFFS / f"{panel}.tsv").read_text("ascii").splitlines()[1:]
    assert len(lines) == 4096
    assert set(scores) == {"1", "3", "6", "9"}
    for cutoff, result in scores.items():
        k = int(cutoff)
        hits = [(int(r[1]), r[2][:k].count("1"), r[3][:k].count("1")) for r in (line.split("\t") for line in lines)]
        counts = [{i for i, row in enumerate(hits) if row[j]} for j in (1, 2)]
        complete = [{i for i, row in enumerate(hits) if row[j] == row[0]} for j in (1, 2)]
        for i, condition in enumerate(("control", "varied")):
            assert result[condition]["any"] == len(counts[i])
            assert result[condition]["complete"] == len(complete[i])
            assert result[condition]["mean_recall"] == round(sum(r[i + 1] / r[0] for r in hits) / len(hits), 6)
        assert result["lost_only_hit"] == len(counts[0] - counts[1])
        assert result["first_hit"] == len(counts[1] - counts[0])
        assert result["gained_complete"] == len(complete[1] - complete[0])
        assert result["lost_complete"] == len(complete[0] - complete[1])
        assert result["gained"] == sum(b > a for _, a, b in hits)
        assert result["lost"] == sum(a > b for _, a, b in hits)
    shutil.copyfile(TRADEOFFS / "exploration.tsv", tmp_path / "exploration.tsv")
    (tmp_path / f"{panel}.tsv").write_bytes((TRADEOFFS / f"{panel}.tsv").read_bytes()[:-1])
    with pytest.raises(ValueError, match="Changed hit masks"):
        study["verify"](tmp_path)


def test_retrieval_trial_checks_predictions_before_reading_labels():
    study = runpy.run_path(str(TRADEOFFS / "verify.py"))
    with pytest.raises(ValueError, match="Prediction drift before scoring"):
        study["grade"]({}, None, {"request": (["first"], ["second"])}, 0)


@pytest.mark.parametrize("query", ["red blue", "red blue red", "c++ café", "C# red", "absent", "the and"])
def test_varied_single_query_matches_reusable_index(query):
    docs = [
        Document(str(i), name, "blue" if i % 2 else "C#", "red " * i + "C++ cafe\u0301")
        for i, name in enumerate(["red", "blue", "C++"] * 21)
    ]
    baseline = rank_task(docs, query)
    varied = search.rank_varied(reversed(docs), query)
    assert varied == search.varied_order(TaskIndex(docs)._ranking, _tokens(query))
    assert varied[:1] == baseline[:1]
    assert set(varied[:9]) <= set(baseline[:50])
    assert varied[9:] == [key for key in baseline if key not in varied[:9]]
    assert sorted(varied) == sorted(baseline)


@pytest.mark.parametrize("varied", [False, True])
def test_batch_preserves_independent_rankings_for_single_words_phrases_and_repeats(varied):
    docs = [
        Document("x", "export", "parse input", "file source path"),
        Document("y", "file", "source", "parse input file"),
        Document("z", "parse", "input", "source file path"),
    ]
    queries = ("file", "parse input", "parse parse", "missing", "source file", "file")
    single = search.rank_varied if varied else rank_task
    assert search.rank_queries(iter(docs), queries, varied=varied) == [single(docs, q) for q in queries]
