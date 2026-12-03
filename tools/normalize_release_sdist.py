"""Normalize ownership and timestamps in the local release source archive."""

from __future__ import annotations

import argparse
import copy
import gzip
import hashlib
import json
import os
import stat
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

from _bootstrap_archive import ordinary

VARIABLE_PAX_FIELDS = {"atime", "ctime", "mtime", "uid", "gid", "uname", "gname"}


def normalize(path: Path, epoch: int) -> dict[str, int | str]:
    if path.suffixes[-2:] != [".tar", ".gz"] or not 0 <= epoch <= 0xFFFFFFFF:
        raise ValueError("Choose a .tar.gz source distribution and a valid source timestamp")
    path = path.absolute()
    ordinary(path)
    original = path.stat()
    if not stat.S_ISREG(original.st_mode):
        raise ValueError("Source distribution must be a regular file")
    root = path.name.removesuffix(".tar.gz")
    temporary = None
    try:
        with tarfile.open(path, "r:gz") as archive:
            members = sorted(archive.getmembers(), key=lambda member: member.name)
            seen = set()
            for member in members:
                parts = PurePosixPath(member.name).parts
                if (
                    not parts
                    or parts[0] != root
                    or ".." in parts
                    or "/".join(parts) != member.name
                    or member.name in seen
                    or not (member.isfile() or member.isdir())
                    or member.sparse is not None
                ):
                    raise ValueError(f"Unsupported source distribution member {member.name!r}")
                seen.add(member.name)
            files = {member.name for member in members if member.isfile()}
            if not {f"{root}/pyproject.toml", f"{root}/PKG-INFO"} <= files:
                raise ValueError("Source distribution must contain pyproject.toml and PKG-INFO")
            with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, delete=False) as raw:
                temporary = Path(raw.name)
                with (
                    gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=epoch) as compressed,
                    tarfile.open(mode="w|", fileobj=compressed, format=tarfile.PAX_FORMAT) as output,
                ):
                    for member in members:
                        converted = copy.copy(member)
                        converted.uid = converted.gid = 0
                        converted.uname = converted.gname = ""
                        converted.mtime = epoch
                        converted.pax_headers = {
                            key: value
                            for key, value in sorted(member.pax_headers.items())
                            if key not in VARIABLE_PAX_FIELDS
                        }
                        if member.isdir():
                            output.addfile(converted)
                        else:
                            content = archive.extractfile(member)
                            if content is None:
                                raise ValueError(f"Missing source distribution contents for {member.name!r}")
                            with content:
                                output.addfile(converted, content)
        with temporary.open("rb") as result:
            digest = hashlib.file_digest(result, "sha256").hexdigest()
        present = path.stat()
        if (present.st_dev, present.st_ino, present.st_size, present.st_mtime_ns, present.st_ctime_ns) != (
            original.st_dev,
            original.st_ino,
            original.st_size,
            original.st_mtime_ns,
            original.st_ctime_ns,
        ):
            raise ValueError("Source distribution changed during normalization")
        temporary.chmod(stat.S_IMODE(original.st_mode))
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return {"sha256": digest, "members": len(members), "files": len(files), "source_date_epoch": epoch}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--source-date-epoch", required=True, type=int)
    args = parser.parse_args(argv)
    try:
        result = normalize(args.archive, args.source_date_epoch)
    except (OSError, ValueError, tarfile.TarError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
