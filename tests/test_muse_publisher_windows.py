"""Exercise complete draw-to-request replay with synthetic inputs. Never contact a model."""

from __future__ import annotations

import json
import os
from argparse import Namespace
from pathlib import Path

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
    monkeypatch.setattr(paired, "MODEL_SHA256", sha256(MODEL.encode()))
    rows = [
        (family, str(n), " ".join(f"{family}{n}word{i}" for i in range(24)))
        for family in ("ifeval", "humaneval")
        for n in range(7)
    ]
    monkeypatch.setattr(audit, "population", lambda args: iter(rows))
    monkeypatch.setattr(audit, "development_content", lambda: {})
    monkeypatch.setattr(audit, "reserved_ids", lambda known: set())
    args = Namespace(
        action="freeze",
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
    )
    frame, pools = sampling.sampling_frame(rows, [])
    plan = dict(
        schema_version=1,
        frame_sha256=frame["frame_sha256"],
        seed_sha256=sha256(b"example"),
        counts={"humaneval": 5, "ifeval": 3},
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
        record.update(
            subject_sha256=subject, guidance_sha256=sha256(guide), settings_sha256=sha256(encode(paired.options(MODEL)))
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
    args = ["audit", "--evalplus", "a", "--reasoning", "b", "--ifeval", "c", "--bigcodebench", "d", "--json"]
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
        args.extend(["--" + field.replace("_", "-"), str(getattr(study, field))])
    for manifest in reversed(study.manifest):
        args.extend(["--manifest", str(manifest)])
    assert runner.main(args) == 0
    assert json.loads(capsys.readouterr().out) == dict(ok=True, **result)
    (study.responses / "0001" / "001.response.json").unlink()
    assert runner.main(args) == 1
    assert json.loads(capsys.readouterr().out) == {"ok": False}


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
