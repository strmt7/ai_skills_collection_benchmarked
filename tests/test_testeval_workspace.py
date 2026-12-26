"""File-based TestEval rehearsals must preserve the tested bytes and isolate every revision."""

from __future__ import annotations

import json
import os

import collect_testeval_submission as collector
import observe_testeval_reference as observer
import pytest
import testeval_workspace as workspace
from grade_testeval_submission import sha256

CODE = b"class Solution:\n    def lookup(self): return 1\n"
BODY = "def test_lookup():\r\n    assert Solution().lookup() == 1  # café".encode()
MODULE = "test_subject_01.py"
IMPORT = b"from under_test import Solution\n\n"


@pytest.fixture
def trial(tmp_path, monkeypatch):
    root, assets, worker = tmp_path / "checkout", tmp_path / "assets", tmp_path / "private-worker"
    root.mkdir()
    assets.mkdir()
    projection = json.dumps({"task_num": 4, "code": CODE.decode(), "func_name": "lookup"}).encode()
    (assets / "selected-followup.jsonl").write_bytes(projection)
    profile = {
        "selection_sha256": collector.FOLLOWUP_SELECTION,
        "publisher_inputs": {"selected-followup.jsonl": sha256(projection)},
    }

    def load(*, followup):
        assert followup is True
        return b"profile", profile, {"partition": "public_development", "selected": [{"task_num": 4}]}

    monkeypatch.setattr(collector, "ROOT", root)
    monkeypatch.setattr(collector, "load_profile", load)
    monkeypatch.setattr(observer, "load_profile", load)
    monkeypatch.setattr(observer, "stage_environment", lambda *_: ({}, {}))
    monkeypatch.setattr(observer, "DockerClient", lambda *_: object())
    return assets, worker, root / ".venv" / "attempt"


def test_public_component_only_and_no_overwrite(trial):
    assets, worker, _ = trial
    receipt = workspace.prepare(4, assets, worker)
    assert set(receipt) == {p.name for p in worker.iterdir()} == {"task.txt", "under_test.py", MODULE}
    assert (worker / MODULE).read_bytes() == IMPORT
    assert (worker / "under_test.py").read_bytes() == CODE
    assert receipt["under_test.py"] == sha256(CODE)
    text = (worker / "task.txt").read_bytes()
    assert b"test_lookup()" in text and b"solution.lookup" in text and b"pytest" in text
    with pytest.raises(FileExistsError):
        workspace.prepare(4, assets, worker)
    with pytest.raises(ValueError):
        workspace.prepare(5, assets, worker.parent / "wrong")
    for folder in (collector.ROOT / "worker", assets / "worker"):
        with pytest.raises(ValueError):
            workspace.prepare(4, assets, folder)
        assert not folder.exists()


@pytest.mark.parametrize(
    "change",
    ["empty", "blank", "prefix", "utf8", "size", "extra", "removed", "link", "task", "code", "projection", "folder"],
)
def test_invalid_workspace_does_not_start_a_run(trial, change, monkeypatch):
    assets, worker, output = trial
    workspace.prepare(4, assets, worker)
    path = worker / MODULE
    data = {"empty": b"", "blank": b" \t", "utf8": b"\xff", "size": b"\n" * 100}
    if change == "size":
        monkeypatch.setattr(workspace, "LIMIT", 160)
    path.write_bytes(IMPORT + data.get(change, BODY))
    if change == "prefix":
        path.write_bytes(BODY)
    elif change == "extra":
        (worker / "cache").mkdir()
    elif change == "removed":
        (worker / "task.txt").unlink()
    elif change == "link":
        os.link(path, worker.parent / "other.py")
    elif change == "task":
        (worker / "task.txt").write_bytes(b"edited")
    elif change == "code":
        (worker / "under_test.py").write_bytes(CODE + b"\n")
    elif change == "projection":
        (assets / "selected-followup.jsonl").write_bytes(b"{}")
    elif change == "folder":
        path.unlink()
        path.mkdir()
    monkeypatch.setattr(workspace, "observe", lambda *_a, **_kw: pytest.fail("unexpected launch"))
    with pytest.raises(ValueError):
        workspace.run(4, assets, worker, worker.parent / "runtime", output)
    assert not output.exists()


def test_exact_module_and_offline_replay_across_revisions(trial, monkeypatch, capsys):
    assets, worker, output = trial
    calls = []

    def stage(client, directory, name, payload, dependencies, environment):
        assert name == "reference"
        assert set(payload) == {"stage/under_test.py", f"stage/{MODULE}", "stage/_testeval_outcomes.py"}
        assert payload["stage/under_test.py"] == CODE
        calls.append(payload[f"stage/{MODULE}"])
        return (
            "completed",
            0,
            (
                b'<testsuite tests="1" failures="0" errors="0" skipped="0">'
                b'<testcase classname="test_subject_01" name="test_lookup"><properties>'
                b'<property name="testeval.call" value="passed"/>'
                b'<property name="testeval.reference" value="observed"/>'
                b"</properties><system-out>private-output</system-out></testcase></testsuite>"
            ),
        )

    monkeypatch.setattr(observer, "run_stage", stage)
    base = ["--task-id", "4", "--assets", str(assets)]
    subject = [*base, "--workspace", str(worker)]
    assert workspace.main(["prepare", *subject]) == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    command = ["run", *subject, "--runtime", str(worker.parent / "runtime"), "--output", str(output)]
    for i, body in enumerate((BODY, BODY + b"\n")):
        (worker / MODULE).write_bytes(IMPORT + body)
        destination = output if not i else output.with_name("second")
        assert workspace.main([*command[:-1], str(destination)]) == 0
        result = json.loads(capsys.readouterr().out)
        assert result["feedback"] == {"status": "passed", "calls": {"observed": 1, "unobserved": 0, "unknown": 0}}
        assert "private" not in json.dumps(result)
        raw = (destination / "tests.json").read_bytes()
        assert sha256(raw) == result["tests_sha256"]
        assert json.loads(raw) == [body.decode()]
        if not i:
            first = result
    assert calls == [IMPORT + BODY, IMPORT + BODY + b"\n"]
    assert workspace.main(command) == 1
    assert not json.loads(capsys.readouterr().out)["ok"]
    monkeypatch.setattr(observer, "DockerClient", lambda *_: pytest.fail("replay started Docker"))
    replay = ["replay", *base, "--output", str(output), "--check", first["capture_sha256"]]
    assert workspace.main(replay) == 0
    assert json.loads(capsys.readouterr().out) == first
    assert workspace.main([*replay[:-1], result["capture_sha256"]]) == 1
    (output / "tests.json").write_bytes(raw)
    assert workspace.main(replay) == 1
    assert "private" not in capsys.readouterr().out


def test_output_must_be_controller_owned_and_separate(trial):
    assets, worker, output = trial
    workspace.prepare(4, assets, worker)
    (worker / MODULE).write_bytes(IMPORT + BODY)
    for target in (worker / "capture", assets / "capture"):
        with pytest.raises(ValueError):
            workspace.run(4, assets, worker, worker.parent / "runtime", target)
        assert not target.exists()
    with pytest.raises(ValueError):
        workspace.run(4, assets, worker, output, output)
    assert not output.exists()


def test_compare_admits_both_attempts_and_reports_only_anonymous_transitions(trial, monkeypatch, capsys):
    assets, worker, output = trial
    workspace.prepare(4, assets, worker)
    before = ("lost", "a", "b", "c", "d")
    after = ("b", "a", "added", "c", "d")
    orders = iter((before, after))

    def stage(*_args):
        names = next(orders)
        cases = []
        for name in names:
            uncalled = name == ("a" if names == before else "b")
            skipped = name == ("c" if names == before else "d")
            call = "skipped" if skipped else "passed"
            target = "unobserved" if uncalled else "observed"
            event = '<skipped type="pytest.skip"/>' if skipped else ""
            cases.append(
                f'<testcase classname="test_subject_01" name="private-{name}"><properties>'
                f'<property name="testeval.call" value="{call}"/>'
                f'<property name="testeval.reference" value="{target}"/></properties>'
                f"<system-out>private-output</system-out>{event}</testcase>"
            )
        xml = '<testsuite tests="5" failures="0" errors="0" skipped="1">' + "".join(cases) + "</testsuite>"
        return "completed", 0, xml.encode()

    monkeypatch.setattr(observer, "run_stage", stage)
    args = ["compare", "--task-id", "4", "--assets", str(assets)]
    for index, key in enumerate(("before", "after")):
        (worker / MODULE).write_bytes(IMPORT + BODY + b"\n" * index)
        folder = output.with_name(key)
        result = workspace.run(4, assets, worker, worker.parent / "runtime", folder)
        args.extend(["--" + key, str(folder), result["capture_sha256"]])
    monkeypatch.setattr(observer, "DockerClient", lambda *_: pytest.fail("offline comparison started Docker"))
    assert workspace.main(args) == 0
    line = capsys.readouterr().out
    assert "private" not in line and str(output.parent) not in line
    report = json.loads(line)
    assert report["ok"] and report["reordered"]
    assert report["before"] == report["after"] == 5
    assert report["added"] == report["removed"] == 1
    assert report["lost_passes"] == report["lost_observed_calls"] == 2
    assert sum(report["changes"].values()) == 6
    assert report["changes"]["passed/passed/observed -> passed/passed/unobserved"] == 1
    assert report["changes"]["passed/passed/observed -> skipped/skipped/observed"] == 1
    for key in ("--before", "--after"):
        invalid = args.copy()
        invalid[args.index(key) + 2] = "0" * 64
        assert workspace.main(invalid) == 1
        assert json.loads(capsys.readouterr().out) == {"ok": False, "error": "TestEval workspace compare failed"}


def test_public_comparison_cannot_guess_missing_observations():
    incomplete = workspace.ReferenceTrace((workspace.PytestCase(("mod", "name"), "passed", "passed"),), ())
    with pytest.raises(ValueError):
        workspace.compare_cases(incomplete, incomplete)
