"""Isolation, patch continuity and outcome controls for the retrospective Muse review."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import muse_review as review
import pytest
from _muse_examples import Check, Example
from _muse_pair import encode, sha256

BUG = Example("case", "wanted output", "observed error")
NEAR = Example("other case", "expected value")
CHECK = Check("rule", (BUG, NEAR))


def observation(output: str, status: int = 0, neighbor: str = NEAR.expected) -> bytes:
    return (
        f"{sha256(BUG.source.encode())} {sha256(output.encode())} {status}\n"
        f"{sha256(NEAR.source.encode())} {sha256(neighbor.encode())} 0\n"
    ).encode()


@pytest.mark.parametrize(
    ("output", "status", "label"),
    [
        ("observed error", 0, "same reported failure"),
        ("wanted output", 0, "matched expected output"),
        ("private content", 0, "different unexpected output"),
        ("wanted output", 64, "execution incomplete"),
        ("observed error", 124, "execution incomplete"),
    ],
)
def test_review_only_sees_normalized_labels(output: str, status: int, label: str) -> None:
    text = review.behavior(CHECK, observation("observed error"), observation(output, status))
    assert text.splitlines()[1:] == [f"Reported example 1 | {label}", "Neighboring case | matched expected output"]
    assert output not in text and sha256(output.encode()) not in text


@pytest.mark.parametrize(
    "original",
    [
        observation("wrong"),
        observation("wanted output"),
        observation("observed error", 64),
        observation("observed error", neighbor="new error"),
    ],
)
def test_baseline_requires_expected_failure_and_working_neighbor(original: bytes) -> None:
    with pytest.raises(ValueError, match="baseline"):
        review.behavior(CHECK, original, observation("wanted output"))


def test_new_regression_survives_target_success() -> None:
    text = review.behavior(CHECK, observation("observed error"), observation("wanted output", neighbor="broken"))
    assert text.endswith("Neighboring case | different unexpected output")


def test_only_append_observation_at_final_instruction() -> None:
    text = review.REVIEW + "data from draft\n" + review.REVIEW
    base = {"messages": [{"role": "user", "content": text}], "stream": False}
    after = json.loads(review.insert(encode(base), "observed"))
    assert after == {
        **base,
        "messages": [{"role": "user", "content": review.REVIEW + "data from draft\nobserved\n\n" + review.REVIEW}],
    }
    for role, content in [("assistant", text), ("user", "wrong suffix")]:
        with pytest.raises(ValueError):
            review.insert(encode({"messages": [{"role": role, "content": content}]}), "observed")


@pytest.mark.parametrize("order", [("collection", "default"), ("default", "collection")])
def test_pair_uses_one_common_prefix_and_no_cross_condition_reply(order: tuple[str, str]) -> None:
    case = review.Case(
        review.Repair("ExampleFormatter", {"src/ExampleFormatter.php": "class ExampleFormatter {}\n"}, {}, {}),
        (b"read", b"draft"),
        order,
        b"request",
    )
    trial, answers = review.paired(case, [b"KEEP", b"new edit"])
    assert answers == [b"read", b"draft", b"KEEP", b"read", b"draft", b"new edit"]
    assert [s["condition"] for s in trial.plan["schedule"]] == [order[0]] * 3 + [order[1]] * 3
    for i, expected in enumerate([b"draft", b"new edit"]):
        final, _, _ = case.task.submission(order[i], answers[3 * i : 3 * i + 3])
        assert final == expected


def test_refuse_another_plan_without_writing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(review, "build", lambda _: ({}, [], {}, {}))
    run = tmp_path / "new"
    with pytest.raises(ValueError, match="Unreviewed"):
        review.execute(argparse.Namespace(operation="freeze", run=run, expect_plan="other"))
    assert not run.exists()


def test_do_not_capture_an_incomplete_pair() -> None:
    case = review.Case(review.Repair("issue", {}, {}, {}), (b"read", b"draft"), ("default", "collection"), b"request")
    with pytest.raises(ValueError, match="Incomplete"):
        review.collect(argparse.Namespace(), {"task": case}, {}, [b"KEEP"])


def test_refuse_modified_inventory_without_opening_private_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(review, "DIRECTORY", tmp_path)
    (tmp_path / "inputs.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="inventory"):
        review.build(argparse.Namespace())


def read(path: Path) -> dict[str, Any]:
    return dict(json.loads(path.read_bytes()))


def test_inputs_are_all_and_only_the_original_unguided_prefixes() -> None:
    sources = read(review.DIRECTORY / "inputs.json")
    assert sha256(encode(sources)) == review.INPUTS
    root = Path(__file__).resolve().parents[1] / "artifacts/research/2026-12-27"
    study = read(root / "draft-feedback/plan.json")
    examples = read(root / "issue-reproduction/observations.json")
    expected = [row for row in study["attempts"] if row["condition"] == "default"]
    assert len(expected) == 4 and list(sources) == [row["task"] for row in expected]
    for i, row in enumerate(expected):
        key = row["task"]
        source = sources[key]
        assert source["first"] == study["attempts"][2 * i]["condition"]
        assert source["draft"] == row["draft"] and source["base_review_sha256"] == row["base_review_sha256"]
        assert set(source["files"]) == {
            "navigation",
            "draft",
            "project_unchanged",
            "project_edited",
            "public_unchanged",
            "public_edited",
        }
        for label, slot in [("unchanged", "unchanged"), ("edited", "default_draft")]:
            assert source["files"]["public_" + label] == examples[key]["slots"][slot]["log_sha256"]
