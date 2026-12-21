"""Reject local Windows profile paths in tracked evidence without printing matches."""

from __future__ import annotations

import io
import re
import subprocess
import zipfile
from pathlib import Path
from urllib.parse import unquote_to_bytes

import pytest

ROOT = Path(__file__).resolve().parents[1]
# Go replaces a drive colon with an underscore outside module mode.
PROFILE = re.compile(rb"[a-z][:_]/+users/+[^/\s]+", re.IGNORECASE)


def contains_profile(data: bytes) -> bool:
    data = data.replace(b"\0", b"")
    if b"%" in data:
        data = unquote_to_bytes(data)
    if b"users" not in data.lower():
        return False
    return PROFILE.search(data.replace(b"\\", b"/")) is not None


@pytest.mark.parametrize(
    "sample",
    [
        b"_/V_/Users/fixture/work",
        rb"V:\\\\Users\\\\fixture\\\\work",
        b"file:///V%3A%2FUsers%2Ffixture%2Fwork",
        r"V:\Users\fixture\work".encode("utf-16-le"),
    ],
)
def test_profile_encodings(sample: bytes) -> None:
    assert contains_profile(sample)
    assert not contains_profile(b"https://example.invalid/users/fixture")


def evidence_contains_profile(data: bytes) -> bool:
    if contains_profile(data):
        return True
    if b"PK\x03\x04" not in data or not zipfile.is_zipfile(io.BytesIO(data)):
        return False
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        members = archive.infolist()
        assert sum(member.file_size for member in members) <= 64 * 1024 * 1024
        return any(contains_profile(archive.read(member)) for member in members)


def test_compressed_output_is_inspected() -> None:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("events.json", rb'{"cwd":"V:\\Users\\fixture"}')
    assert not contains_profile(stream.getvalue())
    assert evidence_contains_profile(stream.getvalue())


def test_published_evidence_has_no_local_windows_profile_paths() -> None:
    paths = (
        subprocess.check_output(["git", "ls-files", "-z", "--", "artifacts", "benchmarks"], cwd=ROOT, timeout=30)
        .decode("utf-8")
        .split("\0")
    )
    assert any(paths)
    matches = sum(evidence_contains_profile((ROOT / path).read_bytes()) for path in paths if path)
    assert matches == 0, f"{matches} evidence files contain local profile paths"
