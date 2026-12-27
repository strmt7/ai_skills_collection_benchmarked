"""Independent checks for unmodified project tests, not the publisher's hidden test patch."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import qualify_muse_feedback as feedback

VERSION = "PHPUnit 9.6.34 by Sebastian Bergmann and contributors."
LEFT = "a" * 64
RIGHT = "b" * 64


def log(first: object, second: object, *, version: str = VERSION) -> bytes:
    return f"{version}\n{json.dumps(first)}\n{json.dumps(second)}\n".encode()


def test_only_corresponding_tracked_test_paths() -> None:
    changes = {"src/Lib/Build.php": b"v1", "src/Apply.php": b"v2"}
    body = feedback.script(changes)
    assert b"tests/ApplyTest.php tests/Lib/BuildTest.php" in body
    assert b"--log-junit" in body and b"timeout" in body
    assert b"git ls-tree" in body and b"git hash-object" in body
    assert feedback.sha256(b"v2").encode() in body
    assert body == feedback.script(dict(reversed(list(changes.items()))))
    for bad_path in ("tests/Lib.php", "src/a b.php", "src/../other.php", "src/$var.php", "src/Name.php\n"):
        with pytest.raises(ValueError):
            feedback.script({"src/Apply.php": b"", bad_path: b""})
    with pytest.raises(ValueError):
        feedback.script({"src/Apply.php": b""})


@pytest.mark.parametrize("version", ["9.6.34", "10.5.63", "11.5.55"])
def test_swapped_states_change_identity_even_when_counts_match(version: str) -> None:
    first = ["observed", 1, 2, {LEFT: "failure", RIGHT: "pass"}]
    second = ["observed", 1, 2, {LEFT: "pass", RIGHT: "failure"}]
    out = feedback.inspect(log(first, second, version=VERSION.replace("9.6.34", version)))
    a, b = out["files"]
    assert out["version"] == version
    assert a["counts"] == b["counts"] == {"failure": 1, "pass": 1}
    assert a["cases_sha256"] != b["cases_sha256"]


def test_missing_or_interrupted_is_never_an_empty_pass() -> None:
    actual = feedback.inspect(log(["missing"], ["incomplete", 124]))
    assert actual["files"] == [{"state": "missing"}, {"state": "incomplete", "exit": 124}]


@pytest.mark.parametrize(
    "first",
    [
        ["observed", 0, 0, {}],
        ["observed", 0, 2, {LEFT: "pass"}],
        ["observed", True, 1, {LEFT: "pass"}],
        ["observed", 124, 1, {LEFT: "pass"}],
        ["observed", 0, 1, {"label": "pass"}],
        ["observed", 0, 1, {LEFT: "unknown"}],
        ["incomplete", -1],
        ["other"],
        {},
        None,
    ],
)
def test_malformed_native_records(first: object) -> None:
    with pytest.raises(ValueError):
        feedback.inspect(log(first, ["missing"]))


@pytest.mark.parametrize("change", ["exit", "skipped", "missing", "incomplete", "identity", "none"])
def test_only_two_clean_stable_suites_qualify(tmp_path: Path, change: str, monkeypatch: pytest.MonkeyPatch) -> None:
    plans, _, _ = feedback.study.cohort(feedback.PLANS)
    key = next(iter(plans["plans"]))
    source = {"src/A.php": "public function x() {}\n", "src/B.php": "public function y() {}\n"}
    paths = {label: tmp_path / label for label in ("unchanged", "reference")}
    clean = ["observed", 0, 1, {LEFT: "pass"}]
    alternative = {
        "exit": ["observed", 1, 1, {LEFT: "pass"}],
        "skipped": ["observed", 0, 1, {LEFT: "skipped"}],
        "identity": ["observed", 0, 1, {RIGHT: "pass"}],
        "missing": ["missing"],
        "incomplete": ["incomplete", 124],
        "none": clean,
    }[change]
    paths["unchanged"].write_bytes(log(clean, clean if change == "identity" else alternative))
    paths["reference"].write_bytes(log(clean, alternative))
    monkeypatch.setattr(feedback.repair, "project_issue", lambda *_: "x")
    monkeypatch.setattr(feedback.repair, "environment", lambda *_: lambda _: None)
    monkeypatch.setattr(feedback, "export_sources", lambda *_: None)
    monkeypatch.setattr(feedback, "sources", lambda *_: source)
    monkeypatch.setattr(feedback, "select", lambda *_: {k: [v] for k, v in source.items()})

    def controls(_: Any, base: str, script: bytes, patch: bytes) -> dict[str, Path]:
        assert b"tests/ATest.php" in script and b"tests/BTest.php" in script
        assert patch.count(b"diff --git") == 2 and b"tests/" not in patch
        return paths

    monkeypatch.setattr(feedback, "controls", controls)
    result = feedback.execute(
        feedback.build_parser().parse_args(
            ["--task", key, "--output", str(tmp_path), "--runtime", "unused", "--parquet", "unused"]
        )
    )
    assert result["all_clean"] == (change == "none")
    assert result["same"] == (change != "identity")


def test_public_control_changes_one_value_and_keeps_other_file() -> None:
    target = "src/Console/Report/FixReport/GitlabReporter.php"
    other = "src/Console/Command/FixCommand.php"
    source = {target: "function f() {\n    return 'gitlab';\n}\n", other: "unchanged\n"}
    diff, files = feedback.format_control(source)
    assert files[other] == source[other].encode()
    assert files[target] == b"function f() {\n    return 'incorrect-format';\n}\n"
    assert diff.count(b"diff --git") == 1 and other.encode() not in diff
    with pytest.raises(ValueError):
        feedback.format_control({**source, target: source[target] * 2})


@pytest.mark.parametrize("kind", ["changed", "error", "skipped", "other", "missing", "exit", "detected"])
def test_require_same_cases_and_one_assertion_failure(kind: str) -> None:
    clean = ["observed", 0, 1, {LEFT: "pass"}]
    failure = ["observed", 1, 1, {LEFT: "failure"}]
    actual = {
        "changed": ["observed", 1, 1, {RIGHT: "failure"}],
        "error": ["observed", 1, 1, {LEFT: "error"}],
        "skipped": ["observed", 1, 1, {LEFT: "skipped"}],
        "missing": ["missing"],
        "exit": ["observed", 0, 1, {LEFT: "failure"}],
    }.get(kind, failure)
    before = feedback.inspect(log(clean, clean))
    after = feedback.inspect(log(failure if kind == "other" else clean, actual))
    assert feedback.detected(before, after) == (kind == "detected")
    assert not feedback.detected(after, before)


def test_historical_replay_covers_every_submitted_patch_once() -> None:
    root = feedback.publisher.ROOT / "artifacts/research/2026-12-27"
    prior = (root / "muse-installed/observations.json").read_bytes()
    controls = json.loads((root / "ordinary-tests/observations.json").read_bytes())
    report = json.loads((root / "ordinary-tests/submissions.json").read_bytes())
    assert report["study_observations_sha256"] == feedback.sha256(prior)
    assert report["implementation_sha256"] == controls["implementation_sha256"]
    assert report["sentinel"] == "src/Console/Command/FixCommand.php"
    assignments = {
        (issue, arm): edit
        for issue, record in json.loads(prior)["issues"].items()
        for arm, edit in record["results"].items()
    }
    rejected = {key for key, edit in assignments.items() if not edit["submitted"]}
    assert len(rejected) == report["excluded_unapplied"]
    for row in report["observations"]:
        key = row["task"], row["condition"]
        edit = assignments.pop(key)
        assert edit["submitted"] and edit["patch_sha256"] == row["patch_sha256"]
        assert row["publisher_resolved"] is edit["native"]["resolved"]
        before, after = row["unchanged"], row["edited"]
        assert before["version"] == after["version"]
        assert len(before["files"]) == len(after["files"]) == 2
        sentinel = controls["targeted"][row["task"]]["format"]["unchanged"]["files"][0]
        assert before["files"][0] == after["files"][0] == sentinel
        for left, right in zip(before["files"], after["files"], strict=True):
            assert left["identities_sha256"] == right["identities_sha256"]
            assert left["tests"] == right["tests"] == sum(right["counts"].values()) > 0
            assert left["tests"] == sum(left["counts"].values())
        assert row["same"] is (before == after)
        assert row["all_clean"] is (row["same"] and feedback.clean(before))
    assert assignments.keys() == rejected
