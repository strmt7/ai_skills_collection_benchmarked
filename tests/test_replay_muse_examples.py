"""Independent checks for public reproductions, rejected edits and retained replay evidence."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import _muse_examples as ex
import pytest
import replay_muse_examples as replay
from _muse_pair import encode, sha256

BUG = ex.Example("start", "desired", "known bug")
NEAR = ex.Example("control", "stable")
CHECK = ex.Check("one_rule", (BUG, NEAR))
ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "artifacts/research/2026-12-27"


def line(sample: ex.Example, actual: str, status: int = 0) -> bytes:
    return f"{sha256(sample.source.encode())} {sha256(actual.encode())} {status}\n".encode()


GOOD = line(BUG, BUG.expected) + line(NEAR, NEAR.expected)
BAD = line(BUG, "known bug") + line(NEAR, NEAR.expected)


@pytest.mark.parametrize(
    ("output", "status", "outcome"),
    [
        ("known bug", 0, "reported"),
        ("desired", 0, "expected"),
        ("new", 0, "other"),
        ("desired", 1, "incomplete"),
        ("known bug", 124, "incomplete"),
        ("new", 255, "incomplete"),
    ],
)
def test_outcome_requires_completed_invocation(output: str, status: int, outcome: str) -> None:
    raw = line(BUG, output, status) + line(NEAR, "other")
    assert [row["outcome"] for row in ex.inspect(raw, CHECK)] == [outcome, "other"]


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        GOOD + b"extra\n",
        BAD.splitlines()[0],
        BAD[::-1],
        line(NEAR, "x") * 2,
        line(NEAR, "x") + line(BUG, "y"),
        GOOD.replace(b" 0\n", b" 256\n"),
        GOOD.replace(b" 0\n", b" 00\n"),
        GOOD.replace(b" 0\n", b" -1\n"),
        GOOD.replace(b" 0\n", b" 0 \n"),
        GOOD[1:],
    ],
)
def test_reject_incomplete_or_reassigned_log(raw: bytes) -> None:
    with pytest.raises(ValueError):
        ex.inspect(raw, CHECK)


def test_separate_expected_strings_and_input_data() -> None:
    snippet = "$(example) 'quoted'\n"
    check = ex.Check("one_rule", (ex.Example(snippet, "desired", "known bug"), NEAR))
    raw = ex.script(check)
    assert snippet.encode() not in raw and b"known bug" not in raw and b"desired" not in raw
    assert sha256(snippet.encode()).encode() in raw
    assert b"--rules=one_rule" in raw and b"--using-cache=no" in raw
    for invalid in (
        ex.Check("not valid", check.examples),
        ex.Check("rule", (BUG,)),
        ex.Check("rule", (ex.Example("", "x"), NEAR)),
        ex.Check("rule", (ex.Example("a", "x", "x"), NEAR)),
        ex.Check("rule", (ex.Example("z" * 4097, "x"), NEAR)),
    ):
        with pytest.raises(ValueError):
            ex.script(invalid)


def test_project_diff_preserves_source_and_qualified_spelling() -> None:
    diff = "binary_operator_spaces issue\r\n```diff\r\n-before\r\n+after\r\n```"
    bug, neighbor = ex.project(diff).examples
    assert bug.source == bug.expected == "<?php\nbefore\n"
    assert bug.reported == "<?php\nafter\n"
    assert neighbor.reported is None and neighbor.source != neighbor.expected
    with pytest.raises(ValueError):
        ex.project("unexpected issue")
    with pytest.raises(ValueError):
        ex.project("simple_to_complex_string_variable\n```\nx\n```")
    with pytest.raises(ValueError):
        ex.project("PhpUnitAttributesFixer\n```\n-old\n```\n```\n-other\n```")


@pytest.mark.parametrize(
    ("before", "after", "qualified"),
    [
        (BAD, GOOD, True),
        (GOOD, GOOD, False),
        (BAD, BAD, False),
        (line(BUG, "unrelated") + line(NEAR, "stable"), GOOD, False),
        (BAD, line(BUG, "desired") + line(NEAR, "wrong"), False),
        (BAD.replace(b" 0\n", b" 124\n"), GOOD, False),
    ],
)
def test_controls_and_missing_edits(tmp_path: Path, before: bytes, after: bytes, qualified: bool) -> None:
    slots = {"unchanged": b"", "reference": b"fix", "draft": None, "final": b"change"}
    logs = {}
    for label, raw in (("unchanged", before), ("reference", after), ("final", GOOD)):
        logs[label] = tmp_path / label
        logs[label].write_bytes(raw)
    observed = replay.observe(CHECK, slots, logs)
    assert observed["controls_qualified"] is qualified
    assert observed["slots"]["draft"] is None
    assert observed["slots"]["final"]["log_sha256"] == sha256(GOOD)
    with pytest.raises(ValueError):
        replay.observe(CHECK, slots, {**logs, "draft": logs["final"]})
    del logs["final"]
    with pytest.raises(ValueError):
        replay.observe(CHECK, slots, logs)


def test_reject_unreviewed_plan_before_output(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(replay, "prepare", lambda _: ({}, {}, {}, {}))
    output = tmp_path / "private"
    with pytest.raises(ValueError, match="Unreviewed"):
        replay.execute(argparse.Namespace(operation="run", expect_plan="bad", output=output))
    assert not output.exists()


def test_no_private_path_in_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    flags = ("sessions", "archives", "model-file", "package", "installed", "parquet", "submissions")
    argv = [arg for flag in flags for arg in ("--" + flag, str(tmp_path / "private"))]
    assert replay.main([*argv, "--json", "plan"]) == 1
    assert capsys.readouterr() == ('{"ok":false}\n', "")


def read(path: Path) -> dict[str, Any]:
    return dict(json.loads(path.read_bytes()))


def test_published_observations_reconstruct_every_log() -> None:
    folder = STUDY / "issue-reproduction"
    previous = read(STUDY / "draft-feedback/plan.json")
    plan = read(folder / "plan.json")
    observed = read(folder / "observations.json")
    assert sha256(encode(previous)) == replay.COHORT == plan["draft_plan_sha256"]
    assert sha256(encode(plan["design"])) == replay.DESIGN
    keys = {item["task"] for item in previous["attempts"]}
    assert len(keys) == 4 and keys == observed.keys() == plan["tasks"].keys() == plan["design"].keys()
    count = 0
    for key in keys:
        samples = plan["design"][key]["examples"]
        task = plan["tasks"][key]
        patches = task["patches"]
        slots = observed[key]["slots"]
        assert observed[key]["controls_qualified"] is True
        assert len(slots) == 6 and slots.keys() == patches.keys()
        assert patches["unchanged"] == sha256(b"") and len(patches["reference"]) == 64
        for item in previous["attempts"]:
            if item["task"] != key:
                continue
            arm = item["condition"]
            assert patches[arm + "_draft"] == (item["draft"] and item["draft"]["patch_sha256"])
            assert patches[arm + "_final"] == item["final_patch_sha256"]
            if item["same_patch"]:
                assert slots[arm + "_draft"] == slots[arm + "_final"]
        for label, row in slots.items():
            assert (row is None) == (patches[label] is None)
            if row is None:
                continue
            count += 1
            raw = b""
            for sample, result in zip(samples, row["results"], strict=True):
                status, output = result["exit"], result["output"]
                assert type(status) is int and 0 <= status <= 255
                assert len(output) == 64 and bytes.fromhex(output).hex() == output
                expected = "incomplete" if status else "other"
                if status == 0:
                    for meaning in ("expected", "reported"):
                        if sample[meaning] == output:
                            expected = meaning
                assert result["outcome"] == expected
                if label in ("unchanged", "reference"):
                    assert status == 0
                    assert output == (
                        sample["reported"] if label == "unchanged" and sample["reported"] else sample["expected"]
                    )
                raw += f"{sample['input']} {output} {status}\n".encode()
            assert sha256(raw) == row["log_sha256"]
    assert count == 19


def test_exact_finals_against_independent_evidence() -> None:
    folder = STUDY / "issue-reproduction"
    plan = read(folder / "plan.json")
    observations = read(folder / "observations.json")
    feedback = read(STUDY / "ordinary-tests/submissions.json")["observations"]
    original = read(STUDY / "muse-installed/observations.json")["issues"]
    paired = {}
    for entry in feedback:
        key, arm = entry["task"], entry["condition"]
        slot = arm + "_final"
        assert entry["patch_sha256"] == plan["tasks"][key]["patches"][slot]
        results = observations[key]["slots"][slot]["results"]
        matches = all(row["outcome"] == "expected" for row in results)
        resolved = original[key]["results"][arm]["native"]["resolved"]
        assert resolved is entry["publisher_resolved"]
        paired[(key.rsplit("-", 1)[1], arm)] = (entry["all_clean"], matches, resolved)
    assert len(feedback) == len(paired)
    assert paired == {
        ("7523", "default"): (True, False, False),
        ("7998", "collection"): (True, False, False),
        ("7998", "default"): (True, True, False),
        ("8064", "default"): (True, True, True),
        ("8075", "default"): (False, True, False),
    }


def test_private_final_requires_identity_and_exact_patch(tmp_path: Path) -> None:
    record = replay.drafts.Attempt("task", "default", None, "editor_rejected", sha256(b"edit"), False, b"")
    path = tmp_path / "task/default/prediction.jsonl"
    path.parent.mkdir(parents=True)
    for task, patch in (("elsewhere", "edit"), ("task", "edit\n")):
        path.write_bytes(encode({"instance_id": task, "model_patch": patch}))
        with pytest.raises(ValueError):
            replay.submission(tmp_path, record)
    path.write_bytes(encode({"instance_id": "task", "model_patch": "edit"}))
    assert replay.submission(tmp_path, record) == b"edit"
