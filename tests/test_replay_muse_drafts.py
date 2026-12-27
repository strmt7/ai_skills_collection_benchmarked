"""Independent draft, comparison, sequencing and publication controls."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import _muse_draft_feedback as feedback
import _muse_installed as editor
import muse_installed as study
import pytest
import replay_muse_drafts as replay
from _muse_pair import encode, sha256
from _swebench_editor import render

NAME = "src/Run.php"
FILES = {NAME: "call();\n", feedback.SENTINEL: "stable();\n"}
SHOWN = {NAME: [FILES[NAME]]}
EDIT = b"src/Run.php\n<<<<<<< SEARCH\ncall();\n=======\napply();\n>>>>>>> REPLACE\n"
OTHER = EDIT.replace(b"apply();", b"alternative();")
FIRST = "a" * 64
SECOND = "b" * 64
PASS = ["observed", 0, 1, {FIRST: "pass"}]
FAIL = ["observed", 1, 1, {FIRST: "failure"}]
BASE_REVIEW = encode({"messages": [{"role": "user", "content": editor.REVIEW}]})


def transcript(target: object = PASS, control: object = PASS, version: str = "10.5.63") -> bytes:
    return (
        f"PHPUnit {version} by Sebastian Bergmann and contributors.\n{json.dumps(control)}\n{json.dumps(target)}\n"
    ).encode()


def draft() -> feedback.Draft:
    result, status = feedback.prepare(EDIT, FILES, SHOWN)
    assert result is not None and status == "applicable"
    return result


def test_bind_both_exact_edit_and_resulting_bytes() -> None:
    candidate = draft()
    patch, changed = render(EDIT, FILES, SHOWN)
    assert candidate.matches(patch, changed)
    assert not candidate.matches(patch + b"\n", changed)
    assert not candidate.matches(patch, {NAME: b"apply();\r\n"})
    assert not candidate.matches(patch, {**changed, "src/Extra.php": b""})
    assert b"tests/RunTest.php" in candidate.runner and b"tests/Console/Command/FixCommandTest.php" in candidate.runner
    assert b"apply();" not in candidate.runner and b"apply();" not in encode(candidate.record())
    assert sha256(changed[NAME]).encode() in candidate.runner
    assert sha256(FILES[feedback.SENTINEL].encode()).encode() in candidate.runner


def test_no_expansion_or_substitution_outside_target_budget() -> None:
    assert feedback.prepare(EDIT, FILES, {}) == (None, "editor_rejected")
    assert feedback.prepare(EDIT, {NAME: FILES[NAME]}, SHOWN) == (None, "unsupported_targets")
    assert feedback.prepare(b"a" * 65537, FILES, SHOWN) == (None, "oversize")
    files = {path: "call();\n" for path in (NAME, "src/B.php", "src/C.php")}
    shown = {path: [text] for path, text in files.items()}
    parts = [EDIT.replace(NAME.encode(), path.encode()) for path in files]
    both, _ = feedback.prepare(b"".join(parts[:2]), files, shown)
    assert both and both.sources == ("src/B.php", NAME)
    assert feedback.SENTINEL.encode() not in both.runner
    assert feedback.prepare(b"".join(parts), files, shown) == (None, "unsupported_targets")


@pytest.mark.parametrize(
    ("before", "after", "result"),
    [
        (PASS, PASS, "passed"),
        (PASS, FAIL, "assertion_failed"),
        (PASS, ["missing"], "missing"),
        (["missing"], ["missing"], "missing"),
        (PASS, ["incomplete", 124], "incomplete"),
        (["incomplete", 1], PASS, "incomplete"),
        (FAIL, PASS, "baseline_not_clean"),
        (FAIL, FAIL, "baseline_not_clean"),
        (PASS, ["observed", 1, 1, {SECOND: "failure"}], "inventory_changed"),
        (PASS, ["observed", 0, 1, {FIRST: "skipped"}], "inconclusive"),
        (PASS, ["observed", 0, 1, {FIRST: "warning"}], "inconclusive"),
        (PASS, ["observed", 2, 1, {FIRST: "error"}], "test_error"),
        (PASS, ["observed", 0, 1, {FIRST: "error"}], "inconclusive"),
        (PASS, ["observed", 1, 1, {FIRST: "pass"}], "inconclusive"),
        (PASS, ["observed", 0, 1, {FIRST: "failure"}], "inconclusive"),
    ],
)
def test_incomplete_or_different_tests_never_count_as_passing(before: object, after: object, result: str) -> None:
    record = feedback.observation(draft(), transcript(before), transcript(after))
    assert record["states"] == ["passed", result]
    assert record["all_passed"] is (result == "passed")
    assert FIRST not in record["review"] and SECOND not in record["review"]
    assert "PHPUnit" not in record["review"] and "call();" not in record["review"]
    if result == "test_error":
        assert "errors 1" in record["review"]
    if result == "assertion_failed":
        assert "assertion failures 1" in record["review"] and NAME in record["review"]


def test_separate_control_does_not_certify_an_edit() -> None:
    result = feedback.observation(draft(), transcript(), transcript(control=FAIL))
    assert not result["all_passed"] and result["states"] == ["assertion_failed", "passed"]
    assert "Unchanged control | previously passing tests 1 | assertion failures 1" in result["review"]
    with pytest.raises(ValueError, match="runner"):
        feedback.observation(draft(), transcript(), transcript(version="9.6.34"))
    for data in (transcript() + b"untrusted\n", transcript(["observed", 1, 1, {FIRST: "injected message"}]), b""):
        with pytest.raises(ValueError):
            feedback.observation(draft(), transcript(), data)


@pytest.mark.parametrize("arm", ["default", "collection"])
@pytest.mark.parametrize("response", [b"KEEP", EDIT, OTHER, b"invalid"])
def test_review_does_not_select_tests_or_transfer_results(arm: str, response: bytes) -> None:
    trial = study.Study({"task": "issue"}, editor.Repair("change call", FILES, {}, {}))
    item = replay.attempt(trial, arm, [b"FIND call", EDIT, response])
    assert item.draft == draft()
    assert item.same_patch is (response in (EDIT, b"KEEP"))
    assert (item.final_patch_sha256 is None) is (response == b"invalid")
    revised = replay.attempt(trial, arm, [b"FIND call", b"invalid", EDIT])
    assert revised.draft is None and not revised.same_patch and revised.final_patch_sha256 == sha256(draft().patch)


def test_all_arms_execute_before_interpreting_any_observations(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    attempts = [
        replay.Attempt("first", "default", draft(), "applicable", None, False, BASE_REVIEW),
        replay.Attempt("first", "collection", None, "editor_rejected", None, False, BASE_REVIEW),
        replay.Attempt("second", "collection", draft(), "applicable", None, False, BASE_REVIEW),
    ]

    def environment(folder: Path, runtime: Path, case: dict[str, Any]) -> Any:
        assert folder.parent.name == case["inputs"]["base_commit"] == runtime.parent.name
        folder.mkdir(parents=True)
        return lambda label: folder / label

    def execute(client: Path, base: str, script: bytes, patch: bytes) -> dict[str, Path]:
        assert script == draft().runner and patch == draft().patch
        calls.append((base, client.parent.name))
        client.write_bytes(b"bad log" if base == "first" else transcript())
        return {"unchanged": client, "reference": client}

    monkeypatch.setattr(replay.study.repair, "environment", environment)
    monkeypatch.setattr(replay, "controls", execute)
    cases = {task: {"inputs": {"base_commit": task}} for task in ("first", "second")}
    with pytest.raises(ValueError, match="runner report"):
        replay.run_tests(attempts, cases, tmp_path, tmp_path / "out")
    assert calls == [("first", "default"), ("second", "collection")]


def test_changed_plan_refused_before_first_execution(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    attempts = [replay.Attempt("issue", "default", draft(), "applicable", None, False, BASE_REVIEW)]
    monkeypatch.setattr(replay, "reconstruct", lambda _: (attempts, {}))
    args = argparse.Namespace(operation="plan")
    approved = replay.execute(args)
    assert approved["plan_sha256"] == sha256(encode(approved["plan"]))
    args.operation, args.expect_plan, args.output = "run", approved["plan_sha256"], tmp_path / "unused"
    attempts.append(replay.Attempt("issue", "collection", None, "editor_rejected", None, False, BASE_REVIEW))
    with pytest.raises(ValueError, match="Unreviewed"):
        replay.execute(args)
    assert not args.output.exists()


@pytest.mark.parametrize("arm", ["default", "collection"])
def test_review_changes_only_the_feedback_for_its_own_draft(arm: str) -> None:
    guide = editor.Guide("helper", "optional description", "wrapper", "unique guide content")
    task = editor.Repair("change call", FILES, {guide.name: guide}, {"model": "fixture"})
    history = [b"GUIDE helper\nFIND call", EDIT]
    base = task.request(arm, history)
    for result in (PASS, FAIL, ["incomplete", 124], ["missing"]):
        raw, report = feedback.review_request(base, draft(), transcript(), transcript(result))
        message = json.loads(raw)["messages"][0]["content"]
        assert message.endswith(report["review"] + "\n\n" + editor.REVIEW)
        assert message.replace(report["review"] + "\n\n", "") == json.loads(base)["messages"][0]["content"]
        assert (guide.body in message) is (arm == "collection")
        assert "PHPUnit" not in message and FIRST not in message
        assert task.request(arm, history) == base
    with pytest.raises(ValueError, match="review request"):
        feedback.review_request(task.request(arm, history[:1]), draft(), transcript(), transcript())


def test_rejected_drafts_do_not_run_or_receive_another_attempts_results(tmp_path: Path) -> None:
    rejected = replay.Attempt("issue", "default", None, "editor_rejected", None, False, BASE_REVIEW)
    assert replay.run_tests([rejected], {}, tmp_path, tmp_path) == [
        {"attempt_sha256": sha256(encode(rejected.record())), "review_sha256": sha256(BASE_REVIEW), "tests": None}
    ]
    assert not list(tmp_path.iterdir())


def test_public_records_link_every_attempt_to_the_frozen_study() -> None:
    root = study.publisher.ROOT / "artifacts/research/2026-12-27"
    folder = root / "draft-feedback"
    plan = json.loads((folder / "plan.json").read_bytes())
    rows = json.loads((folder / "observations.json").read_bytes())
    original = json.loads((root / "muse-installed/observations.json").read_bytes())["issues"]
    assert sha256(encode(plan)) == "9d8c0919dbd52d485763d4f2e8d77f51d9620af8848f9fb3f22f09618c1027ea"
    assert sha256(encode(rows)) == "83107d500dacdd5745074836ffa4771fcfc7f2325430ce338c87db61ea0e83ab"
    assert plan["records_sha256"] == sha256(encode({k: r["records_sha256"] for k, r in original.items()}))
    assert plan["protocol_sha256"] == replay.PLANS
    expected = []
    for key, entry in original.items():
        first = entry["first"]
        expected.extend([(key, first), (key, "default" if first == "collection" else "collection")])
    actual = [(item["task"], item["condition"]) for item in plan["attempts"]]
    assert actual == expected
    outcomes = []
    for item, row in zip(plan["attempts"], rows, strict=True):
        prior = original[item["task"]]["results"][item["condition"]]
        assert item["final_patch_sha256"] == prior.get("patch_sha256")
        assert sha256(encode(item)) == row["attempt_sha256"]
        assert bool(item["draft"]) is prior["draft"]["applicable"]
        assert item["same_patch"] is bool(item["draft"] and item["draft"]["patch_sha256"] == prior.get("patch_sha256"))
        tests = row["tests"]
        if item["draft"] is None:
            assert tests is None and item["status"] == "editor_rejected"
            assert row["review_sha256"] == item["base_review_sha256"]
            outcomes.append("rejected")
            continue
        assert item["status"] == "applicable" and row["review_sha256"] != item["base_review_sha256"]
        before, after = tests["original"], tests["edited"]
        assert before["version"] == after["version"]
        assert before["files"][0] == after["files"][0]
        for left, right in zip(before["files"], after["files"], strict=True):
            assert left["identities_sha256"] == right["identities_sha256"]
            assert left["counts"] == {"pass": left["tests"]}
            assert left["tests"] == right["tests"] == sum(right["counts"].values()) > 0
        assert tests["states"] == [
            feedback.compare_file(a, b) for a, b in zip(before["files"], after["files"], strict=True)
        ]
        assert tests["all_passed"] is (before == after)
        assert len(tests["review"]) < 512 and tests["review"].count("\n") == 2
        outcomes.append(tests["states"][1])
    assert outcomes.count("rejected") == 2
    assert outcomes.count("passed") == 3
    assert outcomes.count("assertion_failed") == 2
    assert outcomes.count("test_error") == 1
    assert sum(item["same_patch"] for item in plan["attempts"]) == 2


def test_native_missing_and_interrupted_controls_are_incomplete() -> None:
    root = study.publisher.ROOT / "artifacts/research/2026-12-27"
    controls = json.loads((root / "draft-feedback/controls.json").read_bytes())
    original = json.loads((root / "ordinary-tests/observations.json").read_bytes())
    neutral = original["targeted"][controls["task"]]["neutral"]
    assert neutral["edit_sha256"] == controls["patch_sha256"]
    normal, timed = controls["cases"]["normal"], controls["cases"]["deadline"]
    assert neutral["runner_sha256"] == normal["runner_sha256"] != timed["runner_sha256"]
    assert neutral["unchanged"] == normal["original"] == normal["edited"]
    assert timed["original"] == timed["edited"]
    assert timed["original"]["files"] == [{"state": "missing"}, {"state": "incomplete", "exit": 124}]
    for record in (normal, timed):
        files = record["original"]["files"]
        assert record["states"] == [feedback.compare_file(row, row) for row in files]
        assert record["states"][0] == "missing"
        assert not feedback.ordinary.clean(record["original"])
