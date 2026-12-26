"""Control the reference-only TestEval stage without importing any submitted code."""

from __future__ import annotations

import json

import collect_testeval_submission as collector
import observe_testeval_reference as observer
import pytest
from grade_testeval_submission import sha256

CALL = '<property name="testeval.call" value="passed"/>'
SEEN = '<property name="testeval.reference" value="observed"/>'
SOURCE = "class Solution:\n    def lookup(self): return 1\n"


def junit(properties=CALL + SEEN):
    return (
        '<testsuite tests="1" failures="0" errors="0" skipped="0">'
        '<testcase classname="test_subject_01" name="test_private">'
        f"<properties>{properties}</properties>"
        "<system-out>private output</system-out></testcase></testsuite>"
    ).encode()


@pytest.fixture
def setup(tmp_path, monkeypatch):
    tests = tmp_path / "reply.json"
    tests.write_bytes(json.dumps(["def test_private():\r\n    assert Solution().lookup() == 1\r\n"]).encode())
    runtime = tmp_path / "runtime.json"
    runtime.write_bytes(b'{"image_reference":"local"}')
    assets = tmp_path / "assets"
    assets.mkdir()
    raw = json.dumps(dict(task_num=4, func_name="lookup", code=SOURCE)).encode()
    (assets / "selected.jsonl").write_bytes(raw)
    profile = {
        "selection_sha256": "1" * 64,
        "publisher_inputs": {"selected.jsonl": sha256(raw)},
        "image_reference": "local",
        "python_environment": {},
    }
    selection = {"partition": "public_development", "selected": [{"task_num": 4}]}
    monkeypatch.setattr(collector, "ROOT", tmp_path)
    monkeypatch.setattr(observer, "load_profile", lambda **kw: (b"profile", profile, selection))
    monkeypatch.setattr(collector, "validate_environment", lambda spec, wheel: spec)
    monkeypatch.setattr(collector, "environment_packet", lambda *_: {})
    monkeypatch.setattr(observer, "DockerClient", lambda *_: object())

    def stage(client, output, name, payload, dependencies, environment):
        assert name == "reference"
        assert set(payload) == {"stage/under_test.py", "stage/test_subject_01.py", "stage/_testeval_outcomes.py"}
        assert payload["stage/under_test.py"] == SOURCE.encode()
        assert (
            payload["stage/test_subject_01.py"]
            == ("from under_test import Solution\n\n" + json.loads(tests.read_bytes())[0]).encode()
        )
        assert payload["stage/_testeval_outcomes.py"] == observer.plugin("lookup")
        assert set(dependencies) == {"task.json"}
        return "completed", 0, junit()

    monkeypatch.setattr(observer, "run_stage", stage)
    return dict(
        task_id=4,
        tests=tests,
        tests_sha256=sha256(tests.read_bytes()),
        assets=assets,
        runtime=runtime,
        output=tmp_path / ".venv" / "run",
    )


def replay_args(setup, result):
    return {k: v for k, v in setup.items() if k not in {"runtime", "tests"}} | {"digest": result["capture_sha256"]}


def test_only_public_reference_and_bounded_feedback(setup, monkeypatch):
    result = observer.observe(**setup)
    assert result["feedback"] == {"status": "passed", "calls": {"observed": 1, "unobserved": 0, "unknown": 0}}
    assert "private" not in json.dumps(result)
    monkeypatch.setattr(observer, "DockerClient", lambda *_: pytest.fail("Unexpected container"))
    assert observer.replay(**replay_args(setup, result)) == result
    with pytest.raises(ValueError):
        observer.observe(**setup)


@pytest.mark.parametrize(
    "change", ["digest", "projection", "submission", "method", "reference", "task", "junit", "schema", "profile"]
)
def test_replay_rejects_mismatched_inputs(setup, change):
    result = observer.observe(**setup)
    args = replay_args(setup, result)
    path = setup["output"] / "capture.json"
    capture = json.loads(path.read_bytes())
    if change == "digest":
        args["digest"] = "a" * 64
    elif change == "projection":
        (setup["assets"] / "selected.jsonl").write_bytes(b"changed")
    elif change == "submission":
        args["tests_sha256"] = "f" * 64
    elif change == "junit":
        (setup["output"] / "reference.xml").write_bytes(junit(CALL))
    else:
        key = {
            "schema": "schema_version",
            "method": "observer_sha256",
            "reference": "reference_sha256",
            "task": "task_id",
            "profile": "profile_sha256",
        }[change]
        capture[key] = True if change == "schema" else 4.0 if change == "task" else "0" * 64
        path.write_bytes(json.dumps(capture).encode())
        args["digest"] = sha256(path.read_bytes())
    with pytest.raises(ValueError):
        observer.replay(**args)


@pytest.mark.parametrize("marker", [CALL, CALL + SEEN + SEEN, CALL + SEEN.replace("observed", "bad")])
def test_invalid_observation_never_counts_as_a_call(setup, monkeypatch, marker):
    monkeypatch.setattr(observer, "run_stage", lambda *_: ("completed", 0, junit(marker)))
    with pytest.raises(ValueError, match="Inconsistent"):
        observer.observe(**setup)


@pytest.mark.parametrize("bad", ["multiple", "digest", "task", "nested"])
def test_invalid_stage_never_launches(setup, monkeypatch, bad):
    monkeypatch.setattr(observer, "DockerClient", lambda *_: pytest.fail("Unexpected launch"))
    if bad == "multiple":
        setup["tests"].write_bytes(b'["a","b"]')
        setup["tests_sha256"] = sha256(setup["tests"].read_bytes())
    elif bad == "digest":
        setup["tests_sha256"] = "b" * 64
    elif bad == "task":
        setup["task_id"] = 6
    else:
        setup["assets"] = setup["output"].parent
    with pytest.raises(ValueError):
        observer.observe(**setup)
    assert not setup["output"].exists()


@pytest.mark.parametrize(
    ("stage", "expected"),
    [
        (("timed_out", None, b""), "timed_out"),
        (("completed", 2, b""), "pytest_incomplete"),
        (("completed", 0, b"<private>"), "report_invalid"),
        (("completed", 0, junit(SEEN)), "report_invalid"),
    ],
)
def test_no_measurement_is_distinct_from_no_call(setup, monkeypatch, stage, expected):
    monkeypatch.setattr(observer, "run_stage", lambda *_: stage)
    result = observer.observe(**setup)
    assert result["feedback"] == {"status": expected, "calls": None}


def test_cli_round_trip_and_redacted_error(setup, capsys):
    common = [
        s for k, v in setup.items() if k not in ("runtime", "tests") for s in ("--" + k.replace("_", "-"), str(v))
    ]
    assert observer.main([*common, "--tests", str(setup["tests"]), "--runtime", str(setup["runtime"])]) == 0
    first = capsys.readouterr().out
    assert observer.main([*common, "--check", json.loads(first)["capture_sha256"]]) == 0
    assert first == capsys.readouterr().out
    assert observer.main([*common, "--check", "private"]) == 1
    assert "private" not in capsys.readouterr().out


@pytest.mark.parametrize("status", ["passed", "test_failed", "pytest_case_error", "pytest_case_skipped"])
def test_prompt_discloses_only_allowed_status_and_counts(status):
    prompt = observer.revision_prompt(
        {
            "status": status,
            "calls": {"observed": 2, "unobserved": 1, "unknown": 0},
            "private": "details",
        }
    )
    assert status in prompt and "2 case(s)" in prompt and "1 case(s)" in prompt
    assert "private" not in prompt and "details" not in prompt


@pytest.mark.parametrize(
    "feedback",
    [
        {"status": "timed_out", "calls": None},
        {"status": "report_invalid", "calls": None},
        {"status": "passed", "calls": None},
        {"status": "passed", "calls": {"observed": True, "unknown": 0, "unobserved": 0}},
        {"status": "passed", "calls": {"observed": 1, "unknown": 0, "unobserved": "private text"}},
        {"status": "passed", "calls": {"observed": 1, "unknown": 0, "unobserved": 0, "extra": 42}},
        {"status": "test_failed", "calls": {"observed": 0, "unknown": 0, "unobserved": 0}},
        {"status": "pytest_incomplete", "calls": {"observed": 1}},
    ],
)
def test_unusable_feedback_cannot_be_forwarded(feedback):
    with pytest.raises(ValueError):
        observer.revision_prompt(feedback)


def test_incomplete_execution_distinguishes_missing_counts():
    text = observer.revision_prompt({"status": "pytest_incomplete", "calls": None})
    assert "unavailable" in text
    assert "0 case(s)" not in text
