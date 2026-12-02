import hashlib
import os
from pathlib import Path

import pytest
from _trial_collection_policy import default_collection_policy
from transfer_benchmark_submission import plan_handoff, restore, seal
from transfer_benchmark_topology import materialize, project

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Native POSIX topology")


def test_v1_byte_handoff_round_trips_native_topology(tmp_path: Path) -> None:
    source = tmp_path / "source"
    (source / "bin").mkdir(parents=True)
    (source / "bin/run").write_text("#!/bin/sh\n", encoding="utf-8")
    (source / "bin/run").chmod(0o644)
    (source / "bin/other").write_text("#!/bin/sh\n", encoding="utf-8")
    (source / "file-link").symlink_to("bin/run")
    (source / "dir-link").symlink_to("./bin/")
    base, candidate = tmp_path / "base", tmp_path / "submission"
    project(source, base, default_collection_policy())
    (source / "bin/run").chmod(0o755)
    (source / "file-link").unlink()
    (source / "file-link").symlink_to("bin/other")
    result = project(source, candidate, default_collection_policy())
    baseline = (base / "capture.json").read_bytes()
    submission = (candidate / "capture.json").read_bytes()
    meta = (candidate / "topology.json").read_bytes()
    handoff = plan_handoff(baseline, submission)
    assert set(handoff.delta["writes"]) == {"file-link"}
    bundle = tmp_path / "delta.tar"
    receipt = seal(handoff, candidate / "tree", bundle)
    byte_tree, out = tmp_path / "bytes", tmp_path / "native"
    restore(handoff, base / "tree", bundle, receipt["archive_sha256"], byte_tree)
    restored = materialize(byte_tree, submission, meta, result["topology_sha256"], out)
    assert restored["files"] == 2 and restored["executables"] == 1 and restored["symlinks"] == 2
    assert (out / "bin/run").stat().st_mode & 0o100
    assert not (out / "bin/other").stat().st_mode & 0o100
    assert os.readlink(out / "file-link") == "bin/other"
    assert os.readlink(out / "dir-link") == "./bin/"
    assert (out / "file-link").read_bytes() == (source / "bin/other").read_bytes()


@pytest.mark.parametrize("target", ["/", "../escape", "missing", "same", "dirlink/../same", "file/"])
def test_refuses_unqualified_link_resolution(tmp_path: Path, target: str) -> None:
    source = tmp_path / "source"
    (source / "dir").mkdir(parents=True)
    (source / "file").touch()
    (source / "dirlink").symlink_to("dir")
    (source / "same").symlink_to(target)
    destination = tmp_path / "output"
    with pytest.raises(ValueError, match="Link"):
        project(source, destination, default_collection_policy())
    assert not destination.exists()


def test_metadata_is_bound_to_capture_and_projected_bytes(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "original").write_bytes(b"data")
    (source / "link").symlink_to("original")
    projection, output = tmp_path / "projection", tmp_path / "native"
    result = project(source, projection, default_collection_policy())
    capture = (projection / "capture.json").read_bytes()
    metadata = (projection / "topology.json").read_bytes()
    tree = projection / "tree"
    with pytest.raises(ValueError, match="controller's digest"):
        materialize(tree, capture, metadata + b"\n", result["topology_sha256"], output)
    changed = metadata.replace(b'"capture_sha256":"', b'"capture_sha256":"0')
    with pytest.raises(ValueError, match="completed capture"):
        materialize(tree, capture, changed, hashlib.sha256(changed).hexdigest(), output)
    (tree / "link").write_bytes(b"modified")
    with pytest.raises(ValueError, match="Captured bytes differ"):
        materialize(tree, capture, metadata, result["topology_sha256"], output)
    assert not output.exists()


def test_link_counts_against_the_frozen_file_limit(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "file").touch()
    (source / "link").symlink_to("file")
    destination = tmp_path / "projection"
    policy = {**default_collection_policy(), "max_files": 1}
    with pytest.raises(ValueError, match="collection limits"):
        project(source, destination, policy)
    assert not destination.exists()
