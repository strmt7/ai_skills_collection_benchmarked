"""Verify a complete pinned Git tree through the native source handoff."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from zipfile import ZipFile

COLLECTION = Path(__file__).resolve().parents[4]
INVENTORY = "artifacts/research/2026-12-01/publisher-cohort-status/source-topology.json"
TASKS = ("clap-cli-patterns", "go-monads-mo", "pydicom-dicom-parsing", "graphql-schema-design", "mypy-type-checking")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git_blob(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest()


def git(git_dir: Path, *args: str, data: bytes | None = None) -> bytes:
    return subprocess.check_output(["git", "--git-dir", str(git_dir), *args], input=data, timeout=30)


def read_tree(git_dir: Path, expected: dict, relative_path) -> tuple[bytes, set[str], dict[str, tuple[str, str, int]]]:
    revision = expected["source_commit"]
    if git(git_dir, "rev-parse", revision + "^{tree}").decode().strip() != expected["tree"]:
        raise ValueError("Pinned Git tree differs from the cohort inventory")
    inventory = git(git_dir, "ls-tree", "-r", "-t", "-l", "-z", revision)
    modes: Counter[str] = Counter()
    directories = set()
    leaves = {}
    for entry in inventory.rstrip(b"\0").split(b"\0"):
        metadata, raw_path = entry.split(b"\t", 1)
        mode, kind, oid, size = metadata.decode("ascii").split()
        name = raw_path.decode("utf-8")
        relative_path(name, workspace=True)
        modes[mode] += 1
        if kind == "tree":
            directories.add(name)
        elif kind == "blob" and mode in {"100644", "100755", "120000"}:
            leaves[name] = (mode, oid, int(size))
        else:
            raise ValueError(f"Unsupported Git leaf {mode} at {name}")
    if modes != expected["modes"]:
        raise ValueError("Git mode inventory differs from the frozen cohort")
    return inventory, directories, leaves


def make_snapshot(git_dir: Path, root: Path, dirs: set[str], leaves: dict[str, tuple[str, str, int]]) -> None:
    objects = git(git_dir, "cat-file", "--batch", data="".join(f"{oid}\n" for _, oid, _ in leaves.values()).encode())
    root.mkdir()
    for name in sorted(dirs):
        (root / name).mkdir()
    offset = 0
    for name, (mode, oid, length) in leaves.items():
        header = f"{oid} blob {length}\n".encode()
        payload = offset + len(header)
        end = payload + length
        data = objects[payload:end]
        if objects[offset:payload] != header or objects[end : end + 1] != b"\n" or git_blob(data) != oid:
            raise ValueError(f"Git object bytes differ at {name}")
        offset = end + 1
        path = root / name
        if mode == "120000":
            path.symlink_to(os.fsdecode(data))
        else:
            path.write_bytes(data)
            path.chmod(int(mode, 8) & 0o777)
    if offset != len(objects):
        raise ValueError("Unexpected bytes after the Git object stream")


def verify_snapshot(root: Path, dirs: set[str], leaves: dict[str, tuple[str, str, int]]) -> None:
    visible = {
        (Path(parent) / name).relative_to(root).as_posix()
        for parent, directories, files in os.walk(root, followlinks=False)
        for name in directories + files
    }
    if visible != dirs | leaves.keys() or any(not stat.S_ISDIR((root / name).lstat().st_mode) for name in dirs):
        raise ValueError("Restored namespace differs from the pinned Git tree")
    for name, (mode, oid, length) in leaves.items():
        path = root / name
        actual = path.lstat().st_mode
        if mode == "120000" and stat.S_ISLNK(actual):
            data = os.fsencode(os.readlink(path))
        elif mode != "120000" and stat.S_ISREG(actual) and bool(actual & stat.S_IXUSR) == (mode == "100755"):
            data = path.read_bytes()
        else:
            raise ValueError(f"Restored file mode differs at {name}")
        if len(data) != length or git_blob(data) != oid:
            raise ValueError(f"Restored Git blob differs at {name}")


def build_and_read_dicom(native: Path, work: Path, source_epoch: int) -> dict:
    backend_version = version("flit-core")
    if backend_version != "3.12.0":
        raise ValueError("Install the Flit Core version in pydicom-build-lock.txt")
    wheels = work / "wheel"
    wheels.mkdir()
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            "-c",
            "import sys\nfrom flit_core.buildapi import build_wheel\nbuild_wheel(sys.argv[1])",
            str(wheels),
        ],
        cwd=native,
        env=dict(os.environ, SOURCE_DATE_EPOCH=str(source_epoch)),
        check=True,
        timeout=30,
    )
    (wheel,) = wheels.glob("*.whl")
    package = work / "package"
    with ZipFile(wheel) as archive:
        archive.extractall(package)
    for path in (package / "pydicom").rglob("*"):
        if path.is_file() and path.read_bytes() != (native / "src" / path.relative_to(package)).read_bytes():
            raise ValueError(f"Built package source differs at {path.relative_to(package)}")
    probe = Path(__file__).with_name("pydicom-smoke.py")
    observation = subprocess.check_output(
        [sys.executable, "-I", "-B", str(probe), str(package), str(work / "pydicom-profile")], timeout=25
    )
    return {
        "wheel": wheel.name,
        "wheel_sha256": sha256(wheel.read_bytes()),
        "flit_core": backend_version,
        "source_date_epoch": source_epoch,
        **json.loads(observation),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", choices=TASKS, required=True)
    parser.add_argument("--git-dir", type=Path, required=True, help="Git directory holding the pinned commit")
    parser.add_argument("--output", type=Path, required=True, help="New directory for the evidence")
    args = parser.parse_args()
    git_dir = args.git_dir.resolve(strict=True)
    output = args.output.resolve()
    inventory_doc = (COLLECTION / INVENTORY).read_bytes()
    expected = next(row for row in json.loads(inventory_doc)["projects"] if row["task_id"].split("/")[-1] == args.task)

    sys.path.insert(0, str(COLLECTION / "tools"))
    from _trial_collection_policy import default_collection_policy
    from _trial_protocol import relative_path
    from transfer_benchmark_submission import plan_handoff, restore, seal
    from transfer_benchmark_topology import materialize, project

    inventory, dirs, leaves = read_tree(git_dir, expected, relative_path)
    total = sum(length for _, _, length in leaves.values())
    policy = default_collection_policy()
    if total > policy["max_total_bytes"] or len(leaves) > policy["max_files"]:
        raise ValueError("Pinned source exceeds the selected v1 transfer limits")
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(output)
    if shutil.disk_usage(output.parent).free < 5 * total:
        raise ValueError("Insufficient space for snapshot, projection, archive, transport, and restored source")
    with tempfile.TemporaryDirectory(prefix="source-handoff-", dir=output.parent) as location:
        work = Path(location)
        source = work / "source"
        make_snapshot(git_dir, source, dirs, leaves)
        candidate = work / "candidate"
        receipt = project(source, candidate, policy)
        empty = work / "empty"
        empty.mkdir()
        baseline = work / "baseline"
        project(empty, baseline, policy)
        capture = (candidate / "capture.json").read_bytes()
        topology = (candidate / "topology.json").read_bytes()
        handoff = plan_handoff((baseline / "capture.json").read_bytes(), capture)
        archive = work / "delta.tar"
        sealed = seal(handoff, candidate / "tree", archive)
        if len(handoff.delta["writes"]) != len(leaves):
            raise ValueError("Source archive does not carry every tracked leaf")
        transported = work / "transported"
        restore(handoff, baseline / "tree", archive, sealed["archive_sha256"], transported)
        native = work / "native"
        restored = materialize(transported, capture, topology, receipt["topology_sha256"], native)
        verify_snapshot(native, dirs, leaves)
        smoke = None
        if args.task == "pydicom-dicom-parsing":
            source_epoch = int(git(git_dir, "show", "-s", "--format=%ct", expected["source_commit"]))
            smoke = build_and_read_dicom(native, work, source_epoch)
            verify_snapshot(native, dirs, leaves)
    report = {
        "schema_version": 1,
        "task_id": expected["task_id"],
        "repository": expected["source_repository"],
        "revision": expected["source_commit"],
        "tree": expected["tree"],
        "cohort_inventory_sha256": sha256(inventory_doc),
        "git_inventory_sha256": sha256(inventory),
        "verified_directories": len(dirs),
        "verified_git_blobs": len(leaves),
        "logical_bytes": total,
        "topology_version": json.loads(topology)["topology_version"],
        "capture_sha256": sha256(capture),
        "topology_sha256": receipt["topology_sha256"],
        "archive_sha256": sealed["archive_sha256"],
        "restored_executables": restored["executables"],
        "restored_symlinks": restored["symlinks"],
        "native_smoke": smoke,
        "counted_attempts": 0,
    }
    output.mkdir()
    (output / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({key: report[key] for key in ("task_id", "verified_git_blobs", "native_smoke")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
