from __future__ import annotations

import io
import tarfile

import pytest
from normalize_release_sdist import normalize

ROOT = "sample-1.0"
ENTRIES = [
    ("PKG-INFO", b"Name: sample\nVersion: 1.0\n", 0o644),
    ("pyproject.toml", b"[project]\nname = 'sample'\nversion = '1.0'\n", 0o644),
    ("setup.py", b"# Preserve these bytes\n", 0o755),
]


def build(path, entries, timestamp, owner, *, extra_fields=()):
    path.parent.mkdir(parents=True, exist_ok=True)
    extra_fields = dict(extra_fields)
    with tarfile.open(path, "w:gz", format=tarfile.PAX_FORMAT) as archive:
        for name, content, mode in entries:
            member = tarfile.TarInfo(f"{ROOT}/{name}")
            member.size = len(content)
            member.mode = mode
            member.mtime = timestamp
            member.uid = owner
            member.uname = f"user-{owner}"
            member.pax_headers = {"mtime": str(timestamp), "atime": str(timestamp), **extra_fields}
            archive.addfile(member, io.BytesIO(content))


def test_normalized_source_archive_reproduces_and_retains_payload(tmp_path):
    first = tmp_path / "first" / f"{ROOT}.tar.gz"
    second = tmp_path / "second" / f"{ROOT}.tar.gz"
    extra = (("comment", "Fixture comment é"), ("example.note", "Portable value"))
    build(first, ENTRIES, 23.50, 123, extra_fields=extra)
    build(second, list(reversed(ENTRIES)), 43.25, 321, extra_fields=reversed(extra))
    epoch = 2819
    result = normalize(first, epoch)
    assert normalize(second, epoch) == result
    assert first.read_bytes() == second.read_bytes()
    assert normalize(first, epoch) == result
    assert first.read_bytes() == second.read_bytes()
    with tarfile.open(first) as archive:
        for name, content, mode in ENTRIES:
            member = archive.getmember(f"{ROOT}/{name}")
            assert (member.mode, member.mtime, member.uid, member.uname) == (mode, epoch, 0, "")
            assert member.pax_headers == dict(extra)
            data = archive.extractfile(member)
            assert data is not None
            with data:
                assert data.read() == content


def test_rejected_source_archive_preserves_existing_bytes(tmp_path):
    path = tmp_path / f"{ROOT}.tar.gz"
    build(path, [*ENTRIES, ENTRIES[0]], 23.50, 123)
    original = path.read_bytes()
    with pytest.raises(ValueError, match="Unsupported source distribution member"):
        normalize(path, 2819)
    assert path.read_bytes() == original
    assert list(tmp_path.iterdir()) == [path]
