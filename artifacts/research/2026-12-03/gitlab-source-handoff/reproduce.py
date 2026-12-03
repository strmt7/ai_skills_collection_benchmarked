"""CPU-only exact GitLab tree projection, archive, and native restore."""

import argparse
import hashlib
import importlib.util
import json
import re
import shutil
import stat
import sys
import tarfile
import tempfile
import time
from collections import defaultdict
from pathlib import Path, PurePosixPath

SOURCE_COMMIT = "d91b0b33f4c63b5f4b7307059a9b70d9b82a7b41"
SOURCE_TREE = "d951fab7e4661162a0bdfa56da30659579a4d5aa"
SOURCE_ARCHIVE_SHA256 = "29b78797724f9be191870498f78c122de9ec3d447e101e45eae17cf96602bfb0"
REPLACEMENT_GIT_BLOB = "0c5e2c439ae34fe05d529efc85e6cd4930f92e1b"
REPLACEMENT_PATH = "spec/fixtures/emails/valid_reply_signed_smime.eml"
COLLECTION = Path(__file__).resolve().parents[4]


def load_source_helpers():
    path = COLLECTION / "artifacts/research/2026-12-02/pinned-cpu-source-roundtrips/reproduce.py"
    spec = importlib.util.spec_from_file_location("source_handoff_reproducer", path)
    if spec is None or spec.loader is None:
        raise ValueError("Pinned source helpers are missing")
    helpers = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helpers)
    return helpers


def tree_identity(directories, leaves):
    """Rebuild Git's ordered tree objects from the archive paths and blob identities."""
    children = defaultdict(list)
    for path, (mode, digest, _) in leaves.items():
        parent, _, name = path.rpartition("/")
        children[parent].append((name.encode("utf-8"), mode.encode("ascii"), digest))
    for path in sorted(directories | {""}, key=lambda name: (name.count("/"), name), reverse=True):
        entries = []
        for name, mode, digest in sorted(
            children.pop(path, ()), key=lambda row: row[0] + (b"/" if row[1] == b"40000" else b"")
        ):
            entries.append(mode + b" " + name + b"\0" + bytes.fromhex(digest))
        body = b"".join(entries)
        digest = hashlib.sha1(f"tree {len(body)}\0".encode("ascii") + body, usedforsecurity=False).hexdigest()
        if not path:
            if children:
                raise ValueError("The archive contains undeclared parent directories")
            return digest
        parent, _, name = path.rpartition("/")
        children[parent].append((name.encode("utf-8"), b"40000", digest))
    raise ValueError("The archive has no root tree")


def snapshot(archive_path, archive_digest, replacement, source, git_blob, relative_path):
    source.mkdir()
    directories = set()
    leaves = {}
    links = {}
    payload_bytes = 0
    with archive_path.open("rb") as stream:
        if not 0 < stream.seek(0, 2) <= 512 * 1024**2:
            raise ValueError("The source archive exceeds the compressed size bound")
        stream.seek(0)
        if hashlib.file_digest(stream, "sha256").hexdigest() != archive_digest:
            raise ValueError("The source archive differs from the declared SHA-256")
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r|gz") as archive:
            prefix = archive.next()
            if prefix is None or not prefix.isdir() or prefix.name != "gitlabhq-gitlabhq-d91b0b3":
                raise ValueError("The source archive has an unexpected root")
            while (member := archive.next()) is not None:
                archive_name = PurePosixPath(member.name)
                if archive_name.parts[:1] != (prefix.name,) or len(archive_name.parts) < 2:
                    raise ValueError("The source archive includes a path outside its root")
                name = relative_path(member.name.removeprefix(prefix.name + "/"), workspace=True)
                if name in directories or name in leaves or len(directories) + len(leaves) >= 77888:
                    raise ValueError("The source archive repeats paths or exceeds the pinned entry count")
                path = source / name
                parent = name.rpartition("/")[0]
                if parent and parent not in directories:
                    raise ValueError("The source archive is missing a preceding directory record")
                if member.isdir():
                    path.mkdir()
                    directories.add(name)
                    continue
                if member.issym():
                    mode = "120000"
                    data = member.linkname.encode("utf-8")
                    links[name] = member.linkname
                elif member.isfile() and 0 <= member.size <= 13_450_054:
                    mode = "100755" if member.mode & stat.S_IXUSR else "100644"
                    if name == REPLACEMENT_PATH:
                        data = replacement
                    else:
                        member_stream = archive.extractfile(member)
                        if member_stream is None:
                            raise ValueError("The source archive member has no byte stream")
                        with member_stream:
                            data = member_stream.read(member.size + 1)
                        if len(data) != member.size:
                            raise ValueError("An archive member differs from its declared size")
                else:
                    raise ValueError("The source archive contains an unsupported member")
                payload_bytes += len(data)
                if payload_bytes > 503_660_899:
                    raise ValueError("The source archive exceeds the pinned payload size")
                if mode != "120000":
                    path.write_bytes(data)
                    path.chmod(int(mode, 8) & 0o777)
                leaves[name] = (mode, git_blob(data), len(data))
    if len(directories) != 12102 or len(leaves) != 65786 or len(links) != 12:
        raise ValueError("The archive inventory differs from the frozen Git tree")
    if payload_bytes != 503_660_899 or tree_identity(directories, leaves) != SOURCE_TREE:
        raise ValueError("The restored archive does not match the pinned Git root tree")
    for name, target in links.items():
        (source / name).symlink_to(target)
    return directories, leaves


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True, help="Exact public publisher archive")
    parser.add_argument(
        "--archive-sha256",
        default=SOURCE_ARCHIVE_SHA256,
        help="Expected SHA-256 if the publisher recompressed the archive",
    )
    parser.add_argument(
        "--fixture-blob", type=Path, required=True, help="Raw bytes of the exact archived fixture Git blob"
    )
    parser.add_argument(
        "--temporary-root", type=Path, required=True, help="Existing directory with at least 1.43 GB free"
    )
    parser.add_argument("--output", type=Path, required=True, help="New JSON receipt path")
    args = parser.parse_args()

    sys.path.insert(0, str(COLLECTION / "tools"))
    from _trial_collection_policy import default_collection_policy
    from _trial_protocol import relative_path
    from transfer_benchmark_submission import plan_handoff, restore, seal
    from transfer_benchmark_topology import materialize, project

    helpers = load_source_helpers()
    private = args.temporary_root.resolve(strict=True)
    destination = args.output.resolve()
    if destination.exists():
        raise FileExistsError(destination)
    minimum_free = 2 * 688_357_376 + 48 * 1024**2
    if shutil.disk_usage(private).free < minimum_free:
        raise ValueError(f"Full source transfer needs {minimum_free} free temporary bytes")
    with args.fixture_blob.open("rb") as stream:
        replacement = stream.read(16138)
    if len(replacement) != 16137 or helpers.git_blob(replacement) != REPLACEMENT_GIT_BLOB:
        raise ValueError("The replacement fixture does not match the pinned Git blob")
    if re.fullmatch(r"[a-f0-9]{64}", args.archive_sha256) is None:
        raise ValueError("An expected archive SHA-256 must contain 64 lowercase hexadecimal digits")

    policy = {
        **default_collection_policy(),
        "policy_version": 3,
        "max_files": 66000,
        "max_directories": 12200,
        "max_total_bytes": 503660899,
        "timeout_seconds": 300,
    }
    largest = 13_450_054
    steps = []
    start = time.monotonic()

    def checkpoint(stage):
        steps.append({"stage": stage, "elapsed_seconds": round(time.monotonic() - start, 3)})
        print(json.dumps(steps[-1]), flush=True)

    with tempfile.TemporaryDirectory(prefix="qualified-source-", dir=private) as location:
        work = Path(location)
        source = work / "source"
        directories, leaves = snapshot(
            args.archive, args.archive_sha256, replacement, source, helpers.git_blob, relative_path
        )
        checkpoint("exact frozen Git restoration from verified archive and blob")
        for version, ceiling in ((None, 16384), (2, 24576)):
            smaller = {**policy, "max_files": ceiling}
            if version is None:
                smaller.pop("policy_version")
            else:
                smaller["policy_version"] = version
            uncreated = work / "too-small"
            try:
                project(source, uncreated, smaller, max_native_file_bytes=largest)
            except ValueError as exc:
                assert "exceeds its collection limits" in str(exc)
            else:
                raise AssertionError("Previous collection policy unexpectedly captured this source")
            assert not uncreated.exists()
        checkpoint("legacy and version 2 actual full-tree rejection")
        candidate = work / "candidate"
        projected = project(source, candidate, policy, max_native_file_bytes=largest)
        checkpoint("version 3 actual full-tree projection")
        shutil.rmtree(source)  # The exact verified archive and replacement Git object are retained.
        empty = work / "empty"
        empty.mkdir()
        baseline = work / "baseline"
        project(empty, baseline, policy, max_native_file_bytes=largest)
        capture = (candidate / "capture.json").read_bytes()
        topology = (candidate / "topology.json").read_bytes()
        handoff = plan_handoff((baseline / "capture.json").read_bytes(), capture)
        assert len(handoff.delta["writes"]) == 65787 and handoff.submission["total_bytes"] == 503660899
        assert len(handoff.submission["directories"]) == 12103 and handoff.submission["collection_version"] == 1
        packed = work / "delta.tar"
        sealed = seal(handoff, candidate / "tree", packed)
        packed_size = packed.stat().st_size
        checkpoint("all 65,787 byte payloads sealed and hashed")
        shutil.rmtree(candidate)  # The sealed archive and both capture buffers are already verified.
        transit = work / "transport"
        restored = restore(handoff, baseline / "tree", packed, sealed["archive_sha256"], transit)
        assert restored["total_bytes"] == 503660899
        checkpoint("sealed archive restored to closed transport tree")
        packed.unlink()  # The exact sealed contents were just verified and restored.
        reconstructed = work / "native"
        native = materialize(transit, capture, topology, projected["topology_sha256"], reconstructed)
        helpers.verify_snapshot(reconstructed, directories, leaves)
        checkpoint("all native paths, modes, and Git blob identities verified")

    report = {
        "source_commit": SOURCE_COMMIT,
        "source_tree": SOURCE_TREE,
        "official_archive_sha256": args.archive_sha256,
        "verified_git_override_blob": REPLACEMENT_GIT_BLOB,
        "verified_git_trees": len(directories) + 1,
        "verified_git_blobs": len(leaves),
        "native_directories": len(directories),
        "native_executables": native["executables"],
        "native_symlinks": native["symlinks"],
        "transport_parts": len(handoff.delta["writes"]),
        "total_referenced_bytes": restored["total_bytes"],
        "declared_policy": policy,
        "collection_version": handoff.submission["collection_version"],
        "topology_version": json.loads(topology)["topology_version"],
        "capture_manifest_bytes": len(capture),
        "capture_sha256": projected["capture_sha256"],
        "topology_manifest_bytes": len(topology),
        "topology_sha256": projected["topology_sha256"],
        "sealed_archive_bytes": packed_size,
        "archive_sha256": sealed["archive_sha256"],
        "legacy_and_version_2_rejected_complete_tree": True,
        "source_executed": False,
        "counted_model_attempts": 0,
        "steps": steps,
    }
    with destination.open("x") as out:
        out.write(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps({key: report[key] for key in ("verified_git_blobs", "transport_parts", "archive_sha256")}),
        flush=True,
    )


if __name__ == "__main__":
    main()
