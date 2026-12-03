"""Verify the frozen public Metabase source through the versioned POSIX handoff."""

import argparse
import importlib.util
import json
import shutil
import tempfile
import time
from pathlib import Path

from _trial_collection_policy import default_collection_policy
from _trial_protocol import relative_path
from transfer_benchmark_submission import plan_handoff, restore, seal
from transfer_benchmark_topology import materialize, project

repo = Path.cwd()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--git-dir", type=Path, required=True, help="Local Git directory containing the exact Metabase pin")
parser.add_argument("--output", type=Path, required=True, help="New JSON receipt path")
args = parser.parse_args()
bare = args.git_dir.resolve(strict=True)
result = args.output.resolve()
root = result.parent
root.mkdir(parents=True, exist_ok=True)
if result.exists():
    raise FileExistsError(result)
if shutil.disk_usage(root).free < 1_700_000_000:
    raise ValueError("The exact source control needs at least 1.7 GB of free storage")
reproducer_path = repo / "artifacts/research/2026-12-02/pinned-cpu-source-roundtrips/reproduce.py"
spec = importlib.util.spec_from_file_location("handoff_reproducer", reproducer_path)
assert spec is not None and spec.loader is not None
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)
inventory_path = repo / "artifacts/research/2026-12-01/publisher-cohort-status/source-topology.json"
cohort_raw = inventory_path.read_bytes()
expected = next(item for item in json.loads(cohort_raw)["projects"] if item["source_repository"] == "metabase/metabase")
inventory, dirs, leaves = helpers.read_tree(bare, expected, relative_path)
total = sum(size for _, _, size in leaves.values())
largest = max(size for _, _, size in leaves.values())
assert len(leaves) == 17897 and len(dirs) == 4485 and total == 269111560 and largest == 9465586
policy = {
    **default_collection_policy(),
    "policy_version": 2,
    "max_files": 18000,
    "max_directories": 4500,
    "max_total_bytes": total,
    "timeout_seconds": 300,
}
legacy = {key: value for key, value in policy.items() if key != "policy_version"}
legacy["max_files"] = 16384
start = time.monotonic()
steps = []


def checkpoint(stage):
    elapsed = round(time.monotonic() - start, 3)
    steps.append({"stage": stage, "elapsed_seconds": elapsed})
    print(json.dumps(steps[-1]), flush=True)


with tempfile.TemporaryDirectory(prefix="qualified-source-", dir=root) as tmp:
    work = Path(tmp)
    source = work / "source"
    helpers.make_snapshot(bare, source, dirs, leaves)
    checkpoint("exact source reconstruction")
    blocked = work / "legacy"
    try:
        project(source, blocked, legacy, max_native_file_bytes=largest)
    except ValueError as ex:
        assert "collection limits" in str(ex)
    else:
        raise AssertionError("The legacy capture unexpectedly accepted the large tree")
    assert not blocked.exists()
    checkpoint("legacy capture rejects full source")
    candidate = work / "candidate"
    receipt = project(source, candidate, policy, max_native_file_bytes=largest)
    checkpoint("version 2 capture project")
    empty = work / "empty"
    empty.mkdir()
    baseline = work / "baseline"
    project(empty, baseline, policy, max_native_file_bytes=largest)
    capture = (candidate / "capture.json").read_bytes()
    topology = (candidate / "topology.json").read_bytes()
    handoff = plan_handoff((baseline / "capture.json").read_bytes(), capture)
    assert handoff.submission["policy"] == policy and handoff.submission["collection_version"] == 1
    assert len(handoff.delta["writes"]) == 17898
    archive = work / "delta.tar"
    sealed = seal(handoff, candidate / "tree", archive)
    checkpoint("ordered archive seal")
    transport = work / "transport"
    restore(handoff, baseline / "tree", archive, sealed["archive_sha256"], transport)
    checkpoint("archive restore")
    native = work / "native"
    summary = materialize(transport, capture, topology, receipt["topology_sha256"], native)
    helpers.verify_snapshot(native, dirs, leaves)
    checkpoint("every original Git blob and mode verified")
data = {
    "source_commit": expected["source_commit"],
    "source_tree": expected["tree"],
    "cohort_sha256": helpers.sha256(cohort_raw),
    "git_inventory_sha256_with_sizes": helpers.sha256(inventory),
    "legacy_max_files_rejected_complete_source": True,
    "applied_policy": policy,
    "collection_version": handoff.submission["collection_version"],
    "projected_transport_parts": len(handoff.delta["writes"]),
    "topology_version": json.loads(topology)["topology_version"],
    "restored_files": summary["files"],
    "restored_directories": len(dirs),
    "verified_git_blobs": len(leaves),
    "restored_executables": summary["executables"],
    "restored_symlinks": summary["symlinks"],
    "total_bytes": total,
    "capture_sha256": helpers.sha256(capture),
    "topology_sha256": receipt["topology_sha256"],
    "handoff_archive_sha256": sealed["archive_sha256"],
    "performance_stages": steps,
    "publisher_evaluator_started": False,
    "counted_model_attempts": 0,
}
with result.open("x") as out:
    out.write(json.dumps(data, indent=2) + "\n")
print(
    json.dumps(
        {
            key: data[key]
            for key in (
                "restored_files",
                "verified_git_blobs",
                "projected_transport_parts",
                "total_bytes",
                "handoff_archive_sha256",
            )
        }
    )
)
