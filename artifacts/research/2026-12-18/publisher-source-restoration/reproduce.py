"""Rebuild three frozen POSIX source trees from local Git objects without executing project code."""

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
from pathlib import Path

REPOSITORIES = ("facebookresearch/faiss", "nrwl/nx", "prometheus/prometheus")
LIMIT = 32 * 1024**2


def require(condition, label):
    if not condition:
        raise ValueError(label)


def git(store, *args, **kwargs):
    env = dict(
        PATH=os.environ["PATH"],
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_NO_REPLACE_OBJECTS="1",
        GIT_TERMINAL_PROMPT="0",
        GIT_NO_LAZY_FETCH="1",
        LC_ALL="C",
    )
    return subprocess.run(["git", "--git-dir", str(store), *args], env=env, check=True, timeout=180, **kwargs).stdout


def identity(kind, data):
    return hashlib.sha1(f"{kind} {len(data)}\0".encode() + data, usedforsecurity=False).hexdigest()


def inventory(task, store, relative_path):
    commit = task["source_commit"]
    raw = git(store, "cat-file", "commit", commit, stdout=subprocess.PIPE)
    require(identity("commit", raw) == commit, "Commit identity changed")
    require(raw.splitlines()[0] == ("tree " + task["source_tree"]).encode(), "Source root differs")
    listing = git(store, "ls-tree", "-r", "-t", "-z", "-l", commit, stdout=subprocess.PIPE)
    entries = {}
    counts = Counter()
    for entry in listing.removesuffix(b"\0").split(b"\0"):
        meta, path = entry.split(b"\t", 1)
        mode, kind, oid, size = meta.decode().split()
        name = relative_path(path.decode())
        require(name not in entries and ".git" not in name.casefold().split("/"), "Invalid source path")
        if mode == "040000":
            require(kind == "tree" and size == "-", "Invalid directory")
            length = 0
        else:
            require(mode in ("100644", "100755") and kind == "blob", "Expected ordinary Git file")
            length = int(size)
            require(0 <= length <= LIMIT, "Blob outside frozen size bounds")
        entries[name] = (mode, oid, length)
        counts[mode] += 1
    require(counts == task["source_modes"], "Mode counts differ")
    require(sum(v[2] for v in entries.values()) <= 512 * 1024**2, "Snapshot exceeds the byte limit")
    return entries


def verify(root, entries, expected_root):
    """Hash the filesystem independently, including names, child order and executable bits."""
    seen = set()

    def tree(folder):
        pieces = []
        for path in folder.iterdir():
            name = path.relative_to(root).as_posix()
            seen.add(name)
            info = path.lstat()
            directory = stat.S_ISDIR(info.st_mode)
            if directory:
                oid = tree(path)
                mode = "040000"
                size = 0
            else:
                require(stat.S_ISREG(info.st_mode) and info.st_size <= LIMIT, "Unexpected file type or size")
                mode = "100755" if info.st_mode & stat.S_IXUSR else "100644"
                oid = identity("blob", path.read_bytes())
                size = info.st_size
            require(entries.get(name) == (mode, oid, size), "Unexpected source entry: " + name)
            key = path.name.encode()
            pieces.append(
                (
                    key + (b"/" if directory else b""),
                    mode.lstrip("0").encode() + b" " + key + b"\0" + bytes.fromhex(oid),
                )
            )
        return identity("tree", b"".join(data for _, data in sorted(pieces)))

    require(tree(root) == expected_root and seen == entries.keys(), "Restored tree differs from frozen source")


def extract(store, entries, root):
    root.mkdir()
    requested = "".join(oid + "\n" for mode, oid, _ in entries.values() if mode != "040000")
    with tempfile.TemporaryFile(dir=root.parent) as stream:
        git(store, "cat-file", "--batch", input=requested.encode(), stdout=stream)
        stream.seek(0)
        for name, (mode, oid, length) in entries.items():
            dest = root / name
            if mode == "040000":
                dest.mkdir()
                continue
            require(stream.readline() == f"{oid} blob {length}\n".encode(), "Git batch header differs")
            data = stream.read(length)
            require(
                len(data) == length and stream.read(1) == b"\n" and identity("blob", data) == oid, "Bad Git payload"
            )
            with dest.open("xb") as out:
                out.write(data)
            dest.chmod(int(mode[-3:], 8))
        require(not stream.read(1), "Unexpected Git batch content")


def control(task, store, work):
    from _trial_collection_policy import default_collection_policy, relative_path
    from transfer_benchmark_submission import plan_handoff, restore, seal
    from transfer_benchmark_topology import materialize, project

    entries = inventory(task, store, relative_path)
    source = work / "source"
    extract(store, entries, source)
    verify(source, entries, task["source_tree"])
    blocked = []
    for name in entries:
        try:
            relative_path(name, workspace=True)
        except ValueError:
            blocked.append(name)
    policy = {
        **default_collection_policy(),
        "max_files": 16384,
        "max_directories": 16384,
        "max_total_bytes": 512 * 1024**2,
        "timeout_seconds": 300,
    }
    result = {
        k: task[k] for k in ("task_id", "repository", "source_commit", "source_tree", "source_modes", "tracked_leaves")
    }
    result.update(
        source_bytes=sum(v[2] for v in entries.values()),
        blocked_paths=blocked,
        source_root_verified=True,
        policy=policy,
        max_native_file_bytes=LIMIT,
    )
    candidate = work / "candidate"
    if blocked:
        require(blocked == ["AGENTS.md"], "Additional workspace conflicts")
        try:
            project(source, candidate, policy, max_native_file_bytes=LIMIT)
        except ValueError as exc:
            require(
                "must not introduce agent context or profiles" in str(exc) and not candidate.exists(),
                "Unexpected rejection",
            )
            verify(source, entries, task["source_tree"])
            return dict(result, status="workspace_refused", instruction_blob=entries["AGENTS.md"][1], reason=str(exc))
        raise ValueError("An instruction-bearing workspace was accepted")
    projected = project(source, candidate, policy, max_native_file_bytes=LIMIT)
    empty = work / "empty"
    empty.mkdir()
    baseline = work / "baseline"
    project(empty, baseline, policy, max_native_file_bytes=LIMIT)
    capture = (candidate / "capture.json").read_bytes()
    topology = (candidate / "topology.json").read_bytes()
    handoff = plan_handoff((baseline / "capture.json").read_bytes(), capture)
    bundle = work / "bundle.tar"
    sealed = seal(handoff, candidate / "tree", bundle)
    transit = work / "transit"
    restored = restore(handoff, baseline / "tree", bundle, sealed["archive_sha256"], transit)
    require(restored["total_bytes"] == result["source_bytes"], "Total bytes changed")
    native = work / "native"
    materialize(transit, capture, topology, projected["topology_sha256"], native)
    verify(native, entries, task["source_tree"])
    verify(source, entries, task["source_tree"])
    return dict(
        result,
        status="round_trip_verified",
        capture_sha256=projected["capture_sha256"],
        topology_sha256=projected["topology_sha256"],
        archive_sha256=sealed["archive_sha256"],
        parts=len(handoff.delta["writes"]),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--temporary-root", type=Path, required=True)
    args = parser.parse_args()
    require(
        os.name == "posix" and shutil.disk_usage(args.temporary_root).free >= 3 * 1024**3,
        "Use a POSIX workspace with at least 3 GiB free",
    )
    sys.path.insert(0, str(Path.cwd() / "tools"))
    from report_publisher_cohort import report

    cohort = report()
    results = []
    for repo in REPOSITORIES:
        (task,) = [t for t in cohort["tasks"] if t["repository"] == repo]
        with tempfile.TemporaryDirectory(dir=args.temporary_root) as folder:
            result = control(task, args.git_dir.resolve(strict=True), Path(folder))
        require(not Path(folder).exists(), "Scratch cleanup failed")
        results.append(result)
        print(repo, result["status"], result["source_bytes"], flush=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(
            {
                "selection_sha256": cohort["selection_sha256"],
                "tasks": results,
                "source_executed": False,
                "model_attempts": 0,
            },
            out,
            indent=2,
        )
        out.write("\n")


if __name__ == "__main__":
    main()
