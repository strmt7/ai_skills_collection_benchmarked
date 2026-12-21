"""Normalize metadata in the local release source archive."""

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
import zlib
from pathlib import Path, PurePosixPath

from _bootstrap_archive import ordinary

VARIABLE_PAX_FIELDS = {"atime", "ctime", "mtime", "uid", "gid", "uname", "gname"}


def normalize(path: Path, epoch: int) -> dict[str, int | str]:
    """Rewrite a release sdist with stable metadata and entry ordering.

    Parameters
    ----------
    path : Path
        Source distribution to replace atomically after validation.
    epoch : int
        Unix timestamp applied to gzip and tar metadata.

    Returns
    -------
    dict[str, int | str]
        Archive SHA-256, member and file counts, and the applied timestamp.

    Raises
    ------
    ValueError
        If the input name, timestamp, or archive member is invalid, or the
        input changes during normalization.
    OSError
        If the archive cannot be read, written, or replaced.
    tarfile.TarError
        If the input cannot be parsed as a tar archive.
    EOFError
        If the compressed input ends before the complete gzip stream.
    zlib.error
        If the compressed data is invalid.

    Notes
    -----
    Directories and executable files use mode 0755. Other files use 0644.
    Payloads, executable status, and the archive file's mode are preserved.
    """
    if path.suffixes[-2:] != [".tar", ".gz"] or type(epoch) is not int or not 0 <= epoch <= 0xFFFFFFFF:
        raise ValueError("Choose a .tar.gz source distribution and a valid source timestamp")
    path = path.absolute()
    ordinary(path)
    original = path.stat()
    if not stat.S_ISREG(original.st_mode):
        raise ValueError("Source distribution must be a regular file")
    root = path.name.removesuffix(".tar.gz")
    temporary = None
    try:
        with gzip.open(path, "rb") as source, tarfile.open(fileobj=source, mode="r:") as archive:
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
                        converted.mode = 0o755 if member.isdir() or member.mode & 0o111 else 0o644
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
            # Tar end markers can precede the gzip trailer. Read through the
            # trailer before replacing the input so truncated transfers fail.
            source.seek(0, os.SEEK_END)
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


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser without running the command.

    Returns
    -------
    argparse.ArgumentParser
        A fresh parser for ``normalize_release_sdist.py``.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--source-date-epoch", required=True, type=int)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Parse release archive arguments and print the normalization receipt.

    Parameters
    ----------
    argv : list[str] or None
        Command-line arguments, defaulting to the current process arguments.

    Returns
    -------
    int
        Zero when the normalized archive and receipt are written.

    Raises
    ------
    SystemExit
        If argument parsing or archive normalization fails.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = normalize(args.archive, args.source_date_epoch)
    except (OSError, ValueError, EOFError, tarfile.TarError, zlib.error) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
