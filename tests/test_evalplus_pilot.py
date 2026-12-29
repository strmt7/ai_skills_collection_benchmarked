"""Independent protocol checks for paired EvalPlus data, grading and replay."""

from __future__ import annotations

import io
import json
from collections import Counter
from itertools import permutations
from types import SimpleNamespace
from typing import Any

import _evalplus_pilot as pilot
import evalplus_pilot as cli
import pytest


def test_filter_and_order_are_blind_to_solutions():
    rows = [{"task_id": str(i), "prompt": "Transform a LIST of values"} for i in range(19)]
    rows.append({"task_id": "extra", "prompt": "Use a realist example"})
    expected = [r["task_id"] for r in pilot.select(rows)]
    assert len(set(expected)) == 12 and "extra" not in expected
    assert [
        r["task_id"] for r in pilot.select([dict(r, canonical_solution="list") for r in reversed(rows)])
    ] == expected
    for invalid in [rows[:11], [*rows, rows[1]]]:
        with pytest.raises(ValueError):
            pilot.select(invalid)


@pytest.fixture
def study():
    tasks = {
        f"{suite}/{i}": {"task_id": f"{suite}/{i}", "prompt": str(i), "base_input": [[0]], "plus_input": [[1], [2]]}
        for i in range(12)
        for suite in ("HumanEval", "Mbpp")
    }
    plan: dict[str, Any] = dict(
        schema_version=1,
        datasets=pilot.DATASETS,
        wheels=pilot.WHEELS,
        image=pilot.IMAGE,
        options=dict(num_predict=100, num_ctx=200),
        schedule=[],
    )
    rows = []
    for i, slot in enumerate(pilot.schedule(tasks), 1):
        digest = pilot.sha256(str(i).encode())
        plan["schedule"].append(dict(slot, position=i, request_sha256=digest))
        grade = dict(task_id=slot["task_id"], cases=dict(base=1, plus=2), base="pass", plus="pass")
        rows.append(
            dict(
                position=i,
                request_sha256=digest,
                status="completed",
                result=grade,
                transcript_sha256=pilot.sha256(f"reply {i}".encode()),
                solution_sha256=pilot.sha256(b"same solution"),
                native_sha256=native(grade),
                prompt_tokens=21,
                generated_tokens=10,
                finish_reason="stop",
            )
        )
    return tasks, plan, dict(attempts=rows, plan_sha256=cli.fingerprint(plan))


def native(grade):
    return pilot.sha256((json.dumps(grade) + "\n").encode())


def test_each_suite_balances_all_orders_and_hides_answers(study):
    tasks, _, _ = study
    slots = pilot.schedule(tasks)
    assert all(set(s) == {"task_id", "prompt_sha256", "condition"} for s in slots)
    for suite in ("HumanEval", "Mbpp"):
        orders = [s["condition"] for s in slots if s["task_id"].startswith(suite + "/")]
        counts = Counter(tuple(orders[i : i + 3]) for i in range(0, len(orders), 3))
        assert counts == dict.fromkeys(permutations(("default", "karpathy", "collection")), 2)


def test_paired_results_charge_every_turn_and_separate_incomplete(study):
    tasks, plan, report = study
    attempts = report["attempts"]
    for row, slot in zip(attempts, plan["schedule"], strict=True):
        pair = slot["task_id"], slot["condition"]
        if pair == ("HumanEval/0", "collection"):
            row["result"]["plus"] = "fail"
        if pair == ("HumanEval/1", "default"):
            row["result"]["base"] = "timeout"
        row["native_sha256"] = native(row["result"])
        if pair == ("HumanEval/2", "karpathy"):
            row["finish_reason"] = "length"
        if pair == ("HumanEval/3", "collection"):
            attempts[row["position"] - 1] = dict(
                position=row["position"], request_sha256=row["request_sha256"], status="client_failed"
            )
    result = cli.summarize(tasks, plan, report)
    human = result["HumanEval"]
    assert human["collection_vs"]["default"] == dict(wins=1, losses=1, ties=9, unresolved=1)
    assert human["collection_vs"]["karpathy"] == dict(wins=0, losses=1, ties=10, unresolved=1)
    assert human["arms"]["karpathy"]["output_limit"] == 1
    assert human["arms"]["collection"] == dict(
        attempts=12, base=11, extended=10, unresolved=1, prompt_tokens=231, generated_tokens=110, output_limit=0
    )
    assert result["Mbpp"]["collection_vs"]["default"]["ties"] == 12


@pytest.mark.parametrize(
    "change",
    [
        {"position": True},
        {"generated_tokens": True},
        {"generated_tokens": 101},
        {"prompt_tokens": 0},
        {"prompt_tokens": 101},
        {"request_sha256": "a" * 64},
        {"solution_sha256": None},
        {"transcript_sha256": ""},
        {"status": "timed_out"},
        {"finish_reason": "error"},
        {"native_sha256": "1" * 64},
        {"unexpected": 0},
    ],
)
def test_bad_row_invalidates_report(study, change):
    study[2]["attempts"][0].update(change)
    with pytest.raises(ValueError):
        cli.summarize(*study)


@pytest.mark.parametrize(
    "change",
    [
        {"task_id": "Mbpp/0"},
        {"base": "unknown"},
        {"plus": None},
        {"cases": {"base": True, "plus": 2}},
        {"cases": {"base": 1, "plus": 1}},
        {"cases": []},
        {"private": "unrelated"},
    ],
)
def test_invalid_grade_is_rejected_even_with_recomputed_digest(study, change):
    row = study[2]["attempts"][0]
    row["result"].update(change)
    row["native_sha256"] = native(row["result"])
    with pytest.raises(ValueError):
        cli.summarize(*study)


@pytest.mark.parametrize("case", ["drop", "extra", "swap", "plan", "transcript", "request", "budget", "image"])
def test_assignment_integrity(study, case):
    _, plan, report = study
    rows = report["attempts"]
    if case == "drop":
        rows.pop()
    elif case == "extra":
        rows.append(rows[-1])
    elif case == "swap":
        rows[0], rows[1] = rows[1], rows[0]
    elif case == "transcript":
        rows[1]["transcript_sha256"] = rows[0]["transcript_sha256"]
    elif case == "request":
        rows[1]["request_sha256"] = plan["schedule"][1]["request_sha256"] = rows[0]["request_sha256"]
    elif case == "plan":
        plan["schedule"][2]["condition"] = "default"
    elif case == "budget":
        plan["options"]["num_predict"] = 0
    else:
        plan["image"] = "unbound"
    report["plan_sha256"] = cli.fingerprint(plan)
    with pytest.raises(ValueError):
        cli.summarize(*study)


def test_cache_pins_and_reuse(tmp_path, monkeypatch):
    data = b"official asset"
    calls = []

    def download(url, timeout):
        calls.append((url, timeout))
        return io.BytesIO(data)

    monkeypatch.setattr(cli, "DATASETS", {"MbppPlus.jsonl.gz": pilot.sha256(data)})
    monkeypatch.setattr(cli, "WHEELS", {})
    monkeypatch.setattr(cli.urllib.request, "urlopen", download)
    target = tmp_path / "MbppPlus.jsonl.gz"
    cli.prepare(tmp_path)
    cli.prepare(tmp_path)
    assert len(calls) == 1 and calls[0][0].endswith("/v0.2.0/MbppPlus.jsonl.gz")
    target.write_bytes(b"other")
    with pytest.raises(ValueError):
        cli.prepare(tmp_path)
    assert target.read_bytes() == b"other" and len(calls) == 1
    with pytest.raises(ValueError):
        cli.prepare(cli.ROOT / "tracked")


def test_wrong_download_never_published(tmp_path, monkeypatch):
    monkeypatch.setattr(cli.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"wrong"))
    with pytest.raises(ValueError):
        cli.prepare(tmp_path)
    assert not list(tmp_path.iterdir())


def test_command_replay_and_error_redaction(study, tmp_path, monkeypatch, capsys):
    tasks, plan, report = study
    monkeypatch.setattr(cli, "problems", lambda _: tasks)
    first, second = tmp_path / "plan", tmp_path / "rows"
    first.write_bytes(json.dumps(plan).encode())
    second.write_bytes(json.dumps(report).encode())
    cmd = ["--assets", str(tmp_path), "summarize", "--plan", str(first), "--observations", str(second)]
    assert cli.main(cmd) == 0
    assert json.loads(capsys.readouterr().out)["Mbpp"]["arms"]["default"]["extended"] == 12
    second.write_bytes(b'{"private": 1,"private": 2}')
    assert cli.main(cmd) == 1
    assert "private" not in capsys.readouterr().out


def test_grade_requires_exact_bytes_and_distinguishes_empty_from_reference(tmp_path, monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(cli, "grade", lambda *args: calls.append(args[-1]))
    empty = tmp_path / "empty"
    empty.write_bytes(b"")
    cmd = ["--assets", str(tmp_path), "grade", "--runtime", "ref", "--task", "Mbpp/1", "--output", "new"]
    assert cli.main([*cmd, "--reference-control"]) == 0
    with pytest.raises(SystemExit):
        cli.main([*cmd, "--solution", str(empty)])
    assert cli.main([*cmd, "--solution", str(empty), "--sha256", "bad"]) == 1
    assert cli.main([*cmd, "--solution", str(empty), "--sha256", pilot.sha256(b"")]) == 0
    assert calls == [None, b""]
    capsys.readouterr()


def test_exact_request_reconstruction(study, tmp_path, monkeypatch):
    tasks, plan, _ = study
    guides = {"default": "", "karpathy": "First\r\n", "collection": "Second \u03b1\n"}
    skill = tmp_path / "skill"
    skill.write_bytes(guides["collection"].encode())
    reference = tmp_path / "baseline"
    reference.write_bytes(guides["karpathy"].encode())
    digests = {k: pilot.sha256(v.encode()) for k, v in guides.items()}
    monkeypatch.setattr(cli.baseline, "TARGET", str(reference))
    monkeypatch.setattr(cli.baseline, "DIGEST", digests["karpathy"])
    options = dict(num_ctx=200, num_predict=100, temperature=0.2, top_p=0.8, seed=59)
    plan.update(
        model="local",
        guide_sha256=digests,
        available_tools=[],
        system="code",
        user_prefix="write ",
        options=dict(reversed(list(options.items()))),
        keep_alive=0,
        stream=False,
        think=False,
    )
    for slot in plan["schedule"]:
        text = guides[slot["condition"]]
        message = "code\n\n" + text if text else "code"
        req = dict(
            model="local",
            options=options,
            keep_alive=0,
            stream=False,
            think=False,
            messages=[
                dict(role="system", content=message),
                dict(role="user", content="write " + tasks[slot["task_id"]]["prompt"]),
            ],
        )
        slot["request_sha256"] = pilot.sha256(json.dumps(req, separators=(",", ":"), ensure_ascii=False).encode())
    cli.verify_requests(tasks, plan, skill.read_bytes())
    for k, value in [
        ("model", "other"),
        ("system", "code "),
        ("stream", True),
        ("available_tools", ["test"]),
        ("options", dict(options, seed=1)),
        ("options", dict(options, extra=2)),
    ]:
        with pytest.raises(ValueError):
            cli.verify_requests(tasks, {**plan, k: value}, skill.read_bytes())
    skill.write_bytes(guides["collection"].strip().encode())
    with pytest.raises(ValueError):
        cli.verify_requests(tasks, plan, skill.read_bytes())


def test_publisher_function_keeps_original_body_without_module_side_effects(tmp_path):
    from _evalplus_worker import publisher_function

    source = tmp_path / "fixture.py"
    source.write_bytes(b"raise AssertionError()\ndef measure(x, scale=SCALE):\n return x*scale\n")
    assert publisher_function(source, "measure", SCALE=3)(2) == 6
    with pytest.raises(ValueError):
        publisher_function(source, "missing")
    source.write_bytes(b"def f(): pass\ndef f(): pass\n")
    with pytest.raises(ValueError):
        publisher_function(source, "f")


def extraction(report):
    return dict(
        raw_sha256=cli.fingerprint(report),
        parsers=cli.PARSERS,
        records=[
            dict(
                position=row["position"],
                original_sha256=row["solution_sha256"],
                solution_sha256=pilot.sha256(b"extracted"),
                result=dict(row["result"]),
                native_sha256=row["native_sha256"],
            )
            for row in report["attempts"]
        ],
    )


def test_extraction_preserves_primary_and_charges_the_same_tokens(study):
    tasks, plan, report = study
    other = extraction(report)
    record = other["records"][0]
    record["result"]["plus"] = "fail"
    record["native_sha256"] = native(record["result"])
    result = cli.compare_extraction(tasks, plan, report, other)
    before = result["raw"]["HumanEval"]["arms"]["default"]
    after = result["publisher_extraction"]["HumanEval"]["arms"]["default"]
    assert before["extended"] == 12
    assert after == dict(before, extended=11)
    assert report["attempts"][0]["result"]["plus"] == "pass"


@pytest.mark.parametrize("case", ["drop", "extra", "swap", "source", "raw", "hidden", "parser"])
def test_secondary_requires_every_original(study, case):
    tasks, plan, report = study
    other = extraction(report)
    rows = other["records"]
    if case == "drop":
        rows.pop()
    elif case == "extra":
        rows.append(rows[-1])
    elif case == "swap":
        rows[1], rows[0] = rows[0], rows[1]
    elif case == "source":
        rows[1]["original_sha256"] = "0" * 64
    elif case == "raw":
        other["raw_sha256"] = "f" * 64
    elif case == "hidden":
        rows[0]["prompt_tokens"] = 1
    else:
        other["parsers"] = {}
    with pytest.raises(ValueError):
        cli.compare_extraction(tasks, plan, report, other)


@pytest.mark.parametrize(
    "entries",
    [
        [],
        [{}],
        [{"task_id": "Mbpp/0", "solution": 1}],
        [{"task_id": "Mbpp/0", "solution": "x", "extra": 0}],
        [{"task_id": "Mbpp/0", "solution": "a" * 1024**2}],
        [{}] * 73,
    ],
)
def test_bad_extraction_stops_before_container_creation(tmp_path, monkeypatch, entries):
    import _evalplus_extraction as module

    monkeypatch.setattr(module, "problems", lambda _, *, cohort: {"Mbpp/0": {"entry_point": "f"}})
    with pytest.raises(ValueError):
        module.extract(tmp_path, tmp_path, tmp_path / "output", entries)
    assert not (tmp_path / "output").exists()


@pytest.mark.parametrize(
    ("group", "gib"), [(pilot.Cohort.PILOT, 2), (pilot.Cohort.TRANSFER, 6), (pilot.Cohort.REVISED, 6)]
)
def test_runtime_failure_still_closes_lease(tmp_path, monkeypatch, study, group, gib):
    closed = []
    monkeypatch.setattr(pilot, "ROOT", tmp_path)

    def selected(_, *, cohort):
        assert cohort is group
        return study[0]

    monkeypatch.setattr(pilot, "problems", selected)
    monkeypatch.setattr(pilot, "read_pin", lambda *_: b"wheel")
    monkeypatch.setattr(pilot, "DockerClient", lambda *_: SimpleNamespace(reference=pilot.IMAGE))

    def fail():
        raise RuntimeError("start failed")

    lease = SimpleNamespace(create=lambda: "container", start=fail, close=lambda: closed.append(True))

    def capture(*args, resources, **kwargs):
        assert resources.memory_bytes == gib * 1024**3
        return lease

    monkeypatch.setattr(pilot, "ContainerLease", capture)
    with pytest.raises(RuntimeError, match="start failed"):
        pilot.grade(tmp_path, tmp_path, tmp_path / ".venv" / "fresh", "HumanEval/0", b"", cohort=group)
    assert closed == [True]


def test_extraction_reports_offsetting_changes_even_when_totals_agree(study):
    tasks, plan, report = study
    positions = [
        i
        for i, slot in enumerate(plan["schedule"])
        if slot["task_id"].startswith("HumanEval/") and slot["condition"] == "default"
    ]
    first, second, third = positions[:3]
    for i in (first, third):
        row = report["attempts"][i]
        row["result"]["plus"] = "timeout"
        row["native_sha256"] = native(row["result"])
    other = extraction(report)
    for i, split, verdict in [(first, "plus", "pass"), (second, "base", "fail")]:
        update = other["records"][i]
        update["result"][split] = verdict
        update["native_sha256"] = native(update["result"])
    # The second grade changed with identical input, so it cannot be credited to a text edit.
    update = other["records"][second]
    update["solution_sha256"] = update["original_sha256"]
    result = cli.compare_extraction(tasks, plan, report, other)
    for view in ("raw", "publisher_extraction"):
        assert result[view]["HumanEval"]["arms"]["default"]["extended"] == 10
    assert result["transitions"]["HumanEval"]["default"] == {
        "both_pass": 9,
        "raw_only": 1,
        "extracted_only": 1,
        "neither_pass": 1,
        "unresolved": 0,
        "changed_replies": 11,
        "flips_without_byte_change": 1,
    }
    assert result["transitions"]["Mbpp"]["default"]["both_pass"] == 12
    assert result["transitions"]["HumanEval"]["collection"]["both_pass"] == 12


@pytest.mark.parametrize("status", ["client_failed", "timed_out"])
def test_secondary_retains_interruptions_but_refuses_a_replacement(study, status):
    tasks, plan, report = study
    other = extraction(report)
    row = report["attempts"][0]
    assert plan["schedule"][0]["condition"] == "default"
    report["attempts"][0] = dict(position=1, request_sha256=row["request_sha256"], status=status)
    other["raw_sha256"] = cli.fingerprint(report)
    with pytest.raises(ValueError):
        cli.compare_extraction(tasks, plan, report, other)
    records = other["records"]
    for invalid in [
        {"position": True, "status": status},
        {"position": 1, "status": "completed"},
        {"position": 1, "status": status, "result": None},
        {"position": 2, "status": status},
    ]:
        records[0] = invalid
        with pytest.raises(ValueError):
            cli.compare_extraction(tasks, plan, report, other)
    records[0] = {"position": 1, "status": status}
    summary = cli.compare_extraction(tasks, plan, report, other)
    assert summary["raw"] == summary["publisher_extraction"]
    assert summary["raw"]["HumanEval"]["collection_vs"]["default"]["unresolved"] == 1
    changes = summary["transitions"]["HumanEval"]["default"]
    assert changes["unresolved"] == 1
    assert changes["both_pass"] == changes["changed_replies"] == 11
    records.pop(0)
    with pytest.raises(ValueError):
        cli.compare_extraction(tasks, plan, report, other)


def test_empty_extension_requires_published_zero_and_nonempty_base():
    task = dict(task_id="Mbpp/793", base_input=[[0], [1], [2]], plus_input=[])
    grade = dict(task_id=task["task_id"], cases=dict(base=3, plus=0), base="fail", plus="pass")
    pilot.check_grade(grade, task)
    with pytest.raises(ValueError):
        pilot.check_grade(grade, dict(task, plus_input=[[3]]))
    with pytest.raises(ValueError):
        pilot.check_grade(dict(grade, cases=dict(base=0, plus=0)), dict(task, base_input=[]))
    with pytest.raises(ValueError):
        pilot.check_grade(dict(grade, cases=dict(base=3, plus=False)), task)
