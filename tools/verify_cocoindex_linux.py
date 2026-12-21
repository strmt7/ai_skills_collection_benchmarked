"""Prepare and verify the pinned Linux CPU variant of the CocoIndex provider."""

from __future__ import annotations

import argparse
import io
import json
import platform
import struct
import sys
import zipfile
from pathlib import Path
from typing import Any

import verify_cocoindex_wheel as wheel
from prepare_cocoindex_source import INPUTS, ROOT
from prepare_crawl4ai_source import digest, files
from prepare_semantic_corpus import checked_output


def canonical_wheel(raw: bytes, expected: str) -> bytes:
    """Verify a Linux wheel against the shared canonical wheel pin.

    Parameters
    ----------
    raw : bytes
        Complete wheel archive to inspect.
    expected : str
        SHA-256 of the admitted canonical wheel.

    Returns
    -------
    bytes
        Exact canonical wheel bytes after permitted ZIP creator metadata normalization.

    Raises
    ------
    ValueError
        If the supplied wheel, lock or admission inputs differ from their pins.
    """
    if digest(raw) == expected:
        return raw
    normalized = bytearray(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        offset = archive.start_dir
        for _ in archive.infolist():
            if raw[offset : offset + 4] != b"PK\x01\x02" or raw[offset + 5] != 3:
                raise ValueError("Expected a Unix-created wheel central directory")
            normalized[offset + 5] = 0
            name_size, extra_size, comment_size = struct.unpack_from("<HHH", raw, offset + 28)
            offset += 46 + name_size + extra_size + comment_size
    result = bytes(normalized)
    if digest(result) != expected:
        raise ValueError("Linux wheel differs from the pinned wheel after ZIP metadata normalization")
    return result


def linux_requirements(lock: bytes, torch: dict[str, str]) -> bytes:
    """Derive the admitted Linux CPU dependency lock.

    Parameters
    ----------
    lock : bytes
        Complete shared requirements lock.
    torch : dict of str to str
        Pinned CPU version, wheel URL and digest.

    Returns
    -------
    bytes
        Shared lock with the CPU torch requirement substituted.

    Raises
    ------
    ValueError
        If the shared lock does not contain the expected torch requirement.
    """
    lines = lock.splitlines(keepends=True)
    release = torch["version"].removesuffix("+cpu")
    positions = [index for index, line in enumerate(lines) if line.startswith(f"torch=={release} ".encode("ascii"))]
    if len(positions) != 1:
        raise ValueError("Expected one torch requirement for the pinned CPU release")
    start = end = positions[0]
    while lines[end].endswith(b"\\\n"):
        end += 1
        if end == len(lines) or not lines[end].startswith(b"    --hash=sha256:"):
            raise ValueError("Unexpected torch requirement continuation")
    checksum = torch["sha256"]
    requirement = f"torch @ {torch['url']}#sha256={checksum} --hash=sha256:{checksum}\n"
    lines[start : end + 1] = [requirement.encode("ascii")]
    return b"".join(lines)


def core_sources(artifact: Path, pin: dict[str, Any]) -> list[dict[str, str]]:
    """Verify a pinned Linux CocoIndex core wheel and inventory its source files.

    Parameters
    ----------
    artifact : Path
        Local native CocoIndex core wheel.
    pin : dict
        Qualified name, byte count and SHA-256.

    Returns
    -------
    list of dict
        Source and native library member paths with their SHA-256 digests.

    Raises
    ------
    ValueError
        If the supplied wheel, lock or admission inputs differ from their pins.
    """
    if artifact.name != pin["filename"] or artifact.stat().st_size != pin["bytes"]:
        raise ValueError("Linux CocoIndex core wheel name or size differs from the pin")
    raw = artifact.read_bytes()
    if digest(raw) != pin["sha256"]:
        raise ValueError("Linux CocoIndex core wheel digest differs from the pin")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        return [
            {"path": member.filename, "sha256": digest(archive.read(member))}
            for member in archive.infolist()
            if not member.is_dir() and member.filename.startswith(("cocoindex/", "cocoindex.libs/"))
        ]


def prepare(
    root: Path, built_wheel: Path, core_wheel: Path, stage: Path, *, check: bool, installed: bool
) -> dict[str, Any]:
    """Create or verify the pinned Linux wheel admission stage.

    Parameters
    ----------
    root : Path
        Collection checkout containing provider source and lock inputs.
    built_wheel : Path
        Built local-only CocoIndex Code wheel.
    core_wheel : Path
        Pinned Linux native CocoIndex core wheel.
    stage : Path
        Dedicated admission directory under the checkout’s .venv.
    check : bool
        Read and verify a retained stage when true. Otherwise create a new stage.
    installed : bool
        Also verify the active interpreter’s installed provider source when true.

    Returns
    -------
    dict
        Wheel and lock identities, dependency count, and verified installed-source count.

    Raises
    ------
    ValueError
        If the supplied wheel, lock or admission inputs differ from their pins.
    """
    root = root.resolve(strict=True)
    inputs = root / INPUTS
    stage = checked_output(root, stage)
    if stage == root / ".venv":
        raise ValueError("Select a dedicated Linux admission stage under .venv")
    common = json.loads((inputs / "source.json").read_bytes())
    linux = json.loads((inputs / "linux.json").read_bytes())
    wheel_name = common["qualified_wheel_name"]
    if built_wheel.name != wheel_name or built_wheel.stat().st_size > 4 * 1024**2:
        raise ValueError("Expected the bounded local-only CocoIndex wheel")
    raw = canonical_wheel(built_wheel.read_bytes(), common["qualified_wheel_sha256"])
    core = core_sources(core_wheel, linux["core"])

    target = stage / wheel_name
    if not check:
        stage.mkdir(parents=True, exist_ok=False)
        target.write_bytes(raw)
    _, shared_lock = wheel.verify_wheel(root, target)
    if linux["core"]["sha256"].encode("ascii") not in shared_lock:
        raise ValueError("Linux CocoIndex core wheel is missing from the shared hash lock")
    lock = linux_requirements(shared_lock, linux["torch"])
    if not check:
        (stage / "requirements.txt").write_bytes(lock)
    if files(stage) != {wheel_name: digest(raw), "requirements.txt": digest(lock)}:
        raise ValueError("Linux wheel admission stage differs from its pinned inputs")

    versions = common["runtime_versions"]
    for name in ("colorama", "pywin32"):
        del versions[name]
    versions["torch"] = linux["torch"]["version"]
    if installed and (
        sys.platform != "linux"
        or platform.machine() != "x86_64"
        or sys.implementation.name != "cpython"
        or platform.python_version() != linux["python_version"]
    ):
        raise ValueError("Check installation with the pinned Linux x86_64 CPython interpreter")
    common["core"]["runtime_files"] = core
    return {
        "ok": True,
        "provider_version": common["version"],
        "wheel_sha256": common["qualified_wheel_sha256"],
        "core_wheel_sha256": linux["core"]["sha256"],
        "runtime_lock_sha256": digest(lock),
        "runtime_distributions": len(versions),
        "installed_source_files_checked": wheel.installed_files(common) if installed else 0,
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser without running the command.

    Returns
    -------
    argparse.ArgumentParser
        A fresh parser for ``verify_cocoindex_linux.py``.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--core-wheel", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--installed", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Validate the Linux CocoIndex wheels and print their admission result.

    Parameters
    ----------
    argv : list of str or None
        Arguments to parse. None reads the process argument list.

    Returns
    -------
    int
        Zero when the wheel admission checks pass and one when the reported checks fail.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = prepare(
            ROOT, args.wheel, args.core_wheel, args.stage, check=args.check or args.installed, installed=args.installed
        )
    except (OSError, ValueError, KeyError, TypeError, struct.error, zipfile.BadZipFile) as error:
        result = {"ok": False, "errors": [str(error)]}
    print(json.dumps(result, indent=2))
    return int(not result["ok"])


if __name__ == "__main__":
    raise SystemExit(main())
