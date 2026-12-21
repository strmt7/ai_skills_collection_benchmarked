"""Project and restore POSIX file topology around a v1 byte handoff."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import stat
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO, NamedTuple

from _trial_collection_manifest import validate_manifest
from _trial_collection_policy import collection_policy, default_collection_policy, excluded_directory
from _trial_protocol import relative_path
from _trial_transcript import strict_json
from transfer_benchmark_submission import (
    MAX_MANIFEST_BYTES,
    _disjoint,
    _encoded,
    _inventory,
    _ordinary,
    _read_file,
    _read_manifest,
    _sha,
)

CHUNK_DIRECTORY = ".native-source-chunks"
TOPOLOGY_FIELDS = {"topology_version", "capture_sha256", "executables", "symlinks"}
LARGE_FILE_FIELDS = {"max_native_file_bytes", "large_files"}


def _chunk_path(name: str) -> bool:
    return name.split("/", 1)[0].casefold() == CHUNK_DIRECTORY


def _native_file_limit(value: Any, policy: dict[str, Any]) -> int:
    if type(value) is not int or not policy["max_file_bytes"] <= value <= policy["max_total_bytes"]:
        raise ValueError("Native file limit must be within the transport part size and total byte limits")
    return value


def _parts(name: str, total: int, maximum: int) -> Iterator[tuple[str, int]]:
    yield name, min(total, maximum)
    if total <= maximum:
        return
    key = _sha(name.encode("utf-8"))
    for index, offset in enumerate(range(maximum, total, maximum), 1):
        yield f"{CHUNK_DIRECTORY}/{key}-{index}", min(total - offset, maximum)


def _require_posix() -> None:
    if os.name != "posix":
        raise ValueError("Native topology projection requires a POSIX host")


class FileStamp(NamedTuple):
    device: int
    inode: int
    mode: int
    size: int
    modified_ns: int
    changed_ns: int


def _stamp(info: os.stat_result) -> FileStamp:
    return FileStamp(info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _check_deadline(deadline: float) -> None:
    if time.monotonic() > deadline:
        raise ValueError("Native topology projection timed out")


def _scan(root: Path, policy: dict[str, Any], deadline: float, native_limit: int | None) -> dict[str, FileStamp]:
    _ordinary(root, directory=True)
    entries = {"": _stamp(root.lstat())}
    pending = [root]
    directory_count = file_count = total_bytes = path_bytes = 0
    while pending:
        with os.scandir(pending.pop()) as children:
            for child in children:
                path = Path(child.path)
                _check_deadline(deadline)
                name = relative_path(path.relative_to(root).as_posix(), workspace=True)
                if native_limit is not None and _chunk_path(name):
                    raise ValueError(f"Native topology input uses its reserved chunk directory: {name}")
                info = child.stat(follow_symlinks=False)
                path_bytes += len(name.encode("utf-8"))
                directory = stat.S_ISDIR(info.st_mode)
                if len(PurePosixPath(name).parts) > policy["max_depth"] + (not directory):
                    raise ValueError("Native topology exceeds its depth limit")
                if directory:
                    if excluded_directory(name, policy):
                        raise ValueError(f"Native topology input includes an excluded directory: {name}")
                    pending.append(path)
                    directory_count += 1
                elif stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode):
                    maximum = policy["max_file_bytes"]
                    limit = native_limit if native_limit is not None and stat.S_ISREG(info.st_mode) else maximum
                    if info.st_size > limit:
                        raise ValueError(f"Native topology entry exceeds its size limit: {name}")
                    file_count += 1 + max(0, info.st_size - 1) // maximum
                    total_bytes += info.st_size
                else:
                    raise ValueError(f"Native topology has an unsupported entry: {name}")
                if (
                    directory_count > policy["max_directories"]
                    or file_count > policy["max_files"]
                    or total_bytes > policy["max_total_bytes"]
                    or path_bytes > policy["max_total_path_bytes"]
                ):
                    raise ValueError("Native topology exceeds its collection limits")
                entries[name] = _stamp(info)
    return entries


def _check_target(name: str, target: str, directories: set[str], regular: set[str]) -> None:
    if not target or target.startswith("/"):
        raise ValueError(f"Link requires a relative in-tree target: {name}")
    parts = name.split("/")[:-1]
    for part in target.split("/"):
        # A nonfinal path component must denote an ordinary directory even
        # when followed by '..', '.' or a trailing slash.
        if "/".join(parts) not in directories:
            raise ValueError(f"Link traverses an undeclared or non-directory entry: {name}")
        if part == "..":
            if not parts:
                raise ValueError(f"Link leaves its captured tree: {name}")
            parts.pop()
        elif part not in ("", "."):
            parts.append(relative_path(part))
    resolved = "/".join(parts)
    if resolved not in directories and resolved not in regular:
        raise ValueError(f"Link target is missing or is another link: {name}")


@contextmanager
def _source_stream(path: Path, expected: FileStamp) -> Iterator[BinaryIO]:
    no_follow, nonblocking = getattr(os, "O_NOFOLLOW", 0), getattr(os, "O_NONBLOCK", 0)
    if not (no_follow and nonblocking):
        raise ValueError("Host cannot open native source files without following links")
    fd = os.open(path, os.O_RDONLY | no_follow | nonblocking)
    with os.fdopen(fd, "rb") as stream:
        if _stamp(os.fstat(stream.fileno())) != expected:
            raise ValueError(f"Native topology entry changed: {path.name}")
        yield stream
        if stream.read(1) or _stamp(os.fstat(stream.fileno())) != expected or _stamp(path.lstat()) != expected:
            raise ValueError(f"Native topology entry changed: {path.name}")


def _symlink_bytes(path: Path, expected: FileStamp) -> bytes:
    data = os.fsencode(os.readlink(path))
    if len(data) != expected.size or _stamp(path.lstat()) != expected:
        raise ValueError(f"Native topology entry changed: {path.name}")
    return data


def _part_identity(tree: Path | None, name: str, raw: bytes) -> dict[str, str | int]:
    if tree is not None:
        (tree / name).write_bytes(raw)
    return {"sha256": _sha(raw), "bytes": len(raw)}


def project(
    root: Path, output: Path, declared_policy: dict[str, Any], *, max_native_file_bytes: int | None = None
) -> dict[str, Any]:
    """Project a closed POSIX tree into ordinary transport files.

    Parameters
    ----------
    root : Path
        Controller-owned native tree with its subject processes stopped.
    output : Path
        Fresh directory disjoint from the source. It receives the transport
        `tree/`, `capture.json` and `topology.json`.
    declared_policy : dict
        Complete policy that bounds the transport part size, counts, paths,
        byte budget and projection time.
    max_native_file_bytes : int or None
        Optional upper bound for a logical regular file before splitting. It
        must fit between the per-part and total byte bounds. Supplying it opts
        into topology version 2 and reserves `.native-source-chunks`.

    Returns
    -------
    dict
        `topology_projected` status, `capture_sha256` and `topology_sha256`.

    Raises
    ------
    OSError
        If the source cannot be read or the output cannot be written.
    ValueError
        If the source is unsupported, changes during capture or exceeds the
        policy. An incomplete output created by this call is removed.
    """
    _require_posix()
    _disjoint(root, output)
    output.mkdir()
    try:
        raw_capture, topology = _projection(root, output / "tree", declared_policy, max_native_file_bytes)
        (output / "capture.json").write_bytes(raw_capture)
        (output / "topology.json").write_bytes(topology)
    except BaseException:
        shutil.rmtree(output)
        raise
    return {"status": "topology_projected", "capture_sha256": _sha(raw_capture), "topology_sha256": _sha(topology)}


def verify(
    root: Path, receipt: bytes, declared_policy: dict[str, Any], *, max_native_file_bytes: int | None = None
) -> dict[str, str]:
    """Recompute both projection identities without writing another copy of a closed tree.

    Use a separately retained project receipt and the same frozen policy and
    file limit. A mismatch raises ValueError before the grader can run.
    """
    _require_posix()
    if not 0 < len(receipt) <= MAX_MANIFEST_BYTES:
        raise ValueError("Invalid projection receipt size")
    expected = strict_json(receipt.decode("utf-8"))
    fields = ("capture_sha256", "topology_sha256")
    if (
        not isinstance(expected, dict)
        or set(expected) != {"status", *fields}
        or expected["status"] != "topology_projected"
        or any(not isinstance(expected[k], str) or not re.fullmatch(r"[a-f0-9]{64}", expected[k]) for k in fields)
    ):
        raise ValueError("Expected a complete projection receipt")
    _check_projection(
        root, declared_policy, max_native_file_bytes, expected["capture_sha256"], expected["topology_sha256"]
    )
    return {**expected, "status": "topology_verified"}


def _check_projection(
    root: Path, policy: dict[str, Any], native_limit: int | None, capture_digest: str, topology_digest: str
) -> None:
    capture, topology = _projection(root, None, policy, native_limit)
    if _sha(capture) != capture_digest:
        raise ValueError("Native capture differs from the projection receipt")
    if _sha(topology) != topology_digest:
        raise ValueError("Native topology differs from the projection receipt")


def _projection(
    root: Path, tree: Path | None, declared_policy: dict[str, Any], max_native_file_bytes: int | None
) -> tuple[bytes, bytes]:
    """Use one bounded scan and encoding contract for both transfer and readback."""
    policy = collection_policy(declared_policy)
    maximum = policy["max_file_bytes"]
    native_limit = None if max_native_file_bytes is None else _native_file_limit(max_native_file_bytes, policy)
    deadline = time.monotonic() + policy["timeout_seconds"]
    entries = _scan(root, policy, deadline, native_limit)
    directories = {name for name, info in entries.items() if stat.S_ISDIR(info.mode)}
    links = {name for name, info in entries.items() if stat.S_ISLNK(info.mode)}
    regular = set(entries) - directories - links
    executable = sorted(name for name in regular if entries[name].mode & stat.S_IXUSR)
    oversized = {name: entries[name].size for name in regular if entries[name].size > maximum}
    transport_directories = directories - {""}
    if oversized:
        transport_directories.add(CHUNK_DIRECTORY)
        path_bytes = sum(len(name.encode("utf-8")) for name in entries) + len(CHUNK_DIRECTORY)
        path_bytes += sum(
            len(part) for name, size in oversized.items() for part, _ in _parts(name, size, maximum) if part != name
        )
        if len(transport_directories) > policy["max_directories"] or path_bytes > policy["max_total_path_bytes"]:
            raise ValueError("Native topology exceeds its projected collection limits")
    ordered_directories = sorted(transport_directories)
    if tree is not None:
        tree.mkdir()
        for name in ordered_directories:
            (tree / name).mkdir()
    files: dict[str, dict[str, str | int]] = {}
    large_files = {}
    for name in sorted(regular | links):
        _check_deadline(deadline)
        info = entries[name]
        if name in links:
            raw = _symlink_bytes(root / name, info)
            _check_target(name, raw.decode("utf-8"), directories, regular)
            files[name] = _part_identity(tree, name, raw)
            continue
        whole = hashlib.sha256() if name in oversized else None
        with _source_stream(root / name, info) as stream:
            for part, length in _parts(name, info.size, maximum):
                _check_deadline(deadline)
                raw = stream.read(length)
                if len(raw) != length:
                    raise ValueError(f"Native topology entry changed: {name}")
                files[part] = _part_identity(tree, part, raw)
                if whole is not None:
                    whole.update(raw)
        if whole is not None:
            large_files[name] = {"bytes": info.size, "sha256": whole.hexdigest()}
    if _scan(root, policy, deadline, native_limit) != entries:
        raise ValueError("Native topology changed during projection")
    capture = {
        "collection_version": 1,
        "status": "collected",
        "policy": policy,
        "files": files,
        "directories": ordered_directories,
        "directory_count": len(ordered_directories),
        "excluded": [],
        "file_count": len(files),
        "total_bytes": sum(entries[name].size for name in regular | links),
        "post_inventory_matches": True,
        "atomic_snapshot": False,
        "precondition": "All subject execution must be stopped before capture.",
    }
    raw_capture = _encoded(validate_manifest(capture, policy))
    if len(raw_capture) > MAX_MANIFEST_BYTES:
        raise ValueError("Native topology capture exceeds its manifest size limit")
    description = {
        "topology_version": 1,
        "capture_sha256": _sha(raw_capture),
        "executables": executable,
        "symlinks": sorted(links),
    }
    if native_limit is not None:
        description.update(topology_version=2, max_native_file_bytes=native_limit, large_files=large_files)
    topology = _encoded(description)
    if len(topology) > MAX_MANIFEST_BYTES:
        raise ValueError("Native topology sidecar exceeds its manifest size limit")
    return raw_capture, topology


def _members(topology: dict[str, Any], role: str, files: set[str]) -> set[str]:
    paths = topology[role]
    if (
        not isinstance(paths, list)
        or any(not isinstance(path, str) or path not in files for path in paths)
        or paths != sorted(set(paths))
    ):
        raise ValueError(f"Native topology has invalid {role}")
    return set(paths)


class LargeFile(NamedTuple):
    size: int
    sha256: str


def _logical_inventory(
    topology: dict[str, Any], manifest: dict[str, Any]
) -> tuple[set[str], set[str], dict[str, LargeFile]]:
    payloads = manifest["files"]
    files = set(payloads)
    directories = set(manifest["directories"])
    if topology["topology_version"] == 1:
        return files, directories, {}

    policy = manifest["policy"]
    maximum = policy["max_file_bytes"]
    native_limit = _native_file_limit(topology["max_native_file_bytes"], policy)
    declared = topology["large_files"]
    if not isinstance(declared, dict) or len(declared) > len(files):
        raise ValueError("Native topology has invalid large files")
    extra_files = {name for name in files if _chunk_path(name)}
    extra_directories = {name for name in directories if _chunk_path(name)}
    files -= extra_files
    directories -= extra_directories
    expected_extras: set[str] = set()
    large_files = {}
    for name, identity in declared.items():
        if (
            name not in files
            or not isinstance(identity, dict)
            or set(identity) != {"bytes", "sha256"}
            or type(identity["bytes"]) is not int
            or not maximum < identity["bytes"] <= native_limit
            or not isinstance(identity["sha256"], str)
            or not re.fullmatch(r"[a-f0-9]{64}", identity["sha256"])
        ):
            raise ValueError(f"Native topology has an invalid large file: {name}")
        size = identity["bytes"]
        if (size - 1) // maximum > len(extra_files):
            raise ValueError(f"Native topology has incomplete chunks: {name}")
        for part, length in _parts(name, size, maximum):
            if part not in payloads or payloads[part]["bytes"] != length:
                raise ValueError(f"Native topology has a missing or mis-sized chunk: {part}")
            if part != name:
                expected_extras.add(part)
        large_files[name] = LargeFile(size, identity["sha256"])
    if expected_extras != extra_files or extra_directories != ({CHUNK_DIRECTORY} if expected_extras else set()):
        raise ValueError("Native topology has an undeclared chunk path")
    return files, directories, large_files


def _join_file(tree: Path, name: str, destination: Path, identity: LargeFile, manifest: dict[str, Any]) -> None:
    digest = hashlib.sha256()
    with destination.open("wb") as stream:
        for part, _ in _parts(name, identity.size, manifest["policy"]["max_file_bytes"]):
            raw = _read_file(tree, part, manifest["files"][part])
            digest.update(raw)
            stream.write(raw)
    if digest.hexdigest() != identity.sha256:
        raise ValueError(f"Reassembled native file differs from its topology digest: {name}")


def materialize(tree: Path, capture: bytes, metadata: bytes, digest: str, output: Path) -> dict[str, Any]:
    """Restore ordinary files, executability and links on POSIX and verify the completed tree.

    Parameters
    ----------
    tree : Path
        Closed ordinary-byte tree restored from the handoff.
    capture : bytes
        UTF-8 submission capture bytes expected by the topology sidecar.
    metadata : bytes
        UTF-8 topology sidecar bytes produced by projection.
    digest : str
        Independently retained lowercase SHA-256 for the topology sidecar.
    output : Path
        Fresh native output directory disjoint from the transport tree.

    Returns
    -------
    dict
        `topology_materialized` status, `capture_sha256`, `topology_sha256`,
        and `files`, `executables` and `symlinks` counts.

    Raises
    ------
    OSError
        If the transport tree cannot be read or the native output cannot be
        written.
    ValueError
        If the capture, sidecar, namespace or payload identities disagree, a
        link target is unsupported or the restored tree differs on readback.
        An incomplete output created by this call is removed.
    """
    _require_posix()
    _disjoint(tree, output)
    if not 0 < len(metadata) <= MAX_MANIFEST_BYTES or _sha(metadata) != digest:
        raise ValueError("Topology bytes differ from the controller's digest")
    if not 0 < len(capture) <= MAX_MANIFEST_BYTES:
        raise ValueError("Capture exceeds its manifest size limit")
    topology, manifest = (strict_json(raw.decode("utf-8")) for raw in (metadata, capture))
    if (
        not isinstance(topology, dict)
        or type(topology.get("topology_version")) is not int
        or topology["topology_version"] not in (1, 2)
        or set(topology) != TOPOLOGY_FIELDS | (LARGE_FILE_FIELDS if topology["topology_version"] == 2 else set())
        or topology.get("capture_sha256") != _sha(capture)
        or not isinstance(manifest, dict)
    ):
        raise ValueError("Topology metadata differs from the completed capture")
    manifest = validate_manifest(manifest, collection_policy(manifest.get("policy")))
    files, directories, large_files = _logical_inventory(topology, manifest)
    executables = _members(topology, "executables", files)
    links = _members(topology, "symlinks", files)
    if executables & links:
        raise ValueError("Native topology marks a link as executable")
    if links & large_files.keys():
        raise ValueError("Native topology marks a chunked file as a link")
    _inventory(tree, manifest)
    regular = files - links
    output.mkdir()
    try:
        for name in sorted(directories):
            (output / name).mkdir()
        directories.add("")
        for name in sorted(files):
            dest = output / name
            if name in links:
                target = _read_file(tree, name, manifest["files"][name]).decode("utf-8")
                _check_target(name, target, directories, regular)
                dest.symlink_to(target)
            else:
                if name in large_files:
                    _join_file(tree, name, dest, large_files[name], manifest)
                else:
                    dest.write_bytes(_read_file(tree, name, manifest["files"][name]))
                if name in executables:
                    mode = stat.S_IMODE(dest.stat().st_mode)
                    dest.chmod(mode | ((mode & 0o444) >> 2) | stat.S_IXUSR)
        # The input digests bind the original JSON bytes. A new projection uses
        # canonical JSON even if the verified input contained other whitespace.
        capture_digest = _sha(_encoded(manifest))
        topology_digest = _sha(_encoded({**topology, "capture_sha256": capture_digest}))
        _check_projection(
            output, manifest["policy"], topology.get("max_native_file_bytes"), capture_digest, topology_digest
        )
    except BaseException:
        shutil.rmtree(output)
        raise
    return {
        "status": "topology_materialized",
        "capture_sha256": _sha(capture),
        "topology_sha256": digest,
        "files": len(regular),
        "executables": len(executables),
        "symlinks": len(links),
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser without running the command.

    Returns
    -------
    argparse.ArgumentParser
        A fresh parser for ``transfer_benchmark_topology.py``.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    prepare = commands.add_parser("project", help="Project a closed POSIX tree into the byte handoff.")
    check = commands.add_parser("verify", help="Recheck a closed native tree against a retained projection receipt.")
    check.add_argument("--receipt", type=Path, required=True)
    for scan in (prepare, check):
        scan.add_argument("--source", type=Path, required=True)
        scan.add_argument("--policy", type=Path)
        scan.add_argument(
            "--max-native-file-bytes", type=int, help="Bound a native file before splitting it into transport parts."
        )
    replay = commands.add_parser("materialize", help="Restore native file kinds from a verified byte tree.")
    replay.add_argument("--tree", type=Path, required=True)
    replay.add_argument("--capture", type=Path, required=True)
    replay.add_argument("--topology", type=Path, required=True)
    replay.add_argument("--topology-sha256", required=True)
    for command in (prepare, replay):
        command.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run one native topology command and print its JSON result.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments without the script name. None reads the process
        argument list.

    Returns
    -------
    int
        Zero for a completed command or two for a reported validation or I/O
        failure. Argument parsing uses argparse's usual exit behavior.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.operation in ("project", "verify"):
            policy = default_collection_policy()
            if args.policy:
                raw_policy = _read_manifest(args.policy)
                if len(raw_policy) > MAX_MANIFEST_BYTES:
                    raise ValueError("Collection policy exceeds its manifest size limit")
                policy = strict_json(raw_policy.decode("utf-8"))
            if args.operation == "verify":
                result = verify(
                    args.source, _read_manifest(args.receipt), policy, max_native_file_bytes=args.max_native_file_bytes
                )
            else:
                result = project(args.source, args.output, policy, max_native_file_bytes=args.max_native_file_bytes)
        else:
            result = materialize(
                args.tree,
                _read_manifest(args.capture),
                _read_manifest(args.topology),
                args.topology_sha256,
                args.output,
            )
    except (OSError, ValueError) as error:
        print(_encoded({"status": "topology_unverified", "error": str(error)}).decode("utf-8"), end="")
        return 2
    print(_encoded(result).decode("utf-8"), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
