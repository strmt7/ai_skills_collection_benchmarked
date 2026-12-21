"""Verify the publication boundary of the historical development comparison."""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TRIALS = ROOT / "artifacts/agent-trials/development-v2"
PROFILE = re.compile(rb"(?i)(?:[a-z]:[\\/]+users|/(?:home|Users))[\\/]+[^\\/\s]+")
ITEM_FIELDS = {"type", "id", "status", "exit_code"}


def _check_profile(data: bytes, label: str) -> None:
    if PROFILE.search(data) or (b"\x00" in data and PROFILE.search(data.replace(b"\x00", b""))):
        pytest.fail(f"Local profile path in {label}", pytrace=False)


@pytest.mark.parametrize(
    "path",
    [
        r"Z:\Users\sample\project",
        r"Z:\\Users\\sample\\project",
        "Z:/Users/sample/project",
        "/home/sample/a",
        "/Users/sample/a",
    ],
)
def test_profile_diagnostic_omits_matched_data(path: str) -> None:
    for encoding in ("utf-8", "utf-16-le", "utf-16-be"):
        with pytest.raises(pytest.fail.Exception) as error:
            _check_profile(path.encode(encoding), "archive member")
        assert str(error.value) == "Local profile path in archive member"


def test_public_trial_evidence_excludes_local_profiles() -> None:
    archives = 0
    for path in TRIALS.rglob("*"):
        if not path.is_file():
            continue
        label = path.relative_to(TRIALS).as_posix()
        if path.suffix != ".zip":
            _check_profile(path.read_bytes(), label)
            continue
        archives += 1
        with zipfile.ZipFile(path) as archive:
            members = archive.infolist()
            assert len(members) == 1
            member = members[0]
            assert member.filename.endswith(".pyc") and member.file_size <= 1024 * 1024
            _check_profile(member.filename.encode(), label)
            _check_profile(archive.read(member), label)
    assert archives == 9


def test_public_events_retain_measurements_without_raw_payloads() -> None:
    transcripts = sorted(TRIALS.glob("repetition-*/*/transcript.jsonl"))
    assert len(transcripts) == 9
    for path in transcripts:
        events = [json.loads(line) for line in path.read_bytes().splitlines()]
        for event in events:
            assert event.keys() <= {"type", "redacted", "usage", "item"}
            assert event["redacted"] is True
            if "item" in event:
                assert event["item"].keys() <= ITEM_FIELDS
        completed = [event for event in events if event["type"] == "turn.completed"]
        assert len(completed) == 1
        result = json.loads(path.with_name("result.json").read_bytes())
        assert completed[0]["usage"] == result["usage"]
        assert result["commands_completed"] == sum(
            event["type"] == "item.completed" and event["item"]["type"] == "command_execution" for event in events
        )
