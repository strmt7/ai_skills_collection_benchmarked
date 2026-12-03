"""Check retained archive metadata and canonical bytes for two PAX field orders."""

import argparse
import io
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

PACKAGE = "sample-1.0"
EXTRAS = {"comment": "Fixture comment é", "example.note": "Portable value"}
NAMES = ("PKG-INFO", "pyproject.toml", "resources/" + "é" * 68 + ".txt")
CONTENTS = (b"Name: sample\nVersion: 1.0\n", b"[project]\nname = 'sample'\nversion = '1.0'\n", b"verified payload\n")


def create(path: Path, fields: dict[str, str]) -> None:
    path.parent.mkdir()
    with tarfile.open(path, "w:gz", format=tarfile.PAX_FORMAT) as archive:
        for name, content in zip(NAMES, CONTENTS, strict=True):
            info = tarfile.TarInfo(f"{PACKAGE}/{name}")
            info.pax_headers = fields.copy()
            info.size = len(content)
            info.mode = 0o755
            archive.addfile(info, io.BytesIO(content))


def verify(path: Path) -> None:
    with tarfile.open(path, "r:gz") as archive:
        for name, expected in zip(NAMES, CONTENTS, strict=True):
            member = archive.getmember(f"{PACKAGE}/{name}")
            assert all(member.pax_headers[key] == value for key, value in EXTRAS.items())
            assert (member.uid, member.gid, member.mtime, member.mode) == (0, 0, 2819, 0o755)
            data = archive.extractfile(member)
            assert data is not None
            with data:
                assert data.read() == expected


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--implementation", type=Path, default=Path("tools/normalize_release_sdist.py"))
    parser.add_argument("--stage", type=Path, required=True)
    args = parser.parse_args()
    stage = args.stage.resolve()
    stage.mkdir(mode=0o700)
    first, second = (stage / prefix / (PACKAGE + ".tar.gz") for prefix in ("first", "second"))
    create(first, {**EXTRAS, "mtime": "37.25"})
    create(second, {**dict(reversed(tuple(EXTRAS.items()))), "mtime": "87.50"})
    outputs = []
    environment = {**os.environ, "PYTHONPATH": str(Path.cwd() / "tools")}
    for path in (first, second):
        command = [sys.executable, "-B", str(args.implementation), str(path), "--source-date-epoch", "2819"]
        result = subprocess.check_output(command, env=environment, timeout=20)
        verify(path)
        before = path.read_bytes()
        assert subprocess.check_output(command, env=environment, timeout=20) == result
        assert path.read_bytes() == before
        outputs.append(json.loads(result)["sha256"])
    print(
        json.dumps(
            {
                "archive_hashes": outputs,
                "byte_identical": first.read_bytes() == second.read_bytes(),
                "retained_fields": list(EXTRAS),
                "payload_files": len(NAMES),
                "idempotent": True,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
