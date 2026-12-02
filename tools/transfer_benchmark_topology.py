"""Project and restore POSIX file topology around a v1 byte handoff."""

from __future__ import annotations

import argparse
import os
import shutil
import stat
import time
from pathlib import Path, PurePosixPath
from typing import Any, NamedTuple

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


def _scan(root: Path, policy: dict[str, Any], deadline: float) -> dict[str, FileStamp]:
    _ordinary(root, directory=True)
    entries = {"": _stamp(root.lstat())}
    pending = [root]
    directory_count = file_count = total_bytes = path_bytes = 0
    while pending:
        with os.scandir(pending.pop()) as children:
            for child in children:
                path = Path(child.path)
                if time.monotonic() > deadline:
                    raise ValueError("Native topology projection timed out")
                name = relative_path(path.relative_to(root).as_posix(), workspace=True)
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
                    if info.st_size > policy["max_file_bytes"]:
                        raise ValueError(f"Native topology entry exceeds its size limit: {name}")
                    file_count += 1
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


def _portable_bytes(path: Path, expected: FileStamp) -> bytes:
    if stat.S_ISLNK(expected.mode):
        data = os.fsencode(os.readlink(path))
    else:
        no_follow, nonblocking = getattr(os, "O_NOFOLLOW", 0), getattr(os, "O_NONBLOCK", 0)
        if not (no_follow and nonblocking):
            raise ValueError("Host cannot open native source files without following links")
        fd = os.open(path, os.O_RDONLY | no_follow | nonblocking)
        with os.fdopen(fd, "rb") as stream:
            if _stamp(os.fstat(stream.fileno())) != expected:
                raise ValueError(f"Native topology entry changed: {path.name}")
            data = stream.read(expected.size + 1)
    if len(data) != expected.size or _stamp(path.lstat()) != expected:
        raise ValueError(f"Native topology entry changed: {path.name}")
    return data


def project(root: Path, output: Path, declared_policy: dict[str, Any]) -> dict[str, Any]:
    """Project a closed, controller-owned tree into ordinary byte payloads."""
    _require_posix()
    _disjoint(root, output)
    policy = collection_policy(declared_policy)
    deadline = time.monotonic() + policy["timeout_seconds"]
    entries = _scan(root, policy, deadline)
    directories = {name for name, info in entries.items() if stat.S_ISDIR(info.mode)}
    links = {name for name, info in entries.items() if stat.S_ISLNK(info.mode)}
    regular = set(entries) - directories - links
    executable = sorted(name for name in regular if entries[name].mode & stat.S_IXUSR)
    output.mkdir()
    try:
        tree = output / "tree"
        tree.mkdir()
        ordered_directories = sorted(directories - {""})
        for name in ordered_directories:
            (tree / name).mkdir()
        files = {}
        for name in sorted(regular | links):
            if time.monotonic() > deadline:
                raise ValueError("Native topology projection timed out")
            raw = _portable_bytes(root / name, entries[name])
            if name not in regular:
                _check_target(name, raw.decode("utf-8"), directories, regular)
            (tree / name).write_bytes(raw)
            files[name] = {"sha256": _sha(raw), "bytes": len(raw)}
        if _scan(root, policy, deadline) != entries:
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
            "total_bytes": sum(entries[name].size for name in files),
            "post_inventory_matches": True,
            "atomic_snapshot": False,
            "precondition": "All subject execution must be stopped before capture.",
        }
        raw_capture = _encoded(validate_manifest(capture, policy))
        if len(raw_capture) > MAX_MANIFEST_BYTES:
            raise ValueError("Native topology capture exceeds its manifest size limit")
        topology = _encoded(
            {
                "topology_version": 1,
                "capture_sha256": _sha(raw_capture),
                "executables": executable,
                "symlinks": sorted(links),
            }
        )
        (output / "capture.json").write_bytes(raw_capture)
        (output / "topology.json").write_bytes(topology)
    except BaseException:
        shutil.rmtree(output)
        raise
    return {"status": "topology_projected", "capture_sha256": _sha(raw_capture), "topology_sha256": _sha(topology)}


def _members(topology: dict[str, Any], role: str, files: set[str]) -> set[str]:
    paths = topology[role]
    if (
        not isinstance(paths, list)
        or any(not isinstance(path, str) or path not in files for path in paths)
        or paths != sorted(set(paths))
    ):
        raise ValueError(f"Native topology has invalid {role}")
    return set(paths)


def materialize(tree: Path, capture: bytes, metadata: bytes, digest: str, output: Path) -> dict[str, Any]:
    """Verify a byte handoff and reconstruct its declared native file kinds."""
    _require_posix()
    _disjoint(tree, output)
    if not 0 < len(metadata) <= MAX_MANIFEST_BYTES or _sha(metadata) != digest:
        raise ValueError("Topology bytes differ from the controller's digest")
    if not 0 < len(capture) <= MAX_MANIFEST_BYTES:
        raise ValueError("Capture exceeds its manifest size limit")
    topology, manifest = (strict_json(raw.decode("utf-8")) for raw in (metadata, capture))
    if (
        not isinstance(topology, dict)
        or set(topology) != {"topology_version", "capture_sha256", "executables", "symlinks"}
        or type(topology["topology_version"]) is not int
        or topology["topology_version"] != 1
        or topology["capture_sha256"] != _sha(capture)
        or not isinstance(manifest, dict)
    ):
        raise ValueError("Topology metadata differs from the completed capture")
    manifest = validate_manifest(manifest, collection_policy(manifest.get("policy")))
    files = set(manifest["files"])
    executables = _members(topology, "executables", files)
    links = _members(topology, "symlinks", files)
    if executables & links:
        raise ValueError("Native topology marks a link as executable")
    _inventory(tree, manifest)
    directories = set(manifest["directories"]) | {""}
    regular = files - links
    output.mkdir()
    try:
        for name in manifest["directories"]:
            (output / name).mkdir()
        for name, identity in sorted(manifest["files"].items()):
            raw = _read_file(tree, name, identity)
            dest = output / name
            if name in links:
                target = raw.decode("utf-8")
                _check_target(name, target, directories, regular)
                dest.symlink_to(target)
            else:
                dest.write_bytes(raw)
                if name in executables:
                    mode = stat.S_IMODE(dest.stat().st_mode)
                    dest.chmod(mode | ((mode & 0o444) >> 2) | stat.S_IXUSR)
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    prepare = commands.add_parser("project")
    prepare.add_argument("--source", type=Path, required=True)
    prepare.add_argument("--policy", type=Path)
    replay = commands.add_parser("materialize")
    replay.add_argument("--tree", type=Path, required=True)
    replay.add_argument("--capture", type=Path, required=True)
    replay.add_argument("--topology", type=Path, required=True)
    replay.add_argument("--topology-sha256", required=True)
    for command in (prepare, replay):
        command.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.operation == "project":
            policy = (
                strict_json(_read_manifest(args.policy).decode("utf-8")) if args.policy else default_collection_policy()
            )
            result = project(args.source, args.output, policy)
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
