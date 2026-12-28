"""Check population accounting with synthetic inputs. These tests never qualify a benchmark."""

import gzip
import json
from argparse import Namespace

import pytest
import report_muse_population as audit
from _muse_pair import sha256


def digest(text: str) -> str:
    return sha256(text.encode())


def test_overlaps_are_global_and_independent_of_read_order(monkeypatch):
    known = {"red": {"0": digest("used")}, "other": {"past": digest("also used")}}
    monkeypatch.setattr(audit, "development_content", lambda: known)
    monkeypatch.setattr(
        audit, "reserved_ids", lambda records: {audit.publisher_digest("red", k) for k in ("0", "alias")}
    )
    rows = [
        ("red", "0", "used"),
        ("red", "alias", "also used"),
        ("red", "2", "unique"),
        ("red", "3", "duplicate"),
        ("blue", "2", "duplicate"),
        ("blue", "3", "used"),
        ("blue", "4", "also used"),
        ("blue", "5", "another"),
        ("blue", "6", "another"),
    ]
    report = audit.summarize(rows)
    assert report == audit.summarize(reversed(rows))
    assert report["rows"] == 9
    assert report["available_distinct_upper_bound"] == 3
    assert report["unshared_rows"] == 1
    assert report["families"]["red"] == {
        "rows": 4,
        "reserved_id": 2,
        "reserved_content_only": 0,
        "repeated_content": 1,
        "unshared_rows": 1,
    }
    assert report["families"]["blue"]["reserved_content_only"] == 2
    assert report["families"]["blue"]["repeated_content"] == 3
    assert "unique" not in str(report) and digest("used") not in str(report)


@pytest.mark.parametrize(
    "extra",
    [
        [],
        [("red", "wrong", "used")],
        [("red", "0", "changed")],
        [("red", "0", "used"), ("red", "0", "different")],
        [("red", "0", "used"), ("red", "1", "")],
        [("red", "0", "used"), ("red", "1", None)],
        [("red", "0", "used"), ("red", 123, "test")],
    ],
)
def test_inconsistent_population_fails_closed(monkeypatch, extra):
    monkeypatch.setattr(audit, "development_content", lambda: {"red": {"0": digest("used")}})
    with pytest.raises(ValueError):
        audit.summarize(extra)


def test_digest_keeps_original_bytes(monkeypatch):
    monkeypatch.setattr(audit, "development_content", lambda: {"red": {"0": digest("x\r\n")}})
    result = audit.summarize([("red", "0", "x\r\n"), ("red", "1", "x\n"), ("red", "2", "x")])
    assert result["unshared_rows"] == 2


def test_publisher_readers_project_original_ids_and_ignore_solutions(tmp_path, monkeypatch):
    args = Namespace(evalplus=tmp_path, reasoning=tmp_path, ifeval=tmp_path, bigcodebench=tmp_path / "offline")

    def save(name, raw):
        (tmp_path / name).write_bytes(raw)
        return sha256(raw)

    datasets = {}
    for family, prefix in [("HumanEvalPlus", "HumanEval"), ("MbppPlus", "Mbpp")]:
        filename = family + ".jsonl.gz"
        raw = ('{"task_id":"' + prefix + '/4","prompt":"line","unused":[1e999]}').encode()
        datasets[filename] = save(filename, gzip.compress(raw))
    monkeypatch.setattr(audit.coding, "DATASETS", datasets)
    monkeypatch.setattr(
        audit.reasoning,
        "DATA",
        {
            "test.jsonl": save("test.jsonl", b'{"question":"q","answer":"a"}'),
            "part.json": save("part.json", b'{"examples":[{"input":"i","target":"t"}]}'),
        },
    )
    monkeypatch.setattr(audit.writing, "FRAME", save("input_data.jsonl", b'{"key":71,"prompt":"p"}'))
    monkeypatch.setattr(audit, "library_rows", lambda path: iter([("bigcodebench", "BigCodeBench/47", "code")]))
    monkeypatch.setattr(
        audit, "EXPECTED", dict.fromkeys(["humaneval", "mbpp", "gsm8k", "bbh", "ifeval", "bigcodebench"], 1)
    )
    rows = list(audit.population(args))
    assert sorted(rows) == sorted(
        [
            ("humaneval", "HumanEval/4", "line"),
            ("mbpp", "Mbpp/4", "line"),
            ("gsm8k", "test.jsonl/0", "q"),
            ("bbh", "part.json/0", "i"),
            ("ifeval", "71", "p"),
            ("bigcodebench", "BigCodeBench/47", "code"),
        ]
    )
    monkeypatch.setitem(audit.EXPECTED, "gsm8k", 2)
    with pytest.raises(ValueError):
        list(audit.population(args))
    (tmp_path / "test.jsonl").write_bytes(b"changed")
    with pytest.raises(ValueError, match="Unbound"):
        list(audit.population(args))


def test_unavailable_source_does_not_disclose_paths(tmp_path, capsys):
    args = [
        arg for option in ("evalplus", "reasoning", "ifeval", "bigcodebench") for arg in ("--" + option, str(tmp_path))
    ]
    assert audit.main([*args, "--json"]) == 1
    output = capsys.readouterr()
    assert json.loads(output.out) == {"ok": False}
    assert not output.err
    assert str(tmp_path) not in output.out


def manifest(family, key, prompt, plan="plan"):
    return {
        "benchmark": family,
        "plan_sha256": digest(plan),
        "source_sha256": audit.sources()[family],
        "grader_sha256": digest("grader"),
        "guidance_sha256": digest("guide"),
        "exposure_review_sha256": digest("review"),
        "settings_sha256": digest("settings"),
        "subject_sha256": digest("subject"),
        "pairs": [{"publisher_id_sha256": audit.publisher_digest(family, key), "task_sha256": digest(prompt)}],
    }


@pytest.fixture
def frames(monkeypatch):
    monkeypatch.setattr(audit, "development_content", lambda: {"gsm8k": {"0": digest("example")}})
    monkeypatch.setattr(audit, "reserved_ids", lambda records: {audit.publisher_digest("gsm8k", "0")})
    return [("gsm8k", "0", "example"), ("gsm8k", "1", "one"), ("gsm8k", "2", "two"), ("bbh", "3", "one")]


@pytest.mark.parametrize("reverse", [False, True])
def test_reserved_id_without_a_stored_digest_excludes_copies_across_families(frames, monkeypatch, reverse):
    reserved = {audit.publisher_digest("gsm8k", key) for key in ("0", "older")}
    monkeypatch.setattr(audit, "reserved_ids", lambda records: reserved)
    rows = [
        *frames,
        ("bbh", "copy", "reserved prompt"),
        ("gsm8k", "older", "reserved prompt"),
        ("gsm8k", "also-copy", "reserved prompt"),
    ]
    if reverse:
        rows.reverse()
    summary = audit.summarize(iter(rows))
    assert summary["families"]["gsm8k"]["reserved_id"] == 2
    assert summary["families"]["gsm8k"]["reserved_content_only"] == 1
    assert summary["families"]["bbh"]["reserved_content_only"] == 1
    assert summary["available_distinct_upper_bound"] == 2
    assert summary["unshared_rows"] == 1
    assert "reserved prompt" not in str(summary)
    for family, key in (("bbh", "copy"), ("gsm8k", "also-copy")):
        with pytest.raises(ValueError, match="Unmatched or repeated publisher input"):
            audit.summarize(iter(rows), [manifest(family, key, "reserved prompt")])
    assert audit.summarize(iter(rows), [manifest("gsm8k", "2", "two")])["preflight"]["pairs"] == 1


def test_batch_preflight_binds_ids_to_sources_without_reading_answers(frames):
    first = manifest("gsm8k", "1", "one")
    second = manifest("gsm8k", "2", "two", "other")
    result = audit.summarize(frames, [first, second])
    assert result["preflight"] == {"manifests": 2, "pairs": 2}
    assert result == audit.summarize(reversed(frames), [second, first])
    assert "one" not in json.dumps(result) and digest("two") not in str(result)


@pytest.mark.parametrize(
    "change",
    [
        "wrong_key",
        "reassigned",
        "wrong_suite",
        "source",
        "outcome",
        "extra",
        "reserved",
        "bad_hash",
        "empty",
        "wrong_shape",
    ],
)
def test_invalid_preflight_rejected(frames, change):
    plan = manifest("gsm8k", "2", "two")
    pair = plan["pairs"][0]
    if change == "wrong_key":
        pair["publisher_id_sha256"] = digest("unpublished")
    elif change == "reassigned":
        pair["task_sha256"] = digest("one")
    elif change == "wrong_suite":
        plan["benchmark"] = "bbh"
        plan["source_sha256"] = audit.sources()["bbh"]
    elif change == "source":
        plan["source_sha256"] = digest("different")
    elif change == "outcome":
        pair["collection"] = True
    elif change == "extra":
        plan["records_sha256"] = digest("record")
    elif change == "reserved":
        plan = manifest("gsm8k", "0", "example")
    elif change == "bad_hash":
        plan["grader_sha256"] = "not a digest"
    elif change == "empty":
        plan["pairs"] = []
    else:
        plan = []
    with pytest.raises(ValueError):
        audit.summarize(frames, [plan])


@pytest.mark.parametrize("other", ["shared_content", "shared_id", "shared_plan"])
def test_preflight_checks_across_manifests(frames, other):
    first = manifest("gsm8k", "1", "one")
    second = {
        "shared_id": manifest("gsm8k", "1", "one", "other"),
        "shared_content": manifest("bbh", "3", "one", "other"),
        "shared_plan": manifest("gsm8k", "2", "two"),
    }[other]
    with pytest.raises(ValueError):
        audit.summarize(frames, [first, second])


def test_cli_checks_whole_batch_and_keeps_malformed_data_private(frames, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(audit, "population", lambda args: iter(frames))
    args = [
        arg for option in ("evalplus", "reasoning", "ifeval", "bigcodebench") for arg in ("--" + option, str(tmp_path))
    ]
    path = tmp_path / "input.json"
    path.write_text(json.dumps(manifest("gsm8k", "1", "one")))
    args.extend(["--manifest", str(path), "--json"])
    assert audit.main(args) == 0
    assert json.loads(capsys.readouterr().out)["preflight"]["pairs"] == 1
    assert audit.main([*args, "--manifest", str(path)]) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}
    path.write_text('{"secret detail":1,"secret detail":2}')
    assert audit.main(args) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}


def test_private_draft_limit_checked_before_parsing(tmp_path):
    path = tmp_path / "manifest"
    path.write_bytes(b"{}" + b" " * (2 * 1024**2))
    with pytest.raises(ValueError, match="2 MiB"):
        audit.read_draft(path)
    with pytest.raises(ValueError, match="file"):
        audit.read_draft(tmp_path)


def test_cli_plain_summary_does_not_claim_confirmation(frames, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(audit, "population", lambda args: iter(frames))
    args = [
        arg for option in ("evalplus", "reasoning", "ifeval", "bigcodebench") for arg in ("--" + option, str(tmp_path))
    ]
    path = tmp_path / "draft"
    path.write_text(json.dumps(manifest("gsm8k", "1", "one")))
    assert audit.main([*args, "--manifest", str(path)]) == 0
    text = capsys.readouterr().out
    assert "At most 2 distinct inputs" in text
    assert "1 proposed" in text and "No grading or confirmation credit" in text
    assert str(path) not in text


@pytest.mark.parametrize("reverse", [False, True])
def test_review_tracks_cross_family_links_including_an_unselected_bridge(monkeypatch, reverse):
    # 18 distinct windows per row. Each step retains 16 of 20 in the union.
    base = [f"private{i}" for i in range(22)]
    bridge = ["start", "here", *base[2:]]
    endpoint = [*bridge[:-2], "finish", "there"]
    rows = [
        ("bbh", "reserved", " ".join(base)),
        ("gsm8k", "bridge", " ".join(bridge)),
        ("bbh", "endpoint", " ".join(endpoint)),
        ("gsm8k", "short", " ".join(base[:13])),
        ("gsm8k", "unrelated", " ".join(f"other{i}" for i in range(14))),
    ]
    monkeypatch.setattr(audit, "development_content", lambda: {})
    monkeypatch.setattr(audit, "reserved_ids", lambda records: {audit.publisher_digest("bbh", "reserved")})
    first = manifest(*rows[4])
    first["pairs"].extend(manifest(*rows[3])["pairs"])
    second = manifest(*rows[2], "another plan")
    drafts = [first, second]
    if reverse:
        rows.reverse()
    result = audit.summarize(iter(rows), iter(drafts), review_overlap=True)
    overlap = result.pop("overlap")
    assert result == audit.summarize(rows, drafts)
    assert overlap["screened_rows"] == 4 and overlap["too_short"] == 1
    assert overlap["linked_pairs"] == 2 and overlap["linked_rows"] == 3
    assert overlap["groups"] == 1 and overlap["largest_group"] == 3
    assert overlap["direct_candidates"] == 1 and overlap["candidates_in_exposed_groups"] == 2
    assert overlap["draft_review"] == [
        {"manifest": 1, "pair": 2, "reason": "too_short"},
        {"manifest": 2, "pair": 1, "reason": "indirect", "group": 1},
    ]
    excluded_position, bridge_position, endpoint_position = (5, 4, 3) if reverse else (1, 2, 3)
    assert overlap["draft_groups"] == [
        {
            "group": 1,
            "rows": sorted([excluded_position, bridge_position, endpoint_position]),
            "excluded_rows": [excluded_position],
            "links": [[3, 4], [4, 5]] if reverse else [[1, 2], [2, 3]],
        }
    ]
    direct = manifest("gsm8k", "bridge", " ".join(bridge))
    assert audit.summarize(rows, [direct], review_overlap=True)["overlap"]["draft_review"] == [
        {"manifest": 1, "pair": 1, "reason": "direct", "group": 1}
    ]
    assert audit.summarize(rows, review_overlap=True)["overlap"]["draft_groups"] == []
    assert "private" not in str(overlap)
    assert all(value not in str(overlap) for value in second["pairs"][0].values())


def test_review_normalizes_for_matching_only_and_counts_distinct_windows(frames):
    prompt = " ".join(f"b{i}" for i in range(14))
    first = ("bbh", "first", prompt)
    second = ("bbh", "second", prompt.replace("b", "Ｂ"))
    rows = [*frames, first, second, ("gsm8k", "repeats", "token " * 90)]
    drafts = [manifest(*first), manifest(*second, "another plan")]
    result = audit.summarize(rows, drafts, review_overlap=True)
    assert result["preflight"]["pairs"] == 2
    review = result["overlap"]
    assert review["screened_rows"] == 2 and review["too_short"] == 5
    assert review["linked_pairs"] == review["groups"] == 1
    assert review["direct_candidates"] == review["candidates_in_exposed_groups"] == 0
    assert review["draft_groups"] == [{"group": 1, "rows": [5, 6], "excluded_rows": [], "links": [[5, 6]]}]
    assert review["draft_review"] == [{"manifest": i, "pair": 1, "reason": "related", "group": 1} for i in (1, 2)]


def test_overlap_cli_preserves_exact_errors_and_private_inputs(frames, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(audit, "population", lambda args: iter(frames))
    args = [
        arg for option in ("evalplus", "reasoning", "ifeval", "bigcodebench") for arg in ("--" + option, str(tmp_path))
    ]
    path = tmp_path / "confidential"
    path.write_text(json.dumps(manifest("gsm8k", "1", "one")))
    args.extend(["--review-overlap", "--manifest", str(path)])
    assert audit.main(args) == 0
    text = capsys.readouterr().out
    assert "0 linked pairs" in text and "4 too short" in text and str(path) not in text
    assert audit.main([*args, "--json"]) == 0
    review = json.loads(capsys.readouterr().out)["overlap"]
    assert review["groups"] == review["largest_group"] == 0
    assert review["draft_review"] == [{"manifest": 1, "pair": 1, "reason": "too_short"}]
    path.write_text(json.dumps(manifest("gsm8k", "0", "example")))
    assert audit.main([*args, "--json"]) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}


def test_index_matches_exhaustive_set_comparison_on_repeated_and_unequal_windows(monkeypatch):
    monkeypatch.setattr(audit, "development_content", lambda: {})
    monkeypatch.setattr(audit, "reserved_ids", lambda records: set())
    base = [f"word{i}" for i in range(24)]
    series = [base[:end] + base[:repeat] for end in range(17, 25) for repeat in (0, 1, 5, 6, 12)]
    rows = [("bbh", str(i), " ".join(seq)) for i, seq in enumerate(series)]
    windows = [set(zip(seq, seq[1:], seq[2:], seq[3:], seq[4:], strict=False)) for seq in series]
    expected = {
        (i + 1, j + 1)
        for i, left in enumerate(windows)
        for j, right in enumerate(windows)
        if i < j and len(left & right) / len(left | right) >= 0.8
    }
    draft = manifest(*rows[0])
    draft["pairs"] = [manifest(*row)["pairs"][0] for row in rows]
    review = audit.summarize(rows, [draft], review_overlap=True)["overlap"]
    actual = {tuple(link) for group in review["draft_groups"] for link in group["links"]}
    assert 0 < len(expected) < len(rows) * (len(rows) - 1) // 2
    assert actual == expected and review["linked_pairs"] == len(expected)
