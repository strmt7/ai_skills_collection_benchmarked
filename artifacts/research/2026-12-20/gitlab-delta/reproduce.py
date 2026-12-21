"""Rebuild a changed GitLab tree from a frozen nonempty baseline on Linux."""

import argparse
import json
import runpy
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PIN = ROOT / "artifacts/research/2026-12-03/gitlab-source-handoff"
LARGEST = 13_450_054


def edit(source, leaves, git_blob):
    """Derive expected Git objects from independent byte and mode changes."""
    changed = "README.md"
    added = "handoff-control.txt"
    executable = min(path for path, (mode, _, _) in leaves.items() if mode == "100755")
    if leaves[changed][0] != "100644" or added in leaves:
        raise ValueError("Unexpected frozen source layout")
    updated = (source / changed).read_bytes() + b"\nLocal transfer control.\n"
    for path, data in ((changed, updated), (added, b"control\n")):
        (source / path).write_bytes(data)
        (source / path).chmod(0o644)
        leaves[path] = ("100644", git_blob(data), len(data))
    (source / executable).chmod(0o644)
    leaves[executable] = ("100644", *leaves[executable][1:])
    return sorted([added, changed]), executable


def exercise(work, archive, fixture):
    sys.path.insert(0, str(ROOT / "tools"))
    from _trial_protocol import relative_path
    from transfer_benchmark_submission import plan_handoff, restore, seal
    from transfer_benchmark_topology import materialize, project

    pin = runpy.run_path(str(PIN / "reproduce.py"))
    helpers = pin["load_source_helpers"]()
    original = json.loads((PIN / "controls.json").read_bytes())["pinned_gitlab_handoff"]
    with fixture.open("rb") as stream:
        blob = stream.read(16_138)
    if len(blob) != 16_137 or helpers.git_blob(blob) != pin["REPLACEMENT_GIT_BLOB"]:
        raise ValueError("Expected the pinned fixture blob")
    source = work / "source"
    directories, leaves = pin["snapshot"](
        archive, pin["SOURCE_ARCHIVE_SHA256"], blob, source, helpers.git_blob, relative_path
    )
    policy = original["declared_policy"].copy()
    policy["max_total_bytes"] += 1024**2
    baseline, submission = work / "baseline", work / "submission"
    before = project(source, baseline, policy, max_native_file_bytes=LARGEST)
    writes, mode_only = edit(source, leaves, helpers.git_blob)
    expected_tree = pin["tree_identity"](directories, leaves)
    after = project(source, submission, policy, max_native_file_bytes=LARGEST)
    shutil.rmtree(source)
    capture = (submission / "capture.json").read_bytes()
    topology = (submission / "topology.json").read_bytes()
    handoff = plan_handoff((baseline / "capture.json").read_bytes(), capture)
    if sorted(handoff.delta["writes"]) != writes or handoff.delta["deletes"]:
        raise ValueError("Unexpected byte delta")
    bundle = work / "delta.tar"
    sealed = seal(handoff, submission / "tree", bundle)
    shutil.rmtree(submission)
    restored = work / "restored"
    result = restore(handoff, baseline / "tree", bundle, sealed["archive_sha256"], restored)
    shutil.rmtree(baseline)
    native = work / "native"
    materialize(restored, capture, topology, after["topology_sha256"], native)
    helpers.verify_snapshot(native, directories, leaves)
    return {
        "baseline_tree": pin["SOURCE_TREE"],
        "submission_tree": expected_tree,
        "baseline": before,
        "submission": after,
        "policy": policy,
        "writes": writes,
        "mode_only": mode_only,
        "archive_sha256": sealed["archive_sha256"],
        "archive_bytes": bundle.stat().st_size,
        "submission_bytes": result["total_bytes"],
        "verified_git_blobs": len(leaves),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--fixture-blob", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="gitlab-delta-") as directory:
        if shutil.disk_usage(directory).free < 2_500_000_000:
            raise ValueError("Reserve 2.5 GB for three simultaneous trees and metadata")
        report = exercise(Path(directory), args.archive, args.fixture_blob)
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
