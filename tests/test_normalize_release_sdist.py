from __future__ import annotations

import io
import tarfile
from pathlib import Path

import pytest
from normalize_release_sdist import main, normalize

ROOT = "sample-1.0"
ENTRIES = [
    ("PKG-INFO", b"Name: sample\nVersion: 1.0\n", 0o644),
    ("pyproject.toml", b"[project]\nname = 'sample'\nversion = '1.0'\n", 0o644),
    ("setup.py", b"# Preserve these bytes\n", 0o755),
]


def build(path, entries, timestamp, owner, *, extra_fields=(), directory_mode=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    extra_fields = dict(extra_fields)
    with tarfile.open(path, "w:gz", format=tarfile.PAX_FORMAT) as archive:
        if directory_mode is not None:
            directory = tarfile.TarInfo(ROOT)
            directory.type = tarfile.DIRTYPE
            directory.mode = directory_mode
            archive.addfile(directory)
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


@pytest.mark.parametrize("problem", ["missing_body", "missing_trailer", "wrong_checksum", "invalid_deflate"])
def test_incomplete_or_corrupt_source_archive_reports_failure_and_preserves_input(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], problem: str
) -> None:
    path = tmp_path / f"{ROOT}.tar.gz"
    build(path, ENTRIES, 23, 123)
    complete = path.read_bytes()
    if problem == "missing_body":
        invalid = complete[:12]
    elif problem == "missing_trailer":
        invalid = complete[:-8]
    elif problem == "wrong_checksum":
        invalid = complete[:-8] + bytes([complete[-8] ^ 1]) + complete[-7:]
    else:
        # A gzip member without an optional header followed by an invalid
        # DEFLATE block. The encoder-independent bytes exercise zlib.error.
        invalid = b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x00\xff\x07" + b"\x00" * 8
    path.write_bytes(invalid)

    with pytest.raises(SystemExit) as failure:
        main([str(path), "--source-date-epoch", "2819"])

    assert failure.value.code == 1
    output = capsys.readouterr()
    assert output.out == "" and output.err
    assert path.read_bytes() == invalid
    assert list(tmp_path.iterdir()) == [path]


def test_source_archive_timestamp_requires_a_real_integer(tmp_path: Path) -> None:
    path = tmp_path / f"{ROOT}.tar.gz"
    build(path, ENTRIES, 23, 123)
    previous = path.read_bytes()

    with pytest.raises(ValueError, match="valid source timestamp"):
        normalize(path, True)

    assert path.read_bytes() == previous


def test_normalized_source_archive_removes_umask_variation(tmp_path):
    private = tmp_path / "private" / f"{ROOT}.tar.gz"
    shared = tmp_path / "shared" / f"{ROOT}.tar.gz"
    private_entries = [(name, content, mode & 0o700) for name, content, mode in ENTRIES]
    build(private, private_entries, 23, 123, directory_mode=0o700)
    build(shared, ENTRIES, 23, 123, directory_mode=0o775)
    private.chmod(0o600)
    shared.chmod(0o644)
    private_mode = private.stat().st_mode & 0o777
    shared_mode = shared.stat().st_mode & 0o777

    assert normalize(private, 2819) == normalize(shared, 2819)
    assert private.read_bytes() == shared.read_bytes()
    assert private.stat().st_mode & 0o777 == private_mode
    assert shared.stat().st_mode & 0o777 == shared_mode
    with tarfile.open(private) as archive:
        assert archive.getmember(ROOT).mode == 0o755
        for name, _, mode in ENTRIES:
            assert archive.getmember(f"{ROOT}/{name}").mode == mode
