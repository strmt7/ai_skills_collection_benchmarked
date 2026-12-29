"""Exercise source exclusions and exact draw replay with synthetic inputs only."""

from __future__ import annotations

import json
from collections import Counter

import draw_muse_sample as sampling
import pytest
import report_muse_population as audit
from _confirmation import ENROLLMENT_INPUTS
from _muse_pair import encode, sha256


def prompt(key):
    return " ".join(f"{key}word{i}" for i in range(24))


@pytest.fixture
def rows(monkeypatch):
    monkeypatch.setattr(audit, "development_content", lambda: {})
    monkeypatch.setattr(audit, "reserved_ids", lambda records: {audit.publisher_digest("gsm8k", "known")})
    data = [(f, str(i), prompt(f + str(i))) for f in ("gsm8k", "bbh") for i in range(7)]
    data.extend(
        [
            ("bbh", "copy", prompt("held")),
            ("gsm8k", "known", prompt("held")),
            ("bbh", "short", "tiny"),
            ("gsm8k", "duplicate", prompt("same")),
            ("bbh", "duplicate", prompt("same")),
            ("gsm8k", "similar", prompt("network")),
            ("bbh", "similar", prompt("network") + " extra"),
        ]
    )
    monkeypatch.setattr(audit, "population", lambda args: iter(data))
    return data


def plan(frame):
    return {
        "schema_version": 1,
        "frame_sha256": frame["frame_sha256"],
        "seed_sha256": sha256(b"rehearsal"),
        "counts": {"bbh": 3, "gsm8k": 4},
    }


def test_full_frame_is_independent_of_read_order_and_excludes_all_review_rows(rows):
    frame, pools = sampling.sampling_frame(iter(rows), [])
    assert frame["unshared_rows"] == 17
    assert frame["held_for_review"] == 3
    assert frame["available"] == {"bbh": 7, "gsm8k": 7}
    for family, pool in pools.items():
        assert pool == {
            audit.publisher_digest(family, str(i)): sha256(prompt(family + str(i)).encode()) for i in range(7)
        }
    original = sampling.draw(plan(frame), frame, pools)
    other, reversed_pools = sampling.sampling_frame(reversed(rows), [])
    assert frame == other and original == sampling.draw(plan(other), other, reversed_pools)
    # Fixed vectors guard both permutations and allocation of an odd extra lead.
    roster = {"bbh": [0, 3, 1], "gsm8k": [4, 6, 0, 1]}
    guided = {"bbh": {3}, "gsm8k": {0, 4}}
    for study in original["studies"]:
        family = study["benchmark"]
        n = plan(frame)["counts"][family]
        assert [p["publisher_id_sha256"] for p in study["pairs"]] == [
            audit.publisher_digest(family, str(i)) for i in roster[family]
        ]
        assert study["first"] == ["collection" if i in guided[family] else "default" for i in roster[family]]
        assert len(study["pairs"]) == len(study["first"]) == n
        assert set(study["first"]) == {"default", "collection"}
        assert sorted(Counter(study["first"]).values()) == [n // 2, n - n // 2]


def test_holds_are_strict_and_change_the_commitment_even_at_equal_counts(rows):
    a, b = [audit.publisher_digest("bbh", str(i)) for i in (0, 1)]
    for invalid in [None, a, [a, a], [True], [audit.publisher_digest("bbh", "short")], ["unknown"]]:
        with pytest.raises(ValueError):
            sampling.sampling_frame(rows, invalid)
    first, pools = sampling.sampling_frame(rows, [a])
    assert first["additional_holds"] == 1 and a not in pools["bbh"]
    second, other = sampling.sampling_frame(rows, [b])
    assert first["available"] == second["available"]
    with pytest.raises(ValueError):
        sampling.draw(plan(first), second, other)
    assert sampling.sampling_frame(rows, [a, b]) == sampling.sampling_frame(rows, [b, a])


@pytest.mark.parametrize(
    "change",
    [
        {"schema_version": True},
        {"seed_sha256": "0"},
        {"seed_sha256": "A" * 64},
        {"frame_sha256": "0" * 64},
        {"scores": []},
        {"counts": []},
        {"counts": {}},
        {"counts": {"new": 1}},
        {"counts": {"bbh": 8}},
        {"counts": {"bbh": 0}},
        {"counts": {"bbh": True}},
        {"counts": {"bbh": 1.0}},
    ],
)
def test_invalid_plans_cannot_shrink_or_pad_samples(rows, change):
    frame, pools = sampling.sampling_frame(rows, [])
    with pytest.raises(ValueError):
        sampling.draw({**plan(frame), **change}, frame, pools)


def invoke(capsys, *options, ok=True):
    args = ["--evalplus", "a", "--reasoning", "b", "--ifeval", "c", "--bigcodebench", "d", "--json"]
    assert sampling.main([*args, *map(str, options)]) == int(not ok)
    captured = capsys.readouterr()
    assert not captured.err
    result = json.loads(captured.out)
    assert result["ok"] is ok
    if not ok:
        assert result == {"ok": False}
    return result


def test_private_replay_rejects_modified_orders_seed_holds_and_overwrites(rows, tmp_path, capsys):
    hold, recipe, output = (tmp_path / name for name in ("hold", "plan", "draw"))
    identity = audit.publisher_digest("bbh", "0")
    hold.write_bytes(encode([identity]))
    args = ["--withhold", hold]
    frame = invoke(capsys, *args)
    assert frame["additional_holds"] == 1
    settings = plan(frame)
    recipe.write_bytes(encode(settings))
    args.extend(["--plan", recipe])
    result = invoke(capsys, *args, "--output", output)
    data = output.read_bytes()
    assert sha256(data) == result["draw_sha256"]
    assert result["selected"] == settings["counts"]
    assert identity.encode() not in data and b"word0" not in data
    assert str(tmp_path) not in str(result) and settings["seed_sha256"] not in str(result)
    assert all(
        pair["publisher_id_sha256"] not in str(result) and pair["task_sha256"] not in str(result)
        for group in json.loads(data)["studies"]
        for pair in group["pairs"]
    )
    assert "pairs" not in result and "studies" not in result and "draft_batch_sha256" not in result
    assert invoke(capsys, *args, "--check", output) == result
    invoke(capsys, *args, "--output", output, ok=False)
    assert output.read_bytes() == data
    invoke(capsys, "--plan", recipe, "--check", output, ok=False)
    modified = json.loads(data)
    modified["studies"][0]["first"][0] = "changed"
    output.write_bytes(encode(modified))
    invoke(capsys, *args, "--check", output, ok=False)
    output.write_bytes(data)
    recipe.write_bytes(encode({**settings, "seed_sha256": sha256(b"another")}))
    invoke(capsys, *args, "--check", output, ok=False)
    recipe.write_text('{"counts":{},"counts":{}}', encoding="utf-8")
    invoke(capsys, *args, "--check", output, ok=False)


def test_draft_check_matches_all_families_exactly_once_and_binds_ordinary_metadata(rows, tmp_path, capsys):
    recipe, output = tmp_path / "recipe", tmp_path / "private"
    recipe.write_bytes(encode(plan(invoke(capsys))))
    invoke(capsys, "--plan", recipe, "--output", output)
    check = ["--plan", recipe, "--check", output]
    files = []
    for study in json.loads(output.read_bytes())["studies"]:
        family = study["benchmark"]
        record = {key: sha256(key.encode()) for key in ENROLLMENT_INPUTS}
        record.update(benchmark=family, plan_sha256=sha256(family.encode()), source_sha256=study["source_sha256"])
        path = tmp_path / family
        path.write_bytes(encode({**record, "pairs": study["pairs"]}))
        files.append(path)
    first, second = files
    args = [*check, "--manifest", first, "--manifest", second]
    reply = invoke(capsys, *args)
    bound = [*args, "--expect-batch", reply["draft_batch_sha256"]]
    assert invoke(capsys, *bound) == reply
    invoke(capsys, *check, "--expect-batch", reply["draft_batch_sha256"], ok=False)
    invoke(capsys, *args, "--expect-batch", "", ok=False)
    assert invoke(capsys, *check, "--manifest", second, "--manifest", first) == reply
    invoke(capsys, *check, "--manifest", first, ok=False)
    invoke(capsys, *check, "--manifest", first, "--manifest", first, ok=False)
    current = json.loads(first.read_bytes())
    pairs = current["pairs"]
    available = [
        {"publisher_id_sha256": audit.publisher_digest(f, key), "task_sha256": sha256(text.encode())}
        for f, key, text in rows[:14]
        if f == "bbh"
    ]
    unused = next(pair for pair in available if pair not in pairs)
    for replacement in [
        {"pairs": pairs[:-1]},
        {"pairs": pairs[::-1]},
        {"pairs": [unused, *pairs[1:]]},
        {"pairs": [{**pairs[0], "collection": True}, *pairs[1:]]},
        {"source_sha256": "0" * 64},
        {"subject_sha256": "0" * 64},
    ]:
        first.write_bytes(encode({**current, **replacement}))
        invoke(capsys, *args, ok=False)
    first.write_bytes(b"null")
    invoke(capsys, *args, ok=False)
    first.write_bytes(encode({**current, "guidance_sha256": "f" * 64}))
    assert invoke(capsys, *args)["draft_batch_sha256"] != reply["draft_batch_sha256"]
    invoke(capsys, *bound, ok=False)


@pytest.mark.parametrize(
    "options", [["--manifest", "absent"], ["--plan", "absent"], ["--output", "absent"], ["--check", "absent"]]
)
def test_no_implicit_draw_or_unverified_batch(rows, capsys, options):
    invoke(capsys, *options, ok=False)


def test_automatic_hold_matches_the_original_explicit_draw(monkeypatch):
    control = "HumanEval/72"
    task = prompt("control")
    identity = audit.publisher_digest("humaneval", control)
    rows = [("humaneval", control, task), ("humaneval", "new", prompt("new")), ("bbh", "extra", prompt("extra"))]
    manual = audit.publisher_digest("bbh", "extra")
    monkeypatch.setattr(audit, "development_content", lambda: {"humaneval": {control: sha256(task.encode())}})
    frame, pools = sampling.sampling_frame(rows, [manual])
    assert frame["publisher_reservations"] == frame["additional_holds"] == 1
    assert pools == {
        "bbh": {},
        "humaneval": {audit.publisher_digest("humaneval", "new"): sha256(prompt("new").encode())},
    }
    assert sampling.sampling_frame(reversed(rows), [identity, manual]) == (frame, pools)
    with pytest.raises(ValueError, match="distinct additional holds"):
        sampling.sampling_frame(rows, [identity, identity])
    with pytest.raises(ValueError, match="Missing development IDs"):
        sampling.sampling_frame(rows[1:], [])
    with pytest.raises(ValueError, match="differs from publisher"):
        sampling.sampling_frame([("humaneval", control, task + " ")], [])
    # A renamed copy remains excluded even if the original suite is absent.
    assert sampling.sampling_frame([("bbh", "copy", task)], [])[1] == {"bbh": {}}


def test_library_holds_are_frozen_before_sampling(rows, tmp_path, monkeypatch, capsys):
    import _publisher_bigcodebench as library

    rows.extend(("bigcodebench", str(i), prompt(f"library{i}")) for i in range(3))
    keep = audit.publisher_digest("bigcodebench", "0")
    previous = audit.publisher_digest("bbh", "2")
    other = audit.publisher_digest("bigcodebench", "2")
    existing = tmp_path / "earlier"
    existing.write_bytes(encode([previous, other]))
    new = tmp_path / "combined"
    monkeypatch.setattr(library, "candidates", lambda path: {keep: "0"})
    args = ["--bigcodebench-holds", new, "--withhold", existing]
    report = invoke(capsys, *args)
    assert report["bigcodebench_additional_holds"] == 1 and "frame_sha256" not in report
    assert report["holds_sha256"] == sha256(new.read_bytes())
    assert json.loads(new.read_bytes()) == sorted([previous, other, audit.publisher_digest("bigcodebench", "1")])
    assert invoke(capsys, "--withhold", new)["available"]["bigcodebench"] == 1
    invoke(capsys, *args, ok=False)
    assert report["holds_sha256"] == sha256(new.read_bytes())


def test_library_screen_never_reads_tests_or_references(monkeypatch, tmp_path):
    import _publisher_bigcodebench as library

    def read(path, columns):
        assert columns == ["libs"]
        rows = [dict(task_id=str(i), complete_prompt="Write a function", libs="['unsupported']") for i in range(1140)]
        rows[0].update(libs="['collections.abc', 'numpy']")
        rows[1].update(libs="['collections', 'unsupported']")
        rows[2].update(libs="['math']", complete_prompt="Use a network server")
        rows[3].update(libs="[]")
        return rows

    monkeypatch.setattr(library, "_read", read)
    assert library.candidates(tmp_path) == {audit.publisher_digest("bigcodebench", "0"): "0"}
