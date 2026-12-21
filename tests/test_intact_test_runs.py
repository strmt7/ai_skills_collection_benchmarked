"""Independent controls for whole-file pytest observations."""

from __future__ import annotations

import json
import subprocess
import sys
import zipfile
from collections import Counter
from pathlib import Path

import pytest
import validate_intact_test_runs as intact


def session(events, code=0, selected=1):
    return {
        "collection_finished": True,
        "exit_code": code,
        "deselected": 0,
        "selected": selected,
        "events": events,
        "failures": [],
        "omitted_failures": 0,
    }


def test_exit_zero_alone_is_insufficient():
    ok = {"setup.passed": 1, "call.passed": 1, "teardown.passed": 1}
    assert intact.classify(session(ok), 0, Counter(passed=1)) == "clean"
    skipped = {"setup.skipped": 1, "teardown.passed": 1}
    assert intact.classify(session(skipped), 0, Counter(skipped=1)) == "no_passes"
    partial = session(ok)
    partial["deselected"] = 2
    assert intact.classify(partial, 0, Counter(passed=1, deselected=2)) == "passed_with_exclusions"
    assert intact.classify(session({}, 5, 0), 5, Counter()) == "empty"


@pytest.mark.parametrize(("phase", "calls"), [("setup", 0), ("teardown", 1)])
def test_fixture_failure_invalidates_the_file(phase, calls):
    row = session({"setup.passed": 1, "teardown.passed": 1}, 1)
    del row["events"][phase + ".passed"]
    row["events"][phase + ".failed"] = 1
    counts = Counter(error=1)
    if calls:
        counts["passed"] = 1
        row["events"]["call.passed"] = 1
    row["failures"].append({"phase": phase, "item": 1, "line": None, "error": "RuntimeError"})
    assert intact.classify(row, 1, counts) == "failed"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("selected", True),
        ("selected", 0),
        ("selected", 2),
        ("collection_finished", False),
        ("exit_code", 1),
        ("events", {"setup.passed": 1, "call.passed": True, "teardown.passed": 1}),
        ("events", {"setup.passed": 1, "call.passed": 1}),
        ("omitted_failures", 1),
    ],
)
def test_incomplete_or_contradictory_evidence_fails(field, value):
    row = session({"setup.passed": 1, "call.passed": 1, "teardown.passed": 1})
    row[field] = value
    with pytest.raises(ValueError):
        intact.classify(row, 0, Counter(passed=1))


def test_collection_interrupt_is_distinct_from_an_aborted_run():
    row = session({"collection.failed": 1}, 2, 0)
    assert intact.classify(row, 2, Counter(error=1)) == "collection_error"
    with pytest.raises(ValueError):
        intact.classify(session({}, 2, 0), 2, Counter())
    with pytest.raises(ValueError, match="pytest totals"):
        intact.classify(row, 2, Counter(passed=1))


def test_native_summaries_handle_old_and_new_runners():
    assert intact._terminal_counts(b"1 failed, 2 passed in 0.21 seconds\n") == Counter(failed=1, passed=2)
    assert intact._terminal_counts(b"1 warning, 1 error in 1.03s") == Counter(error=1)
    assert intact._terminal_counts(b"no tests ran in 0.12s") == Counter()
    for example in (b"", b"1 passed in 0.01s\nother", b"1 passed, 1 passed in 0.22s"):
        with pytest.raises(ValueError):
            intact._terminal_counts(example)


def test_packet_binds_every_input_and_ignores_mapping_order():
    receipt = intact._packet({"test": b"x", "hook": b"y"})
    assert receipt == intact._packet({"hook": b"y", "test": b"x"})
    assert receipt != intact._packet({"test": b"x\n", "hook": b"y"})


def test_archive_replay_keeps_both_complete_rosters(capsys):
    assert intact.main(["--check", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] and not data["errors"]
    assert len(data["attempts"]) == 32 and data["unique_files"] == 24
    for study in data["studies"].values():
        assert sum(study["outcomes"].values()) == study["scheduled"] == 16
        assert study["passed"] == 0


def test_summary_separates_rebuilt_suites_from_intact_predictions(capsys):
    assert intact.main(["--check", "--summary"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] and "attempts" not in data
    comparison = data["comparison"]
    assert comparison["attempts"] == {
        "total": 32,
        "rebuilt_pass": 30,
        "intact_pass": 0,
        "unfiltered_pass": 0,
        "rebuilt_pass_intact_fail": 30,
        "rebuilt_pass_uncompilable": 8,
    }
    assert comparison["distinct"] == {
        "total": 24,
        "rebuilt_pass": 23,
        "intact_pass": 0,
        "unfiltered_pass": 0,
        "rebuilt_pass_intact_fail": 23,
        "rebuilt_pass_uncompilable": 7,
    }
    assert len(comparison["repeats"]) == 8 and not comparison["conflicts"]
    assert all(len(group) == 2 for group in comparison["repeats"])


def test_repeat_groups_require_the_same_task_environment_and_consistent_grades():
    schedule = [
        dict(
            name=name,
            case=1,
            task="task",
            project="demo",
            image="image",
            base="base",
            patch="patch",
            draft_sha256="same",
        )
        for name in ("first", "repeat", "another", "different_patch")
    ]
    schedule[2]["task"] = "another"
    schedule[3]["patch"] = "alternate"
    rows = {
        f"case-1/{slot['name']}": dict(
            draft_sha256="same",
            python="3.12",
            pytest="8",
            outcome="clean",
            file_compiles=True,
            rebuilt_pass=True,
            unfiltered_pass=False,
        )
        for slot in schedule
    }
    comparison = intact.compare_grades(schedule, rows)
    assert comparison["distinct"]["total"] == 3
    assert comparison["distinct"]["intact_pass"] == 3
    rows["case-1/repeat"]["outcome"] = "failed"
    conflict = intact.compare_grades(list(reversed(schedule)), rows)
    assert conflict["distinct"] is None
    assert conflict["conflicts"] == [["case-1/first", "case-1/repeat"]]
    assert conflict["attempts"]["rebuilt_pass_intact_fail"] == 1
    rows["case-1/repeat"]["outcome"] = "clean"
    rows["case-1/repeat"]["rebuilt_pass"] = False
    assert intact.compare_grades(schedule, rows)["distinct"] is None
    rows["case-1/repeat"]["rebuilt_pass"] = None
    with pytest.raises(ValueError, match="grade"):
        intact.compare_grades(schedule, rows)


def test_changed_schedule_is_rejected_before_execution(tmp_path: Path):
    (tmp_path / "schedule.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="frozen schedule"):
        intact.verify(tmp_path)


@pytest.mark.parametrize("change", ["observer", "process", "packet", "stream", "cleanup"])
def test_error_evidence_cannot_be_turned_into_a_pass(change):
    with zipfile.ZipFile(intact.STUDY / "native.zip") as archive:
        data = {
            leaf: archive.read("case-1/mixed/" + leaf) for leaf in ("record.json", "stdout.native", "stderr.native")
        }
    record = json.loads(data["record.json"])
    packet = record["ack"].copy()
    image = {"image_id": record["image_id"]}
    result = json.loads(data["stdout.native"].split(b"\nINTACT ")[1])
    task = {"draft_sha256": result["draft_sha256"], "id": result["task"], "code_file": "pvlib/temperature.py"}
    assert intact._run(data, "", packet, task, image)["outcome"] == "failed"
    if change == "observer":
        task["draft_sha256"] = "0" * 64
    elif change == "process":
        record["process"]["exit_code"] = 0
    elif change == "packet":
        packet["sha256"] = "0" * 64
    elif change == "stream":
        data["stdout.native"] = data["stdout.native"].replace(b"1 failed", b"1 passed")
    else:
        record["cleanup"]["owned_containers_after_cleanup"] = 1
    data["record.json"] = json.dumps(record).encode()
    with pytest.raises(ValueError):
        intact._run(data, "", packet, task, image)


def test_revision_replay_verifies_all_matched_files():
    script = intact.STUDY.parent / "testgeneval-revision-feedback" / "replay.py"
    run = subprocess.run([sys.executable, "-I", "-B", str(script)], capture_output=True, check=True, timeout=60)
    report = json.loads(run.stdout)
    assert report["same_file_as_BR"] == {"B0": 4, "BK": 1, "BC": 3, "SR": 0}
    assert set(report["paired"]) == {"B0", "BK", "BC", "SR"}
    for pair in report["paired"].values():
        assert pair["matched"] == pair["both_fail"] == 4
        assert pair["missing"] == pair["candidate_wins"] == pair["candidate_losses"] == 0
    arms = report["by_condition"]
    assert set(arms) == {"B0", "BK", "BC", "BR", "SR"}
    assert sum(arm["outcomes"]["collection_error"] for arm in arms.values()) == 8
    assert sum(arm["outcomes"]["failed"] for arm in arms.values()) == 12


def test_focused_repair_replay_and_item_transitions():
    study = intact.STUDY.parent / "testgeneval-focused-repair"
    run = subprocess.run(
        [sys.executable, "-I", "-B", str(study / "replay.py")], capture_output=True, check=True, timeout=60
    )
    report = json.loads(run.stdout)
    assert len(report["paired"]) == 7
    assert all(row["matched"] == row["both_fail"] == 4 for row in report["paired"].values())
    rows = report["by_condition"].values()
    assert sum(row["scheduled"] for row in rows) == 24
    assert sum(row["paired_executions"] for row in rows) == 13
    assert sum(row["outcomes"].get("invalid", 0) for row in rows) == 11

    def summary(label: str) -> dict:
        output = archive.read(label + "/stdout.native")
        record = json.loads(archive.read(label + "/record.json"))
        terminal, raw = output.split(b"\nINTACT ")
        result = json.loads(raw)["summary"]
        result["outcome"] = intact.classify(result, record["process"]["exit_code"], intact._terminal_counts(terminal))
        return result

    # Compare the live implementation with the separately frozen item scorer.
    with zipfile.ZipFile(study / "trial.zip") as archive:
        lost = transitions = compared = 0
        for path in archive.namelist():
            if path.count("/") != 2:
                continue
            case, label, name = path.split("/")
            if name != "stdout.native" or label not in report["by_condition"]:
                continue
            draft = summary(case + "/draft")
            revision = summary(case + "/" + label)
            mutant = summary(case + "/mut-" + label)
            observed = intact.compare_items(revision, mutant)
            transitions += len(observed["new_call_failures"])
            if not draft["events"].get("collection.failed"):
                changes = intact.compare_items(draft, revision)
                lost += len(changes["lost_passes"])
                assert not changes["removed"] and not changes["added"]
                compared += 1
    assert (lost, transitions, compared) == (4, 4, 10)


@pytest.mark.parametrize("eol", ["\n", "\r", "\r\n"])
def test_excerpt_uses_physical_lines_and_exact_bytes(eol):
    raw = eol.join(["", "before", "repeat", "here", "repeat", "after", "outside"]).encode()
    report = {"draft_sha256": intact.digest(raw), "outcome": "failed", "failures": [{"line": 4}]}
    assert intact.failure_excerpt(raw, report) == {
        "first_line": 2,
        "failure_line": 4,
        "lines": ["before", "repeat", "here", "repeat", "after"],
    }
    with pytest.raises(ValueError, match="changed"):
        intact.failure_excerpt(raw + b" ", report)
    for line in (0, False, -1, 8, "4"):
        with pytest.raises(ValueError):
            intact.failure_excerpt(raw, {**report, "failures": [{"line": line}]})
    assert intact.failure_excerpt(raw, {**report, "failures": [{"line": None}, {"line": 1}]}) is None


def test_excerpt_keeps_python_line_boundaries_and_limits_context():
    raw = ("first\n" + "φ" * 257 + "\npart\x0ctwo\u2028still\nlast").encode()
    report = {"draft_sha256": intact.digest(raw), "outcome": "failed", "failures": [{"line": 2}]}
    assert intact.failure_excerpt(raw, report) is None
    assert intact.failure_excerpt(raw, {**report, "failures": [{"line": 3}]}) == {
        "first_line": 3,
        "failure_line": 3,
        "lines": ["part\x0ctwo\u2028still", "last"],
    }


def test_collection_excerpt_does_not_run_submitted_code():
    for source, expected in [(b"raise RuntimeError('never run')", None), (b"\ndef unfinished(", 2)]:
        row = {"draft_sha256": intact.digest(source), "outcome": "collection_error"}
        result = intact.failure_excerpt(source, row)
        assert (result["failure_line"] if result else None) == expected


def test_focused_json_requires_an_observed_attempt(capsys):
    assert intact.main(["--check", "--focus", "case-1/s2-b0"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] and "attempts" not in data and "studies" not in data
    assert data["first_failure"]["line"] == data["excerpt"]["failure_line"] == 87
    assert data["excerpt"]["first_line"] == 85
    assert len(data["excerpt"]["lines"]) == 5
    assert intact.main(["--check", "--focus", "missing"]) == 1
    error = json.loads(capsys.readouterr().out)
    assert not error["ok"] and "excerpt" not in error
