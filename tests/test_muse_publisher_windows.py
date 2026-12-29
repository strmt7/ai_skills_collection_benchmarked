"""Exercise complete draw-to-request replay with synthetic inputs. Never contact a model."""

from __future__ import annotations

import json
import os
from argparse import Namespace
from dataclasses import asdict
from pathlib import Path
from typing import Any

import _confirmation as confirmation
import _muse_pair as paired
import draw_muse_sample as sampling
import muse_publisher_windows as runner
import pytest
import report_muse_population as audit
from _confirmation import ENROLLMENT_INPUTS
from _muse_pair import encode, sha256
from muse_window_records import MODEL, responses, write


@pytest.mark.parametrize(
    ("family", "key", "expected"),
    [
        ("gsm8k", "test.jsonl/10", "End your response with #### followed by a space and the numeric answer."),
        ("bbh", "multistep_arithmetic_two.json/0", "Return only the final integer."),
        (
            "bbh",
            "tracking_shuffled_objects_seven_objects.json/1",
            "Return only the letter of the correct option enclosed in parentheses.",
        ),
        (
            "bbh",
            "logical_deduction_seven_objects.json/2",
            "Return only the letter of the correct option enclosed in parentheses.",
        ),
    ],
)
def test_reasoning_wrappers(family, key, expected):
    assert runner.task_text(family, key, "original") == expected + "\n\noriginal"


@pytest.mark.parametrize("family", ["humaneval", "mbpp", "bigcodebench"])
def test_coding_wrappers_match_development_delivery(family):
    text = runner.task_text(family, "task", "original")
    assert text == json.loads(runner.coding.request("original", "", {}))["messages"][0]["content"]


@pytest.fixture
def study(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Namespace:
    rows = [
        (family, str(n), " ".join(f"{family}{n}word{i}" for i in range(24)))
        for family in ("ifeval", "humaneval")
        for n in range(7)
    ]
    return make_study(tmp_path, monkeypatch, rows, {"humaneval": 5, "ifeval": 3})


def make_study(tmp_path, monkeypatch, rows, counts):
    monkeypatch.setattr(paired, "MODEL_SHA256", sha256(MODEL.encode()))
    monkeypatch.setattr(audit, "population", lambda args: iter(rows))
    monkeypatch.setattr(audit, "development_content", lambda: {})
    monkeypatch.setattr(audit, "reserved_ids", lambda known: set())
    args = Namespace(
        action="freeze",
        enrollment=None,
        withhold=None,
        directory=tmp_path / "requests",
        plan=tmp_path / "plan",
        check=tmp_path / "draw",
        subject=tmp_path / "subject",
        guides=tmp_path,
        manifest=[],
        after="2025-12-31T23:59:59+00:00",
        study_sha256=None,
        responses=None,
        outcomes=None,
        records_sha256=None,
        bigcodebench=tmp_path / "dataset",
        bigcodebench_runtime=None,
        bigcodebench_assets=None,
        bigcodebench_evidence=None,
        evalplus=tmp_path,
        evalplus_grades=None,
        evalplus_runtime=None,
        grade_windows=None,
        require_evalplus_grader=False,
        require_reasoning_grader=False,
        require_ifeval_grader=False,
        ifeval=tmp_path,
        ifeval_python=Path("python"),
        ifeval_tokenizers=tmp_path,
        reasoning=tmp_path,
    )
    frame, pools = sampling.sampling_frame(rows, [])
    plan = dict(
        schema_version=1,
        frame_sha256=frame["frame_sha256"],
        seed_sha256=sha256(b"example"),
        counts=counts,
    )
    write(args.plan, plan)
    sample = sampling.draw(plan, frame, pools)
    digest = write(args.check, sample)
    subject = write(args.subject, dict(model=MODEL, profile_revision="private-revision"))
    for study in sample["studies"]:
        family = study["benchmark"]
        guide = ("private procedure for " + family).encode()
        (tmp_path / (family + ".md")).write_bytes(guide)
        record = {k: sha256(encode([k, family])) for k in ENROLLMENT_INPUTS}
        scorer = {"ifeval": runner.writing, "humaneval": runner.python_grader, "mbpp": runner.python_grader}.get(
            family, runner.grader
        )
        if family == "bigcodebench":
            scorer = runner.libraries
        record.update(
            grader_sha256=scorer.grader_sha256(),
            subject_sha256=subject,
            guidance_sha256=sha256(guide),
            settings_sha256=sha256(encode(paired.options(MODEL))),
        )
        path = tmp_path / family
        write(path, {**record, **{k: study[k] for k in ("pairs", "source_sha256", "benchmark")}})
        args.manifest.append(path)
    args.expect_batch, _ = sampling.check_batch(sample["studies"], digest, args.manifest)
    return args


def collect(args: Namespace) -> None:
    result = runner.execute(args)
    assert result["blocks"] == 3 and result["requests"] == 16 and "records_sha256" not in result
    args.study_sha256 = result["study_sha256"]
    args.action = "verify"
    assert runner.execute(args) == result
    args.action = "audit"
    args.responses = args.directory.parent / "responses"
    for index, key in enumerate(("0001", "0002", "0003")):
        responses(args.responses / key, json.loads((args.directory / key / "plan.json").read_bytes()), index)


@pytest.fixture
def registration_batch(tmp_path, monkeypatch):
    rows = [
        (family, f"{source}/{n}", " ".join(f"{family}{n}word{i}" for i in range(24)))
        for family, source in (("gsm8k", "test.jsonl"), ("bbh", "multistep_arithmetic_two.json"))
        for n in range(6)
    ]
    return make_study(tmp_path, monkeypatch, rows, {"gsm8k": 5, "bbh": 3})


def test_enrollment_requires_a_verified_schedule_and_the_entire_batch(registration_batch, monkeypatch, capsys):
    study = registration_batch
    monkeypatch.setattr(confirmation, "ENROLLMENTS", {})
    study.study_sha256 = runner.execute(study)["study_sha256"]
    study.action = "verify"
    command = arguments(study)
    assert runner.main([*command, "--enrollment", "require"]) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}
    assert runner.main([*command, "--enrollment", "propose"]) == 0
    proposal = json.loads(capsys.readouterr().out)
    drafts = [json.loads(path.read_bytes()) for path in study.manifest]
    expected = {
        row["plan_sha256"]: confirmation.enrollment_digest(dict(row, study_sha256=study.study_sha256)) for row in drafts
    }
    assert proposal["enrollments"] == expected
    assert not proposal["registered"] and proposal["confirmation_tasks"] == 0
    assert not confirmation.ENROLLMENTS and not study.responses
    assert all(row["pairs"][0]["task_sha256"] not in str(proposal) for row in drafts)
    assert not any(word in str(proposal) for word in ("private", "word0", str(study.directory)))
    first, second = expected
    confirmation.ENROLLMENTS[first] = expected[first]
    for mode in ("propose", "require"):
        assert runner.main([*command, "--enrollment", mode]) == 1
        assert json.loads(capsys.readouterr().out) == {"ok": False}
    confirmation.ENROLLMENTS[second] = expected[second]
    assert runner.main([*command, "--enrollment", "require"]) == 0
    assert json.loads(capsys.readouterr().out) == dict(proposal, registered=True)
    (study.directory / "0002" / "001.request.json").write_bytes(b"changed")
    for mode in ("propose", "require"):
        assert runner.main([*command, "--enrollment", mode]) == 1
        assert json.loads(capsys.readouterr().out) == {"ok": False}


@pytest.mark.parametrize(
    ("family", "scorer", "error"),
    [
        ("bbh", runner.grader, "different grader"),
        ("ifeval", runner.writing, "different grader"),
        ("humaneval", runner.python_grader, "different grader"),
        ("bigcodebench", runner.libraries, "Missing controls"),
    ],
)
def test_enrollment_rechecks_graders_before_returning_pins(tmp_path, monkeypatch, family, scorer, error):
    prompt = " ".join(f"term{i}" for i in range(24))
    key = "multistep_arithmetic_two.json/0" if family == "bbh" else "0"
    args = make_study(tmp_path, monkeypatch, [(family, key, prompt)], {family: 1})
    monkeypatch.setattr(scorer, "grader_sha256", lambda: sha256(b"changed"))
    args.study_sha256 = runner.execute(args)["study_sha256"]
    args.action = "verify"
    args.enrollment = "propose"
    with pytest.raises(ValueError, match=error):
        runner.execute(args)


def test_different_valid_freeze_cannot_reuse_registration(registration_batch, monkeypatch):
    study = registration_batch
    study.study_sha256 = runner.execute(study)["study_sha256"]
    study.action = "verify"
    study.enrollment = "propose"
    monkeypatch.setattr(confirmation, "ENROLLMENTS", runner.execute(study)["enrollments"])
    study.directory = study.directory.with_name("later")
    study.after = "2026-01-01T01:00:00+00:00"
    study.action, study.enrollment, study.study_sha256 = "freeze", None, None
    study.study_sha256 = runner.execute(study)["study_sha256"]
    study.action = "verify"
    for mode in (None, "propose", "require"):
        study.enrollment = mode
        with pytest.raises(ValueError, match="preregistration"):
            runner.execute(study)


def test_registered_score_rejects_replaced_request_schedule(reasoning_batch, monkeypatch):
    args = reasoning_batch
    plan = json.loads(args.manifest[0].read_bytes())["plan_sha256"]
    monkeypatch.setattr(confirmation, "ENROLLMENTS", {plan: "0" * 64})
    with pytest.raises(ValueError, match="preregistration"):
        runner.execute(args)
    assert not args.outcomes.exists()


def test_enrollment_mode_never_applies_to_freeze(study):
    study.enrollment = "propose"
    with pytest.raises(ValueError, match="Invalid mode"):
        runner.execute(study)
    assert not study.directory.exists()


def test_publisher_messages_replay_without_scores_or_location(study, capsys):
    collect(study)
    if os.name != "nt":
        assert study.directory.stat().st_mode & 0o077 == 0
    sample = json.loads(study.check.read_bytes())
    all_slots = []
    for key in ("0001", "0002", "0003"):
        folder = study.directory / key
        plan = json.loads((folder / "plan.json").read_bytes())
        assert not plan["available_tools"] and plan["batch_sha256"] == study.expect_batch
        for slot in plan["schedule"]:
            body = (folder / f"{slot['position']:03}.request.json").read_bytes()
            assert sha256(body) == slot["request_sha256"]
            all_slots.append((slot["task_id"], slot["condition"], json.loads(body)))
    for group in sample["studies"]:
        family = group["benchmark"]
        prompts = {
            audit.publisher_digest(family, str(n)): " ".join(f"{family}{n}word{i}" for i in range(24)) for n in range(7)
        }
        for pair, first in zip(group["pairs"], group["first"], strict=True):
            task = pair["publisher_id_sha256"]
            baseline = prompts[task]
            if family == "humaneval":
                baseline = runner.coding.PREFIX + baseline
            for arm in (first, "default" if first == "collection" else "collection"):
                text = (f"private procedure for {family}\n\n" if arm == "collection" else "") + baseline
                assert all_slots.pop(0) == (
                    task,
                    arm,
                    dict(paired.options(MODEL), messages=[{"role": "user", "content": text}]),
                )
    assert not all_slots
    result = runner.execute(study)
    assert len(result["records_sha256"]) == 64 and not result["server_reset_verified"]
    assert result["confirmation_tasks"] == 0 and "private" not in str(result)
    args = arguments(study)
    assert runner.main(args) == 0
    assert json.loads(capsys.readouterr().out) == dict(ok=True, **result)
    (study.responses / "0001" / "001.response.json").unlink()
    assert runner.main(args) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}


def arguments(study):
    args = [
        study.action,
        "--evalplus",
        "a",
        "--reasoning",
        str(study.reasoning),
        "--ifeval",
        str(study.ifeval),
        "--ifeval-tokenizers",
        str(study.ifeval_tokenizers),
        "--bigcodebench",
        "d",
        "--json",
    ]
    for field in (
        "plan",
        "check",
        "subject",
        "guides",
        "directory",
        "after",
        "expect_batch",
        "responses",
        "study_sha256",
    ):
        if getattr(study, field) is not None:
            args.extend(["--" + field.replace("_", "-"), str(getattr(study, field))])
    for manifest in reversed(study.manifest):
        args.extend(["--manifest", str(manifest)])
    if study.records_sha256 is not None:
        args.extend(["--records-sha256", study.records_sha256])
    if study.outcomes is not None:
        args.extend(["--outcomes", str(study.outcomes)])
    return args


@pytest.mark.parametrize(
    "change",
    [
        "setting",
        "model",
        "guide",
        "protocol",
        "after",
        "boundary",
        "subject",
        "existing",
        "checkout",
        "draw",
        "baseline",
        "foreign",
        "empty",
    ],
)
def test_unreviewed_inputs_never_publish_windows(study, change):
    path = study.manifest[0]
    draft = json.loads(path.read_bytes())
    if change in {"setting", "model", "protocol", "baseline", "foreign", "empty"}:
        if change in {"baseline", "foreign", "empty"}:
            guide = study.guides / "humaneval.md"
            guide.write_bytes({"baseline": b"humaneval", "foreign": b"ifeval", "empty": "\u2003".encode()}[change])
            draft["guidance_sha256"] = sha256(guide.read_bytes())
        else:
            field = {"setting": "settings_sha256", "model": "subject_sha256", "protocol": "plan_sha256"}[change]
            draft[field] = sha256(b"different")
        write(path, draft)
        if change == "model":
            other = study.manifest[1]
            write(other, {**json.loads(other.read_bytes()), "subject_sha256": draft["subject_sha256"]})
        if change != "protocol":
            sample = json.loads(study.check.read_bytes())
            study.expect_batch, _ = sampling.check_batch(sample["studies"], sha256(encode(sample)), study.manifest)
    elif change == "after":
        study.after = "2026-01-01"
    elif change == "boundary":
        study.study_sha256 = "unexpected"
    elif change == "guide":
        (study.guides / "ifeval.md").write_bytes(b"replacement")
    elif change == "subject":
        write(study.subject, dict(model="other", profile_revision="private-revision"))
    elif change == "existing":
        study.directory.mkdir()
    elif change == "checkout":
        study.directory = runner.ROOT / "unwanted"
    else:
        sample = json.loads(study.check.read_bytes())
        sample["studies"][0]["first"] = ["default"] * 5
        write(study.check, sample)
    with pytest.raises((ValueError, FileExistsError)):
        runner.execute(study)
    assert not study.directory.exists() or not list(study.directory.iterdir())


@pytest.mark.parametrize(
    "change",
    [
        "order",
        "extra",
        "missing",
        "plan",
        "trial",
        "chronology",
        "repeat",
        "revision",
        "retry",
        "unplanned",
        "study",
        "readiness",
    ],
)
def test_mixed_or_partial_replays_rejected(study, change):
    collect(study)
    window = study.directory / "0001"
    records = study.responses / "0002"
    if change == "order":
        (window / "001.request.json").write_bytes((window / "002.request.json").read_bytes())
    elif change == "extra":
        (window / "009.request.json").touch()
    elif change == "missing":
        (records / "002.attempt.json").unlink()
    elif change == "plan":
        (window / "plan.json").write_bytes(b"{}")
    elif change == "retry":
        (records / "002.retry").touch()
    elif change == "unplanned":
        (study.responses / "0004").mkdir()
    elif change == "study":
        study.study_sha256 = sha256(b"other")
    elif change == "readiness":
        (records / "000.response.json").unlink()
    elif change == "repeat":
        raw = json.loads((records / "001.response.json").read_bytes())
        digest = write(records / "001.response.json", {**raw, "id": "private-0-1"})
        meta = records / "001.meta.json"
        write(meta, {**json.loads(meta.read_bytes()), "response_sha256": digest})
    else:
        for index in range(3):
            meta = records / f"{index:03}.meta.json"
            row = json.loads(meta.read_bytes())
            if change == "trial":
                row["run_id"] = "run-0"
            elif change == "revision":
                row["profile_revision"] = "other"
            else:
                row["start"] = row["start"].replace("00:02:", "00:00:")
                row["end"] = row["end"].replace("00:02:", "00:00:")
            write(meta, row)
            attempt = records / f"{index:03}.attempt.json"
            write(attempt, {k: row[k] for k in json.loads(attempt.read_bytes())})
    with pytest.raises((ValueError, FileNotFoundError)):
        runner.execute(study)


def replace_answer(folder, n, answer, finish="stop"):
    response = folder / f"{n:03}.response.json"
    meta = folder / f"{n:03}.meta.json"
    record = json.loads(response.read_bytes())
    choice = record["choices"][0]
    choice["message"]["content"] = answer
    choice["finish_reason"] = finish
    digest = write(response, record)
    write(meta, {**json.loads(meta.read_bytes()), "response_sha256": digest})


@pytest.fixture
def reasoning_batch(tmp_path, monkeypatch):
    def prompt(k):
        return " ".join(f"task{k}term{i}" for i in range(24))

    data = {}
    rows = [("ifeval", "unused", prompt(0))]
    answers = {}
    gsm = []
    for i in range(5):
        row = dict(question=prompt(i + 1), answer=f"private proof\n#### {1200 + i}")
        gsm.append(encode(row))
        key = f"test.jsonl/{i}"
        rows.append(("gsm8k", key, row["question"]))
        correct = f"#### 1,20{i}"
        wrong = "#### 4\n" + correct
        answers[audit.publisher_digest("gsm8k", key)] = {
            "default": correct if i in (0, 2) else wrong,
            "collection": correct if i in (0, 1, 4) else wrong,
        }
    raw = b"\n".join(gsm)
    (tmp_path / "test.jsonl").write_bytes(raw)
    data["test.jsonl"] = sha256(raw)
    for i, (name, target) in enumerate(zip(list(runner.reasoning.DATA)[1:], ["(B)", "-34", "(F)"], strict=True)):
        row = dict(input=prompt(6 + i), target=target)
        data[name] = write(tmp_path / name, {"examples": [row]})
        rows.append(("bbh", name + "/0", row["input"]))
        answers[audit.publisher_digest("bbh", name + "/0")] = {
            "default": target if i == 0 else target + ".",
            "collection": "answer " + target if i == 0 else " " + target + "\n",
        }
    monkeypatch.setattr(runner.reasoning, "DATA", data)
    args = make_study(tmp_path, monkeypatch, rows, {"gsm8k": 5, "bbh": 3, "ifeval": 1})
    args.require_reasoning_grader = True
    args.study_sha256 = runner.execute(args)["study_sha256"]
    args.action = "audit"
    args.responses = tmp_path / "runs"
    for i, key in enumerate(sorted(json.loads((args.directory / "study.json").read_bytes()))):
        plan = json.loads((args.directory / key / "plan.json").read_bytes())
        folder = args.responses / key
        responses(folder, plan, i)
        for slot in plan["schedule"]:
            if slot["task_id"] in answers:
                text = answers[slot["task_id"]][slot["condition"]]
                if slot["task_id"] == audit.publisher_digest("gsm8k", "test.jsonl/3"):
                    replace_answer(folder, slot["position"], None, "length")
                else:
                    replace_answer(folder, slot["position"], text)
    args.records_sha256 = runner.execute(args)["records_sha256"]
    args.action = "score-reasoning"
    args.outcomes = tmp_path / "outcomes"
    return args


def test_preflight_refuses_non_reasoning_draw_before_writing(study, capsys):
    assert runner.main([*arguments(study), "--require-reasoning-grader"]) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}
    assert not study.directory.exists()


def test_one_batch_produces_disjoint_study_receipts(reasoning_batch, monkeypatch, tmp_path):
    args = reasoning_batch
    monkeypatch.setattr(confirmation, "ROOT", tmp_path)
    monkeypatch.setattr(confirmation, "REVIEWS", {})
    monkeypatch.setattr(confirmation, "ENROLLMENTS", {})
    for path in args.manifest:
        draft = json.loads(path.read_bytes())
        confirmation.ENROLLMENTS[draft["plan_sha256"]] = confirmation.enrollment_digest(
            dict(draft, study_sha256=args.study_sha256)
        )

    report = runner.execute(args)
    studies = json.loads(args.outcomes.read_bytes())["studies"]
    assert report["confirmation_tasks"] == confirmation.coverage()["distinct_tasks"] == 0
    for name, result in studies.items():
        assert "scope" not in result and "conditions" not in result
        receipt = dict(result, scope="muse_publisher_confirmation", conditions=["default", "collection"])
        filename = f"{name}.json"
        confirmation.REVIEWS[filename] = (name, write(tmp_path / filename, receipt))
    coverage = confirmation.coverage()
    assert coverage["distinct_tasks"] == 8 and coverage["pending_studies"] == 1
    assert not coverage["breadth_met"]
    assert [row["benchmark"] for row in coverage["results"]] == ["bbh", "gsm8k"]
    for row in coverage["results"]:
        assert row["plan_sha256"] == studies[row["benchmark"]]["plan_sha256"]
        for key in ("measured_pairs", "percent", "delta_pp", "wins", "losses", "ties"):
            assert row[key] == report["scores"][row["benchmark"]]["overall"][key]


def test_replay_preserves_paired_outcomes_without_disclosing_messages(reasoning_batch, capsys):
    args = reasoning_batch
    assert runner.main(arguments(args)) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["unscored_pairs"] == {"ifeval": 1}
    assert report["confirmation_tasks"] == 0 and not report["server_reset_verified"]
    assert report["pairs"] == 9 and set(report["scores"]) == {"bbh", "gsm8k"}
    math = report["scores"]["gsm8k"]
    exact = math["overall"]
    assert exact["percent"] == {"default": 40, "collection": 60}
    assert (exact["wins"], exact["losses"], exact["ties"], exact["unresolved"]) == (2, 1, 2, 0)
    assert exact["delta_pp"] == 20
    assert sorted(group["measured_pairs"] for group in math["by_first"].values()) == [2, 3]
    assert all(usage == dict(truncated=1, prompt_tokens=100, generated_tokens=10) for usage in math["usage"].values())
    logic = report["scores"]["bbh"]
    assert logic["overall"]["percent"] == {"default": 33.33, "collection": 66.67}
    assert {name: result["delta_pp"] for name, result in logic["groups"].items()} == {
        "BBH deduction": -100,
        "BBH arithmetic": 100,
        "BBH object tracking": 100,
    }
    raw = args.outcomes.read_bytes()
    assert sha256(raw) == report["outcomes_sha256"]
    if os.name != "nt":
        assert args.outcomes.stat().st_mode & 0o077 == 0
    private = json.loads(raw)
    assert private["scope"] == "reasoning_replay" and private["records_sha256"] == args.records_sha256
    assert set(private["studies"]) == {"gsm8k", "bbh"}
    for path in args.manifest:
        draft = json.loads(path.read_bytes())
        if draft["benchmark"] == "ifeval":
            continue
        measured = private["studies"][draft["benchmark"]]
        assert measured.pop("batch_records_sha256") == args.records_sha256
        assert measured.pop("study_sha256") == args.study_sha256
        windows = []
        identities = []
        for key in sorted(json.loads((args.directory / "study.json").read_bytes())):
            plan = json.loads((args.directory / key / "plan.json").read_bytes())
            if plan["benchmark"] == draft["benchmark"]:
                records = [json.loads(p.read_bytes()) for p in sorted((args.responses / key).glob("*.meta.json"))]
                windows.append(sha256(encode(records)))
                replies = sorted((args.responses / key).glob("*.response.json"))
                identifiers = [json.loads(p.read_bytes())["id"] for p in replies]
                run_id = records[0]["run_id"]
                identities.append(
                    [sha256(encode(["run", run_id])), *(sha256(encode(["response", i])) for i in identifiers)]
                )
                for value in [run_id, *identifiers]:
                    assert encode(value) not in raw
        assert measured.pop("window_records_sha256") == windows
        assert measured.pop("window_ids_sha256") == identities
        assert measured.pop("records_sha256") == sha256(encode([windows, identities]))
        for pair in measured["pairs"]:
            assert type(pair.pop("default")) is bool and type(pair.pop("collection")) is bool
        assert draft == measured
        assert draft["pairs"][0]["publisher_id_sha256"] not in str(report)
    for marker in (b"private", b"####", b"task1term", str(args.directory).encode()):
        assert marker not in raw and marker not in encode(report)
    with pytest.raises(FileExistsError):
        runner.execute(args)
    assert args.outcomes.read_bytes() == raw
    args.outcomes = None
    assert runner.execute(args)["outcomes_sha256"] == report["outcomes_sha256"]


@pytest.mark.parametrize(
    "change",
    ["no_digest", "foreign", "after_audit", "other_suite", "grader", "source", "within_evidence", "during_replay"],
)
def test_scoring_rejects_drift_before_writing(reasoning_batch, change, monkeypatch, capsys):
    args = reasoning_batch
    if change == "no_digest":
        args.records_sha256 = None
    elif change == "foreign":
        args.records_sha256 = sha256(b"unrelated")
    elif change == "after_audit":
        replace_answer(args.responses / "0001", 1, "a replacement")
    elif change == "other_suite":
        (args.responses / "0004" / "001.attempt.json").unlink()
    elif change == "grader":
        monkeypatch.setattr(runner.grader, "grader_sha256", lambda: sha256(b"changed"))
    elif change == "source":
        (args.reasoning / "test.jsonl").write_bytes(b"{}")
    elif change == "within_evidence":
        args.outcomes = args.responses / "0001" / "new"
    else:
        original = runner.audit_windows

        def changed(*inputs):
            audit_result = original(*inputs)
            replace_answer(args.responses / "0002", 2, "changed after verification")
            return audit_result

        monkeypatch.setattr(runner, "audit_windows", changed)
    assert runner.main(arguments(args)) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}
    assert not args.outcomes.exists()


@pytest.fixture
def writing_batch(study, monkeypatch):
    collect(study)
    plan = json.loads((study.directory / "0003/plan.json").read_bytes())
    assert plan["benchmark"] == "ifeval"
    lengths = {}
    for slot in plan["schedule"]:
        length = slot["pair"]
        lengths[slot["task_id"]] = {"instruction_id_list": ["check"] * length}
        blank = length == 3 and slot["condition"] == "collection"
        answer = None if blank else "private-" + slot["condition"]
        replace_answer(study.responses / "0003", slot["position"], answer, "length" if blank else "stop")
    monkeypatch.setattr(runner.writing, "_frame", lambda assets: lengths)
    study.records_sha256 = runner.execute(study)["records_sha256"]
    study.outcomes = study.directory.parent / "private-results"
    study.action = "score-ifeval"
    return study, lengths


def test_native_replay_preserves_prompt_and_instruction_denominators(writing_batch, monkeypatch, capsys):
    args, lengths = writing_batch

    def native(cmd, *, input, **options):
        assert "-I" in cmd and "private-" not in str(cmd) and options["check"]
        grades = []
        calls = json.loads(input)["calls"]
        assert len(calls) == 6
        for key, text in calls:
            size = len(lengths[key]["instruction_id_list"])
            passed = size if text == "private-default" else size * int(bool(text))
            bits = [i < passed for i in range(size)]
            errors = int(size == 2 and text == "private-default")
            grades.append(dict(binding=sha256(encode([key, text])), bits=bits, detector_errors=errors))
        return Namespace(stdout=encode(grades))

    monkeypatch.setattr(runner.writing.subprocess, "run", native)
    assert runner.main(arguments(args)) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["unscored_pairs"] == {"humaneval": 5} and report["confirmation_tasks"] == 0
    result = report["scores"]["ifeval"]
    assert result["overall"]["percent"] == {"default": 100, "collection": 66.67}
    assert sorted(group["measured_pairs"] for group in result["by_first"].values()) == [1, 2]
    assert result["usage"]["collection"]["truncated"] == 1
    assert result["strict_instruction"] == dict(
        counts=dict(default=6, collection=3),
        assigned_per_condition=6,
        percent=dict(default=100, collection=50),
        delta_pp=-50,
    )
    assert result["language_detection"]["default"] == dict(exceptions=1, affected_prompts=1, affected_passes=1)
    raw = args.outcomes.read_bytes()
    assert sha256(raw) == report["outcomes_sha256"] and b"private-" not in raw + encode(report)
    outcomes = json.loads(raw)
    assert outcomes["scope"] == "ifeval_replay"
    assert [row["collection"] for row in outcomes["studies"]["ifeval"]["pairs"]] == [True, True, False]


@pytest.mark.parametrize("change", ["other_suite", "bytes", "binding", "count", "type", "errors", "timeout"])
def test_writing_replay_rejects_incomplete_or_invalid_grades(writing_batch, change, monkeypatch, capsys):
    args, lengths = writing_batch
    if change == "other_suite":
        (args.responses / "0001/001.attempt.json").unlink()
    if change == "bytes":
        audit_all = runner.audit_windows

        def changed(*inputs):
            result = audit_all(*inputs)
            replace_answer(args.responses / "0003", 1, "changed")
            return result

        monkeypatch.setattr(runner, "audit_windows", changed)

    def invalid(cmd, *, input, **options):
        assert change not in {"other_suite", "bytes"}
        if change == "timeout":
            raise runner.writing.subprocess.TimeoutExpired(cmd, 300)
        grades: list[dict[str, Any]] = [
            dict(
                binding=sha256(encode(call)),
                bits=[False] * len(lengths[call[0]]["instruction_id_list"]),
                detector_errors=0,
            )
            for call in json.loads(input)["calls"]
        ]
        if change == "binding":
            grades.reverse()
        elif change == "count":
            grades[-1]["bits"].pop()
        elif change == "type":
            grades[0]["bits"][0] = 0
        else:
            grades[0]["detector_errors"] = 1
        return Namespace(stdout=encode(grades))

    monkeypatch.setattr(runner.writing.subprocess, "run", invalid)
    assert runner.main(arguments(args)) == 1
    assert capsys.readouterr().out.strip() == '{"ok":false}'
    assert not args.outcomes.exists()


def test_writing_requires_reviewed_grader_before_freeze(study, monkeypatch):
    study.require_ifeval_grader = True
    monkeypatch.setattr(runner.writing, "grader_sha256", lambda: sha256(b"changed"))
    with pytest.raises(ValueError, match="different grader"):
        runner.execute(study)
    assert not study.directory.exists()


@pytest.fixture
def python_batch(study, monkeypatch):
    """Use the real capture and replay path with small stand-ins for the two container entrypoints."""
    grader = runner.python_grader
    pilot, extraction = grader.evaluator, grader.extraction
    root = study.directory.parent
    monkeypatch.setattr(pilot, "ROOT", root)
    for pins in (pilot.WHEELS, extraction.PARSERS):
        for name in pins:
            (root / name).write_bytes(name.encode())
            monkeypatch.setitem(pins, name, sha256(name.encode()))
    tasks = {
        audit.publisher_digest("humaneval", str(n)): dict(
            task_id=f"HumanEval/{n}", entry_point="f", base_input=[1], plus_input=[2]
        )
        for n in range(7)
    }
    monkeypatch.setattr(grader, "_tasks", lambda assets: tasks)
    study.require_evalplus_grader = True
    collect(study)
    for window in ("0001", "0002"):
        plan = json.loads((study.directory / window / "plan.json").read_bytes())
        for slot in plan["schedule"]:
            n = slot["position"]
            answer = "wrapped" if slot["condition"] == "collection" else "incorrect"
            replace_answer(study.responses / window, n, answer)

    def capture(folder, files, raw, extracting):
        label, script, limits = (
            ("extract", "extract.py", extraction.LIMITS)
            if extracting
            else ("evaluate", "worker.py", pilot.TRANSFER_LIMITS)
        )
        identity = sha256(str(folder).encode())
        process = dict(job_active_processes_after_cleanup=0, termination_reason=None, exit_code=0)
        client = folder / "client"
        packet = folder / "packet"
        client.mkdir(parents=True)
        packet.mkdir()
        write(
            folder / "lease.json",
            dict(container_id=identity, stage="closed", image_id=pilot.IMAGE_ID, resources=asdict(limits)),
        )
        write(client / "processes.json", [dict(argv=[identity, "/tmp/benchmark-inputs/" + script], process=process)])
        write(packet / "process.json", dict(argv=[identity], process=process))
        ack = grader.packet_identity(files)
        write(packet / "stdout.native", ack)
        (client / f"001-{label}.stdout.native").write_bytes(raw)
        return ack["sha256"]

    def extract(assets, runtime, folder, entries, problems):
        files = extraction.extraction_files(assets, entries, problems)
        values = [entry["solution"].replace("wrapped", "correct") for entry in entries]
        packet = capture(folder, files, encode(values), True)
        records = []
        for n, (entry, text) in enumerate(zip(entries, values, strict=True), 1):
            (folder / f"{n:02}.py").write_bytes(text.encode())
            records.append(
                dict(
                    position=n,
                    task_id=entry["task_id"],
                    original_sha256=sha256(entry["solution"].encode()),
                    solution_sha256=sha256(text.encode()),
                )
            )
        write(
            folder / "extraction.json",
            dict(packet_sha256=packet, native_sha256=sha256(encode(values)), records=records),
        )
        return records

    def execute(runtime, folder, files, *, cohort):
        task = json.loads(files["problem.json"])
        status = "pass" if files["solution.py"] == b"correct" else "timeout"
        raw = encode(dict(task_id=task["task_id"], cases=dict(base=1, plus=1), base="pass", plus=status))
        return capture(folder, files, raw, False), raw

    monkeypatch.setattr(extraction, "extract_tasks", extract)
    monkeypatch.setattr(pilot, "run_worker", execute)
    study.records_sha256 = runner.execute(study)["records_sha256"]
    study.evalplus_grades = root / ".venv/grades"
    study.action = "grade-evalplus"
    study.grade_windows = ["0001", "0002"]
    study.evalplus_runtime = root / "runtime"
    return study


def offline(study):
    study.evalplus_runtime = study.grade_windows = None
    study.action = "score-evalplus"
    study.outcomes = study.directory.parent / "outcomes.json"


def test_evalplus_separates_raw_extracted_and_base_results(python_batch, monkeypatch):
    args = python_batch
    args.grade_windows = ["0002"]
    report = runner.execute(args)
    assert report["graded_responses"] == 2 and "scores" not in report
    with pytest.raises(ValueError, match="new EvalPlus windows"):
        runner.execute(args)
    offline(args)
    with pytest.raises(ValueError, match="Incomplete EvalPlus evidence"):
        runner.execute(args)
    args.action, args.outcomes = "grade-evalplus", None
    args.grade_windows, args.evalplus_runtime = ["0001"], args.evalplus / "runtime"
    assert runner.execute(args)["graded_responses"] == 8
    offline(args)
    monkeypatch.setattr(
        runner.python_grader.evaluator, "run_worker", lambda *a, **k: pytest.fail("unexpected execution")
    )
    result = runner.execute(args)
    assert result["confirmation_tasks"] == 0 and result["unscored_pairs"] == {"ifeval": 3}
    scores = result["scores"]["humaneval"]
    assert scores["overall"]["wins"] == 5
    assert scores["secondary"]["raw"]["collection"] == 0
    assert scores["secondary"]["extracted_base"]["default"] == 5
    assert scores["usage"]["collection"]["raw_timeout"] == 5
    assert scores["usage"]["collection"]["extracted_timeout"] == 0
    assert scores["assigned_cases_per_condition"] == dict(base=5, plus=5, without_additional_cases=0)
    assert sum(item["measured_pairs"] for item in scores["by_first"].values()) == 5
    payload = args.outcomes.read_bytes()
    assert sha256(payload) == result["outcomes_sha256"] and b"wrapped" not in payload + encode(result)
    assert all(row["collection"] and not row["default"] for row in json.loads(payload)["studies"]["humaneval"]["pairs"])


@pytest.mark.parametrize("change", ["foreign", "duplicate", "other_suite", "records", "runtime", "path", "grader"])
def test_evalplus_invalid_capture_cannot_create_output(python_batch, change, monkeypatch):
    args = python_batch
    if change == "foreign":
        args.grade_windows = ["0001", "0003"]
    elif change == "duplicate":
        args.grade_windows = ["0001", "0001"]
    elif change == "other_suite":
        (args.responses / "0003/001.attempt.json").unlink()
    elif change == "records":
        args.records_sha256 = sha256(b"foreign")
    elif change == "runtime":
        args.evalplus_runtime = None
    elif change == "path":
        args.evalplus_grades = args.directory.parent / "external"
    else:
        monkeypatch.setattr(runner.python_grader, "grader_sha256", lambda: sha256(b"changed"))
    with pytest.raises((ValueError, OSError)):
        runner.execute(args)
    assert not args.evalplus_grades.exists()


@pytest.mark.parametrize(
    "change", ["packet", "lease", "stage", "worker", "native", "extract", "swapped", "seal", "child", "reused"]
)
def test_evalplus_rechecks_native_evidence_before_output(python_batch, change):
    args = python_batch
    runner.execute(args)
    offline(args)
    folder = args.evalplus_grades / "0002"
    raw = folder / "001/raw"

    def edit(path, **fields):
        write(path, {**json.loads(path.read_bytes()), **fields})

    if change == "packet":
        edit(raw / "packet/stdout.native", bytes=1)
    elif change == "lease":
        edit(raw / "lease.json", image_id="other")
    elif change == "stage":
        edit(folder / "extraction/lease.json", stage="started")
    elif change == "worker":
        edit(raw / "grade.json", worker_sha256=sha256(b"other"))
    elif change == "native":
        (raw / "client/001-evaluate.stdout.native").write_bytes(b"{}")
    elif change == "extract":
        (folder / "extraction/01.py").write_bytes(b"replacement")
    elif change == "swapped":
        left, right = raw / "grade.json", folder / "002/raw/grade.json"
        left.write_bytes(right.read_bytes())
    elif change == "seal":
        edit(folder / "window.json", records_sha256=sha256(b"new"))
    elif change == "child":
        path = raw / "packet/process.json"
        data = json.loads(path.read_bytes())
        data["process"]["job_active_processes_after_cleanup"] = 1
        write(path, data)
    else:
        edit(
            raw / "lease.json", container_id=json.loads((folder / "extraction/lease.json").read_bytes())["container_id"]
        )
    with pytest.raises(ValueError):
        runner.execute(args)
    assert not args.outcomes.exists()


@pytest.fixture
def library_controls(tmp_path, monkeypatch):
    """Keep replay real. Stand in only for Parquet projection, wheels and the container launch."""
    library = runner.libraries
    backend = library.native
    rows = [
        (f, str(n), " ".join(f"{f}{n}word{i}" for i in range(24))) for f in ("bigcodebench", "ifeval") for n in range(7)
    ]
    args = make_study(tmp_path, monkeypatch, rows, {"bigcodebench": 5, "ifeval": 3})
    monkeypatch.setattr(backend, "ROOT", tmp_path)
    monkeypatch.setattr(library, "_wheels", lambda assets: {})
    monkeypatch.setattr(
        library, "candidates", lambda path: {audit.publisher_digest("bigcodebench", str(i)): str(i) for i in range(7)}
    )

    def read(path, columns, ids):
        return [
            dict(
                task_id=i,
                complete_prompt="original",
                canonical_solution="reference",
                entry_point="f",
                test="class TestCases:\n    def test_one(self): pass",
            )
            for i in ids
        ]

    monkeypatch.setattr(library, "_read", read)
    args.bigcodebench_evidence = tmp_path / ".venv/native"
    args.bigcodebench_assets = tmp_path
    args.bigcodebench_runtime = tmp_path / "runtime"
    args.grade_windows = ["0001", "0002"]
    args.action = "control-bigcodebench"

    def grade(assets, runtime, path, task, solution):
        worker = backend.WORKER.read_bytes()
        files = {
            "worker.py": worker,
            "module.py": solution,
            "test.json": encode({key: task[key] for key in ("task_id", "entry_point", "test")}),
        }
        identity = sha256(str(path).encode())
        status = {b"original\nreference": "pass", b"success": "pass", b"timeout": "timeout"}.get(solution, "fail")
        verdict = dict(task_id=task["task_id"], status=status, declared_tests=1, reported_issues=int(status == "fail"))
        process = dict(job_active_processes_after_cleanup=0, termination_reason=None, exit_code=0)
        client = path / "client"
        packet = path / "packet"
        client.mkdir(parents=True)
        packet.mkdir()
        write(
            path / "lease.json",
            dict(container_id=identity, stage="closed", image_id=backend.IMAGE_ID, resources=asdict(backend.LIMITS)),
        )
        write(client / "processes.json", [dict(argv=[identity, "/tmp/benchmark-inputs/worker.py"], process=process)])
        write(packet / "process.json", dict(argv=[identity], process=process))
        ack = library.packet_identity(files)
        write(packet / "stdout.native", ack)
        digest = write(client / "001-evaluate.stdout.native", verdict)
        write(
            path / "grade.json",
            dict(
                packet_sha256=ack["sha256"],
                native_sha256=digest,
                solution_sha256=sha256(solution),
                worker_sha256=sha256(worker),
                result=verdict,
            ),
        )

    monkeypatch.setattr(backend, "grade", grade)
    return args


def test_library_controls_are_required_before_freeze(library_controls):
    args = library_controls
    args.grade_windows = ["0001"]
    result = runner.execute(args)
    assert result["controlled_pairs"] == 4 and "scores" not in result
    with pytest.raises(ValueError, match="new BigCodeBench"):
        runner.execute(args)
    args.bigcodebench_runtime = args.grade_windows = None
    args.action = "freeze"
    with pytest.raises(ValueError, match="Incomplete BigCodeBench"):
        runner.execute(args)
    args.bigcodebench_evidence = args.bigcodebench_assets = None
    with pytest.raises(ValueError, match="Missing controls"):
        runner.execute(args)
    assert not args.directory.exists()


@pytest.mark.parametrize("kind", ["reference", "empty"])
def test_failed_library_control_blocks_freeze(library_controls, kind, monkeypatch):
    backend = runner.libraries.native
    replay = backend.replay

    def changed(path, task, solution):
        result = replay(path, task, solution)
        if path.name == kind:
            result["result"]["status"] = "timeout"
        return result

    monkeypatch.setattr(backend, "replay", changed)
    with pytest.raises(ValueError, match="control failed"):
        runner.execute(library_controls)
    assert not library_controls.directory.exists()


@pytest.fixture
def library_batch(library_controls):
    args = library_controls
    controls = runner.execute(args)
    assert controls["controlled_pairs"] == 5
    args.bigcodebench_runtime = args.grade_windows = None
    args.action = "freeze"
    collect(args)
    for window in ("0001", "0002"):
        plan = json.loads((args.directory / window / "plan.json").read_bytes())
        for slot in plan["schedule"]:
            guide = slot["condition"] == "collection"
            text = "success" if guide else "timeout"
            replace_answer(args.responses / window, slot["position"], text, "stop" if guide else "length")
    report = runner.execute(args)
    assert report["controls_sha256"] == controls["controls_sha256"]
    args.action = "grade-bigcodebench"
    args.records_sha256 = report["records_sha256"]
    args.bigcodebench_runtime = args.guides / "runtime"
    args.grade_windows = ["0002", "0001"]
    return args


def test_library_batches_bind_original_modules_and_all_windows(library_batch, monkeypatch):
    args = library_batch
    captured = runner.execute(args)
    assert "scores" not in captured and captured["graded_responses"] == 10
    args.bigcodebench_runtime = args.grade_windows = None
    args.action = "score-bigcodebench"
    args.outcomes = args.guides / "outcomes"
    monkeypatch.setattr(runner.libraries.native, "grade", lambda *a: pytest.fail("offline replay executed a program"))
    result = runner.execute(args)
    assert result["bigcodebench_scope"] == "complete_restricted_libraries"
    report = result["scores"]["bigcodebench"]
    assert report["overall"]["wins"] == 5 and report["overall"]["unresolved"] == 0
    assert report["declared_tests_per_condition"] == 5
    assert report["usage"]["default"]["truncated"] == report["usage"]["default"]["timeout"] == 5
    assert report["statuses"][0]["default"] == "timeout" and report["statuses"][0]["pairs"] == 5
    assert sorted(group["measured_pairs"] for group in report["by_first"].values()) == [2, 3]
    assert result["unscored_pairs"] == {"ifeval": 3} and result["confirmation_tasks"] == 0
    raw = args.outcomes.read_bytes()
    assert sha256(raw) == result["outcomes_sha256"] and b"private-" not in raw + encode(result)
    assert all(row["collection"] and not row["default"] for row in json.loads(raw)["studies"]["bigcodebench"]["pairs"])


@pytest.mark.parametrize("change", ["other_family", "control", "records", "unexpected", "module", "ack", "seal"])
def test_library_evidence_drift_cannot_produce_a_score(library_batch, change):
    args = library_batch
    root = args.bigcodebench_evidence
    if change in {"module", "ack", "seal"}:
        runner.execute(args)
        args.action = "score-bigcodebench"
        args.bigcodebench_runtime = args.grade_windows = None
        folder = root / "grades/0002"
        if change == "module":
            replace_answer(args.responses / "0002", 1, "swapped")
        elif change == "ack":
            ack = folder / "001/packet/stdout.native"
            data = json.loads(ack.read_bytes())
            write(ack, dict(data, bytes=data["bytes"] + 1))
        else:
            (folder / "window.json").write_bytes(b"{}")
    elif change == "other_family":
        (args.responses / "0003/001.attempt.json").unlink()
    elif change == "control":
        (root / "controls/0001/window.json").write_bytes(b"{}")
    elif change == "records":
        args.records_sha256 = sha256(b"foreign")
    else:
        args.grade_windows = ["0001", "0003"]
    with pytest.raises((ValueError, OSError)):
        runner.execute(args)
    if args.action == "grade-bigcodebench":
        assert not (root / "grades").exists()
