"""Exercise the schedule with local, model-free CLI records."""

from __future__ import annotations

import json

import audit_testeval_assignments as audit
import pytest
from collect_testeval_submission import PILOT


def digest(value):
    return audit.sha256(str(value).encode())


def write(path, value):
    data = json.dumps(value).encode()
    path.write_bytes(data)
    return audit.sha256(data)


def turn(folder, prompt, thread, *, reply=True):
    folder.mkdir(exist_ok=True)
    (folder / "input.native").write_bytes(prompt)
    write(
        folder / "process.json",
        dict(
            windows_job=True,
            assigned_before_resume=True,
            kill_on_close=True,
            termination_reason=None,
            exit_code=0,
            job_active_processes_after_cleanup=0,
        ),
    )
    events = [dict(type="thread.started", thread_id=thread), dict(type="turn.started")]
    if reply:
        events.append(dict(type="item.completed", item=dict(id="reply", type="agent_message", text="same answer")))
        (folder / "last-message.native").write_bytes(b"same answer")
    events.append(dict(type="turn.completed"))
    data = b"".join(json.dumps(event).encode() + b"\n" for event in events)
    (folder / "transcript.jsonl").write_bytes(data)
    return audit.sha256(data)


@pytest.fixture
def records(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "ROOT", tmp_path)
    root = tmp_path / ".venv" / "records"
    runs = root / "executions"
    runs.mkdir(parents=True)
    profile = json.loads((PILOT / "native-profile.json").read_bytes())
    selection = json.loads((PILOT / "selection.json").read_bytes())
    design = {
        "selection_sha256": profile["selection_sha256"],
        "configuration_sha256": digest("settings"),
        "tasks": {},
        "contexts": {name: digest(name) for name in selection["conditions"]},
    }
    rows: list[dict[str, object]] = []
    for task in selection["selected"]:
        number = task["task_num"]
        binding = dict(prompt_sha256=digest(number), task_plan_sha256=digest(f"plan-{number}"))
        design["tasks"][str(number)] = binding
        for arm in task["condition_order"]:
            pos = len(rows) + 1
            status = "completed" if pos <= 3 else "not_started"
            transcript = (
                turn(runs / f"{pos:02d}", str(number).encode(), f"thread-{pos}", reply=pos != 3) if pos <= 3 else None
            )
            rows.append(
                dict(
                    task_id=number,
                    condition=arm,
                    context_sha256=digest(arm),
                    configuration_sha256=digest("settings"),
                    **binding,
                    status=status,
                    transcript_sha256=transcript,
                )
            )
    return root, design, rows


def freeze(root, design, rows):
    identity = write(root / "design.json", design)
    ledger = write(root / "ledger.json", dict(design_sha256=identity, attempts=rows))
    return root, identity, ledger


def test_identical_replies_are_valid_but_missing_results_stay_visible(records):
    root, design, rows = records
    rows[3]["status"] = "timed_out"
    result = audit.audit(*freeze(root, design, rows))
    assert result["execution_admitted"] is False
    assert result["planned_attempts"] == len(result["slots"]) == 36
    assert result["completed_turns"] == 3
    assert result["status_counts"] == dict(verified=2, missing=1, timed_out=1, not_started=32)


@pytest.mark.parametrize(
    "change",
    [
        "swap",
        "drop",
        "duplicate",
        "context",
        "settings",
        "task",
        "prompt",
        "capture",
        "unknown",
        "failure",
        "extra",
        "thread",
        "missing",
        "reused",
        "selection",
        "collapse",
        "cross_task",
    ],
)
def test_inconsistent_records_fail_even_when_rehashed(records, change):
    root, design, rows = records
    runs = root / "executions"
    if change == "swap":
        rows[0], rows[1] = rows[1], rows[0]
    elif change == "drop":
        rows.pop()
    elif change == "duplicate":
        rows[-1] = rows[0]
    elif change == "context":
        rows[0]["context_sha256"] = rows[1]["context_sha256"]
    elif change == "settings":
        rows[0]["configuration_sha256"] = digest("different")
    elif change == "task":
        rows[0]["task_plan_sha256"] = rows[3]["task_plan_sha256"]
    elif change == "prompt":
        (runs / "01/input.native").write_bytes(b"modified")
    elif change == "capture":
        rows[0]["transcript_sha256"] = rows[1]["transcript_sha256"]
    elif change == "unknown":
        rows[-1]["status"] = "score"
    elif change == "failure":
        rows[0]["status"] = "setup_failed"
    elif change == "extra":
        (runs / "37").mkdir()
    elif change == "thread":
        rows[2]["transcript_sha256"] = turn(runs / "03", str(rows[2]["task_id"]).encode(), "thread-1", reply=False)
    elif change == "missing":
        rows[0]["transcript_sha256"] = turn(runs / "01", str(rows[0]["task_id"]).encode(), None)
    elif change == "reused":
        (runs / "02/transcript.jsonl").write_bytes((runs / "01/transcript.jsonl").read_bytes())
        rows[1]["transcript_sha256"] = rows[0]["transcript_sha256"]
    elif change == "selection":
        design["selection_sha256"] = digest("another selection")
    elif change == "collapse":
        design["contexts"]["collection"] = design["contexts"]["default"]
    else:
        design["tasks"][str(rows[0]["task_id"])] = design["tasks"][str(rows[3]["task_id"])]
    with pytest.raises(ValueError):
        audit.audit(*freeze(root, design, rows))


def test_external_pins_and_cli(records, capsys):
    root, design, ledger = freeze(*records)
    args = ["--root", str(root), "--design-sha256", design, "--ledger-sha256", ledger]
    assert audit.main(args) == 0
    assert json.loads(capsys.readouterr().out)["ok"]
    for index in (3, 5):
        changed = args.copy()
        changed[index] = digest("wrong")
        assert audit.main(changed) == 1
        assert "Digest mismatch" in json.loads(capsys.readouterr().out)["error"]


@pytest.mark.parametrize("complete", [False, True])
def test_every_position_is_accounted_for(records, complete):
    root, design, rows = records
    for pos, row in enumerate(rows, 1):
        directory = root / "executions" / f"{pos:02d}"
        if complete:
            row["status"] = "completed"
            row["transcript_sha256"] = turn(directory, str(row["task_id"]).encode(), f"run-{pos}")
        else:
            if directory.exists():
                for path in directory.iterdir():
                    path.unlink()
                directory.rmdir()
            row.update(status="not_started", transcript_sha256=None)
    result = audit.audit(*freeze(root, design, rows))
    assert result["status_counts"] == {"verified" if complete else "not_started": 36}
    assert [r["position"] for r in result["slots"]] == list(range(1, 37))
    assert result["execution_admitted"] is False
