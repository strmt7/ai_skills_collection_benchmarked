"""Reject personal profile paths in tracked evidence without printing matches."""

from __future__ import annotations

import base64
import gzip
import io
import re
import subprocess
import zipfile
import zlib
from pathlib import Path
from urllib.parse import unquote_to_bytes

import pytest

ROOT = Path(__file__).resolve().parents[1]
# Go replaces a drive colon with an underscore outside module mode.
PROFILE = re.compile(
    rb"(?:[a-z][:_]|/mnt/[a-z])/+users/+[^/\s]+|(?:^|[\s\"'=]|file://)/+(?-i:Users)/+[^/\s]+", re.IGNORECASE
)
# Public job workspaces in hosted runner and benchmark transcripts.
# Match the workspace boundary, not just the service account name.
HOME = re.compile(
    rb"""(?:^|[\s"'=(]|file://)/+home/+"""
    rb"(?!runner/work/ai_skills_collection_benchmarked/)"
    rb"(?!swe-bench/(?:miniconda3|[\w.-]+__[\w.-]+)(?:/|[^\w.-]|$))"
    rb"""[\w.-]+(?=/|$|[\s"')])"""
)
ESCAPED_ASCII = re.compile(rb"\\u00([0-7][a-f0-9])", re.IGNORECASE)


def contains_profile(data: bytes) -> bool:
    data = data.replace(b"\0", b"")
    for _ in range(2):
        before = data
        if b"%" in data:
            data = unquote_to_bytes(data)
        if b"\\u" in data or b"\\U" in data:
            data = ESCAPED_ASCII.sub(lambda match: bytes([int(match[1], 16)]), data)
        if data == before:
            break
        data = data.replace(b"\0", b"")
    data = data.replace(b"\\", b"/")
    return (b"home/" in data and HOME.search(data) is not None) or (
        b"users" in data.lower() and PROFILE.search(data) is not None
    )


def gzip_metadata_contains_profile(raw: bytes) -> bool:
    """Check optional names and comments, including concatenated gzip members."""
    for header in re.finditer(rb"\x1f\x8b\x08", raw):
        offset = header.start()
        if offset + 10 > len(raw):
            continue
        flags = raw[offset + 3]
        pos = offset + 10
        if flags & 4:
            pos += 2 + int.from_bytes(raw[pos : pos + 2], "little")
        for flag in (8, 16):
            if flags & flag:
                end = raw.find(b"\0", pos)
                if end < 0:
                    break
                if contains_profile(raw[pos:end]):
                    return True
                pos = end + 1
    return False


def evidence_contains_profile(data: bytes, name: str = "", *, limit: int = 64 * 1024 * 1024) -> bool:
    """Inspect one evidence tree, charging every decoded layer to the same budget."""
    remaining = limit

    def inspect(raw: bytes, filename: str, depth: int) -> bool:
        nonlocal remaining
        if depth > 4:
            raise ValueError("Exceeded evidence nesting depth")
        if depth:
            remaining -= len(raw)
            if remaining < 0:
                raise ValueError("Exceeded evidence expansion budget")
        if contains_profile(filename.encode()) or contains_profile(raw):
            return True
        if filename.lower().endswith(".b64"):
            compact = raw.translate(None, b" \n\t\r\v\f")
            if len(compact) > 4 * ((remaining + 2) // 3):
                raise ValueError("Exceeded evidence expansion budget")
            decoded = base64.b64decode(compact, validate=True)
            return inspect(decoded, filename[:-4], depth + 1)
        if filename.lower().endswith(".gz") or raw.startswith(b"\x1f\x8b"):
            if gzip_metadata_contains_profile(raw):
                return True
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
                decoded = stream.read(remaining + 1)
            return inspect(decoded, filename[:-3] if filename.lower().endswith(".gz") else filename, depth + 1)
        if filename.lower().endswith(".zip") or (b"PK\x03\x04" in raw and zipfile.is_zipfile(io.BytesIO(raw))):
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                if contains_profile(archive.comment):
                    return True
                for member in archive.infolist():
                    if contains_profile(member.comment) or contains_profile(member.extra):
                        return True
                    if member.file_size > remaining:
                        raise ValueError("Exceeded evidence expansion budget")
                    if inspect(archive.read(member), member.filename, depth + 1):
                        return True
        return False

    return inspect(data, name, 0)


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


def test_compressed_output_is_inspected() -> None:
    compressed = packed(rb'{"cwd":"V:\\Users\\fixture"}')
    assert not contains_profile(compressed)
    assert evidence_contains_profile(compressed)


def review_evidence(path: Path, root: Path = ROOT) -> tuple[int, int]:
    """Report only counts, even when decoder errors include private member names."""
    try:
        return int(evidence_contains_profile((root / path).read_bytes(), path.as_posix())), 0
    except (OSError, EOFError, ValueError, RuntimeError, zipfile.BadZipFile, zlib.error):
        return 0, 1


def test_published_evidence_has_no_local_desktop_profile_paths() -> None:
    paths = (
        subprocess.check_output(["git", "ls-files", "-z", "--", "artifacts", "benchmarks"], cwd=ROOT, timeout=30)
        .decode("utf-8")
        .split("\0")
    )
    assert any(paths)
    matches = unreadable = 0
    for path in paths:
        if path:
            found, failed = review_evidence(Path(path))
            matches += found
            unreadable += failed
    assert (matches, unreadable) == (0, 0), f"Evidence with profile paths {matches}, uninspected {unreadable}"


@pytest.mark.parametrize("suffix", [".gz", ".zip", ".b64"])
def test_unreadable_evidence_is_counted(tmp_path: Path, suffix: str) -> None:
    path = tmp_path / ("report" + suffix)
    path.write_bytes(b"invalid!")
    assert review_evidence(Path(path.name), tmp_path) == (0, 1)


@pytest.mark.parametrize(
    "sample",
    [
        b"/Users/fixture/project",
        b"/mnt/c/Users/fixture",
        rb"V:\u005cUsers\u005cfixture",
        b"V%253A%252FUsers%252Ffixture",
    ],
)
def test_other_profile_forms(sample: bytes) -> None:
    assert contains_profile(sample)


def packed(payload: bytes, name: str = "events.json") -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, payload)
    return stream.getvalue()


def test_nested_evidence() -> None:
    path = rb"V:\Users\fixture"
    encoded = base64.b64encode(path)
    assert evidence_contains_profile(gzip.compress(path))
    assert evidence_contains_profile(packed(gzip.compress(packed(encoded, "data.b64"))))
    assert evidence_contains_profile(encoded, "data.b64")
    assert evidence_contains_profile(packed(b"clean", "V:/Users/fixture/report"))
    assert not evidence_contains_profile(packed(gzip.compress(b"public data")))
    assert not contains_profile(b"https://example.invalid/Users/fixture")
    assert not contains_profile(b"['GET','/users/fixture']")
    assert not contains_profile(b"/Users/")
    assert evidence_contains_profile(b"Zml4\ndHVyZQ==", "sample.b64") is False


def test_expansion_limits() -> None:
    with pytest.raises(ValueError, match="budget"):
        evidence_contains_profile(gzip.compress(b"a" * 65), limit=64)
    with pytest.raises(ValueError, match="budget"):
        evidence_contains_profile(base64.b64encode(b"a" * 65), "sample.b64", limit=64)
    nested = packed(b"a" * 64)
    with pytest.raises(ValueError, match="budget"):
        evidence_contains_profile(packed(nested), limit=len(nested) + 63)
    with pytest.raises(ValueError, match="depth"):
        evidence_contains_profile(packed(packed(packed(packed(packed(b"clean"))))))


@pytest.mark.parametrize(
    "value",
    [
        b"/home/fixture/project",
        b"file:///home/fixture",
        rb"V:\u005c\u0055sers\u005cfixture",
        rb"\u002fhome\u002ffixture\u002fproject",
        b"/home/runner/private",
        b"/home/swe-bench/private",
        b"/home/fixture%2Fproject",
        b"cwd=(/home/fixture/project)",
    ],
)
def test_private_profiles(value: bytes) -> None:
    assert contains_profile(value)


def test_service_paths_are_distinct_from_personal_profiles() -> None:
    assert not contains_profile(b"https://example.invalid/home/fixture")
    assert not contains_profile(b"/home/runner/work/ai_skills_collection_benchmarked/src")
    assert not contains_profile(b"/home/swe-bench/pylint-dev__astroid/src")
    assert contains_profile(b"/home/swe-bench/pylint-dev__astroid/src /home/fixture/private")


def test_gzip_filename_is_inspected() -> None:
    stream = io.BytesIO()
    with gzip.GzipFile(filename="", fileobj=stream, mode="wb") as writer:
        writer.write(b"clean")
    payload = stream.getvalue()
    named = payload[:3] + b"\x08" + payload[4:10] + b"/home/fixture/data\0" + payload[10:]
    assert gzip.decompress(named) == b"clean"
    assert evidence_contains_profile(named)


def test_archive_comments_are_inspected() -> None:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("events.json", "clean")
        archive.comment = b"/home/fixture/project"
    assert evidence_contains_profile(stream.getvalue())
    raw = gzip.compress(b"clean")
    annotated = raw[:3] + b"\x14" + raw[4:10] + b"\x02\x00ab/home/fixture/comment\0" + raw[10:]
    assert gzip.decompress(annotated) == b"clean"
    assert evidence_contains_profile(raw + annotated)
