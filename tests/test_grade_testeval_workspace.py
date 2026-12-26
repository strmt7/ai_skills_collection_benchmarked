"""Bind a stopped worker to a public observation and a sealed, reproducible private grade."""

from __future__ import annotations

import json

import collect_testeval_submission as collector
import grade_testeval_workspace as controller
import observe_testeval_reference as observer
import pytest
import testeval_workspace as worker
from grade_testeval_submission import sha256

BODY = "def test_read():\r\n    assert Solution().read() == '✓'".encode()
CODE = "class Solution:\n    def read(self): return '✓'\n"
CHANGED = b"class Solution:\n    def read(self): return 'changed'\n"


def capture(folder, target, evidence, python, policy):
    evidence.mkdir()
    target.mkdir()
    files = {}
    total_bytes = 0
    for entry in folder.iterdir():
        raw = entry.read_bytes()
        (target / entry.name).write_bytes(raw)
        files[entry.name] = {"sha256": sha256(raw), "bytes": len(raw)}
        total_bytes += len(raw)
    result = {
        "collection_version": 1,
        "status": "collected",
        "policy": policy,
        "files": files,
        "directories": [],
        "directory_count": 0,
        "excluded": [],
        "file_count": len(files),
        "total_bytes": total_bytes,
        "post_inventory_matches": True,
        "atomic_snapshot": False,
        "precondition": "All subject execution must be stopped before capture.",
    }
    (evidence / "stdout.native").write_bytes(json.dumps(result, sort_keys=True).encode())
    return result


def stage(client, output, name, payload, dependencies, environment, **kwargs):
    if name == "publisher":
        row = json.loads(payload["stage/predictions/subject.jsonl"])
        assert row["tests"] == [BODY.decode()]
        return (
            "completed",
            0,
            (
                b"Syntax Correctness: 1.0\nExecutable Correctness: 1.0\n"
                b"Average Line Coverage: 1.0, Average Branch Coverage: 0.5\n"
            ),
        )
    assert payload["stage/" + worker.MODULE] == collector.TEST_PREAMBLE + BODY
    if name == "pytest-private-variant":
        assert payload["stage/under_test.py"] == CHANGED
    else:
        assert payload["stage/under_test.py"] == CODE.encode()
    return (
        "completed",
        0,
        (
            b'<testsuite tests="1" failures="0" errors="0" skipped="0">'
            b'<testcase classname="test_subject_01" name="test_read"><properties>'
            b'<property name="testeval.call" value="passed"/>'
            b'<property name="testeval.reference" value="observed"/>'
            b"</properties></testcase></testsuite>"
        ),
    )


@pytest.fixture
def prepared(tmp_path, monkeypatch):
    root, assets, workspace = tmp_path / "repo", tmp_path / "assets", tmp_path / "worker"
    owned = root / ".venv"
    owned.mkdir(parents=True)
    assets.mkdir()
    evaluator = b"fixture"
    projection = json.dumps({"task_num": 4, "func_name": "read", "code": CODE}).encode()
    (assets / "selected-followup.jsonl").write_bytes(projection)
    (assets / "eval_overall.py").write_bytes(evaluator)
    publisher = {"commit": "a" * 40, "dataset_sha256": "b" * 64, "evaluator_sha256": sha256(evaluator)}
    profile = {
        "selection_sha256": collector.FOLLOWUP_SELECTION,
        "publisher_inputs": {"selected-followup.jsonl": sha256(projection), "eval_overall.py": sha256(evaluator)},
    }
    selection = {"partition": "public_development", "selected": [{"task_num": 4}], "publisher": publisher}

    def load(*, followup):
        assert followup is True
        return b"profile", profile, selection

    plan = owned / "original.json"
    plan.write_bytes(
        json.dumps(
            {
                "schema_version": 2,
                "task_id": 4,
                "baseline_manifest_sha256": "c" * 64,
                "programs": {"reference": sha256(CODE.encode()), "private-variant": sha256(CHANGED)},
                "publisher": {
                    "commit_sha": publisher["commit"],
                    "dataset_sha256": publisher["dataset_sha256"],
                    "evaluator_sha256": publisher["evaluator_sha256"],
                },
            }
        ).encode()
    )
    observations = owned / "observations.json"
    row = {"task_id": 4, "task_plan_sha256": sha256(plan.read_bytes())}
    observations.write_bytes(json.dumps({"observations": [row] * 3}).encode())
    monkeypatch.setattr(controller, "OBSERVATIONS", observations)
    monkeypatch.setattr(controller, "OBSERVATIONS_SHA256", sha256(observations.read_bytes()))
    monkeypatch.setattr(controller, "capture_owned", capture)
    for module in (collector, observer):
        monkeypatch.setattr(module, "ROOT", root)
        monkeypatch.setattr(module, "DockerClient", lambda *_: object())
        monkeypatch.setattr(module, "load_profile", load)
        monkeypatch.setattr(module, "stage_environment", lambda *_: ({}, {}))
        monkeypatch.setattr(module, "run_stage", stage)
    packet = owned / "packet"
    first = controller.start(plan, assets, workspace, packet)
    assert (workspace / worker.MODULE).read_bytes() == collector.TEST_PREAMBLE
    assert (packet / "task-plan.json").read_bytes() != plan.read_bytes()
    (workspace / worker.MODULE).write_bytes(collector.TEST_PREAMBLE + BODY)
    runtime, attempt = owned / "runtime", owned / "attempt"
    observation = worker.run(4, assets, workspace, runtime, attempt)
    defects = owned / "defects"
    defects.mkdir()
    (defects / "private-variant.py").write_bytes(CHANGED)
    return {
        "assets": assets,
        "workspace": workspace,
        "packet": packet,
        **first,
        "attempt": attempt,
        "capture_sha256": observation["capture_sha256"],
        "runtime": runtime,
        "output": owned / "evidence",
        "defects": defects,
    }


def cli(action, options):
    args = [action]
    for key, value in options.items():
        args.extend(["--" + key.replace("_", "-"), str(value)])
    return controller.main(args)


def offline(options, digest):
    return {key: options[key] for key in ("packet", "assets", "attempt", "output")} | {"check": digest}


def test_complete_grade_and_replay_need_no_live_worker_or_private_programs(prepared, capsys, monkeypatch):
    assert cli("finish", prepared) == 0
    reply = capsys.readouterr().out
    assert "private" not in reply and "defects" not in reply
    receipt = json.loads(reply)
    assert set(receipt) == {"ok", "complete", "receipt_sha256"} and receipt["complete"]
    output = prepared["output"]
    tests = (output / "grade/tests.json").read_bytes()
    assert tests == (prepared["attempt"] / "tests.json").read_bytes()
    assert json.loads(tests)[0].encode() == BODY
    (prepared["workspace"] / worker.MODULE).unlink()
    (prepared["defects"] / "private-variant.py").unlink()
    monkeypatch.setattr(collector, "DockerClient", lambda *_: pytest.fail("unexpected Docker client"))
    monkeypatch.setattr(controller, "capture_owned", lambda *_: pytest.fail("unexpected worker"))
    assert cli("verify", offline(prepared, receipt["receipt_sha256"])) == 0
    assert json.loads(capsys.readouterr().out) == receipt
    assert cli("verify", offline(prepared, "f" * 64)) == 1
    assert "private" not in capsys.readouterr().out
    with pytest.raises(ValueError):
        controller.finish(**prepared)


@pytest.mark.parametrize(
    "change",
    ["assignment", "baseline/task.txt", "plan_sha256", "capture_sha256", "tests", "edited", "observation", "nested"],
)
def test_mismatch_refuses_private_execution(prepared, change, monkeypatch):
    monkeypatch.setattr(collector, "collect_handoff", lambda *_a, **_kw: pytest.fail("unexpected grading"))
    if change in {"plan_sha256", "capture_sha256"}:
        prepared[change] = "f" * 64
    elif change == "nested":
        prepared["output"] = prepared["attempt"] / "private"
    else:
        path = {
            "assignment": prepared["packet"] / "assignment.json",
            "baseline/task.txt": prepared["packet"] / "baseline/task.txt",
            "tests": prepared["attempt"] / "tests.json",
            "edited": prepared["workspace"] / worker.MODULE,
            "observation": prepared["attempt"] / "reference/capture.json",
        }[change]
        path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError):
        controller.finish(**prepared)
    assert not prepared["output"].exists()


@pytest.mark.parametrize(
    "file",
    [
        "final/under_test.py",
        "final/test_subject_01.py",
        "handoff/submission.tar",
        "grade/grade.json",
        "grade/tests.json",
    ],
)
def test_replay_rejects_replaced_bytes(prepared, file):
    receipt = controller.finish(**prepared)
    path = prepared["output"] / file
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError):
        controller.verify(**offline(prepared, receipt["receipt_sha256"]))


def test_absent_private_program_is_not_a_complete_grade(prepared, capsys):
    (prepared["defects"] / "private-variant.py").unlink()
    assert cli("finish", prepared) == 1
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["ok"] and not receipt["complete"]
    assert cli("verify", offline(prepared, receipt["receipt_sha256"])) == 1
    assert json.loads(capsys.readouterr().out) == receipt


def test_different_reference_outcome_is_inconclusive_even_when_all_stages_ran(prepared, monkeypatch):
    def changed(*args, **kwargs):
        state, code, report = stage(*args, **kwargs)
        if args[2] == "pytest-reference":
            report = report.replace(b'failures="0"', b'failures="1"').replace(b'value="passed"', b'value="failed"')
            return state, 1, report.replace(b"</testcase>", b"<failure/></testcase>")
        return state, code, report

    monkeypatch.setattr(collector, "run_stage", changed)
    result = controller.finish(**prepared)
    assert not result["complete"]
    receipt = json.loads((prepared["output"] / "receipt.json").read_bytes())
    assert not receipt["reference_consistent"]
    grade = json.loads((prepared["output"] / "grade/grade.json").read_bytes())
    assert collector.grade_complete(grade["result"])
    assert controller.verify(**offline(prepared, result["receipt_sha256"])) == result


def test_different_passing_test_cannot_confirm_the_public_reference(prepared, monkeypatch):
    def substituted(*args, **kwargs):
        state, code, report = stage(*args, **kwargs)
        if args[2].startswith("pytest-"):
            report = report.replace(b'name="test_read"', b'name="test_other"')
        return state, code, report

    monkeypatch.setattr(collector, "run_stage", substituted)
    result = controller.finish(**prepared)
    grade = json.loads((prepared["output"] / "grade/grade.json").read_bytes())["result"]
    assert collector.grade_complete(grade) and grade["reference"]["status"] == "passed"
    assert not result["complete"]
    assert not json.loads((prepared["output"] / "receipt.json").read_bytes())["reference_consistent"]
    assert controller.verify(**offline(prepared, result["receipt_sha256"])) == result


@pytest.mark.parametrize("change", ["order", "failure", "timing"])
def test_reference_must_reproduce_order_and_failing_identity_but_not_timing(prepared, monkeypatch, change):
    def paired(*args, **kwargs):
        if args[2] == "publisher":
            return stage(*args, **kwargs)
        private = args[2] != "reference"
        names = ["a", "b"]
        if private and change == "order":
            names.reverse()
        failing = "b" if private and change == "failure" else "a"
        rows = []
        for name in names:
            call, outcome = ("failed", "<failure/>") if name == failing else ("passed", "")
            rows.append(
                f'<testcase classname="test_subject_01" name="test_{name}" time="{int(private)}">'
                f'<properties><property name="testeval.call" value="{call}"/>'
                f'<property name="testeval.reference" value="observed"/></properties>{outcome}</testcase>'
            )
        xml = '<testsuite tests="2" failures="1" errors="0" skipped="0">' + "".join(rows) + "</testsuite>"
        return "completed", 1, xml.encode()

    for module in (collector, observer):
        monkeypatch.setattr(module, "run_stage", paired)
    prepared["attempt"] = prepared["attempt"].with_name("paired")
    public = worker.run(4, prepared["assets"], prepared["workspace"], prepared["runtime"], prepared["attempt"])
    assert public["feedback"]["status"] == "test_failed"
    prepared["capture_sha256"] = public["capture_sha256"]
    result = controller.finish(**prepared)
    grade = json.loads((prepared["output"] / "grade/grade.json").read_bytes())["result"]
    assert collector.grade_complete(grade) and grade["reference"]["status"] == "test_failed"
    assert result["complete"] == (change == "timing")
    assert controller.verify(**offline(prepared, result["receipt_sha256"])) == result


def test_changed_during_native_collection_is_not_sent_to_the_grader(prepared, monkeypatch):
    def edited(folder, *args):
        path = folder / worker.MODULE
        path.write_bytes(path.read_bytes() + b"\n")
        return capture(folder, *args)

    monkeypatch.setattr(controller, "capture_owned", edited)
    monkeypatch.setattr(collector, "collect_handoff", lambda *_a, **_kw: pytest.fail("unexpected grading"))
    with pytest.raises(ValueError, match="Final manifest"):
        controller.finish(**prepared)
    assert not (prepared["output"] / "receipt.json").exists()
