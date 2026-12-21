import hashlib
import json
import os
from pathlib import Path

import pytest
import transfer_benchmark_topology as topology
from _trial_collection_policy import default_collection_policy
from transfer_benchmark_submission import plan_handoff, restore, seal
from transfer_benchmark_topology import CHUNK_DIRECTORY, materialize, project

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
    checked = topology.verify(out, json.dumps(result).encode(), default_collection_policy())
    assert checked == {**result, "status": "topology_verified"}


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


@pytest.mark.parametrize("fault", ["bytes", "mode", "directory", "link"])
def test_materialize_discards_output_on_silent_destination_drift(tmp_path, monkeypatch, fault):
    source = tmp_path / "source"
    source.mkdir()
    (source / "run").write_bytes(b"abc")
    (source / "run").chmod(0o755)
    (source / "link").symlink_to("run")
    projection, output = tmp_path / "projection", tmp_path / "native"
    receipt = project(source, projection, default_collection_policy())
    write = Path.write_bytes
    expected = "topology" if fault in {"mode", "link"} else "capture"

    def altered_write(path, data):
        if fault == "directory":
            (output / "unexpected").mkdir()
        return write(path, b"abd" if fault == "bytes" else data)

    if fault == "mode":
        monkeypatch.setattr(Path, "chmod", lambda *args: None)
    elif fault == "link":
        monkeypatch.setattr(Path, "symlink_to", lambda path, target: write(path, target.encode()))
    else:
        monkeypatch.setattr(Path, "write_bytes", altered_write)
    with pytest.raises(ValueError, match=f"{expected} differs"):
        materialize(
            projection / "tree",
            (projection / "capture.json").read_bytes(),
            (projection / "topology.json").read_bytes(),
            receipt["topology_sha256"],
            output,
        )
    assert not output.exists()
    assert (source / "run").read_bytes() == (projection / "tree/run").read_bytes() == b"abc"


def test_materialize_keeps_bound_input_digests_when_json_layout_differs(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "sample").write_bytes(b"abc")
    projection = tmp_path / "projection"
    project(source, projection, default_collection_policy())
    capture = (projection / "capture.json").read_bytes() + b"\n"
    metadata = json.loads((projection / "topology.json").read_bytes())
    metadata["capture_sha256"] = hashlib.sha256(capture).hexdigest()
    raw = json.dumps(metadata, indent=2).encode()
    digest = hashlib.sha256(raw).hexdigest()
    result = materialize(projection / "tree", capture, raw, digest, tmp_path / "native")
    assert result["capture_sha256"] == metadata["capture_sha256"]
    assert result["topology_sha256"] == digest
    assert (tmp_path / "native/sample").read_bytes() == b"abc"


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


def test_large_file_delta_transfers_only_the_changed_chunk(tmp_path: Path) -> None:
    source = tmp_path / "source"
    (source / "bin").mkdir(parents=True)
    original = b"abcdefghij" * 2
    expected = original[:10] + b"X" + original[11:]
    (source / "bin/run").write_bytes(original)
    (source / "link").symlink_to("bin/run")
    policy = {**default_collection_policy(), "max_file_bytes": 8}
    base, candidate = tmp_path / "base", tmp_path / "candidate"
    project(source, base, policy, max_native_file_bytes=24)
    (source / "bin/run").write_bytes(expected)
    (source / "bin/run").chmod(0o755)
    result = project(source, candidate, policy, max_native_file_bytes=24)
    previous = (base / "capture.json").read_bytes()
    current = (candidate / "capture.json").read_bytes()
    metadata = (candidate / "topology.json").read_bytes()
    handoff = plan_handoff(previous, current)
    writes = handoff.delta["writes"]
    assert len(writes) == 1
    assert next(iter(writes)).startswith(CHUNK_DIRECTORY + "/")
    assert handoff.submission["collection_version"] == 1
    assert max(identity["bytes"] for identity in handoff.submission["files"].values()) == 8
    assert json.loads(metadata)["large_files"]["bin/run"]["bytes"] == len(expected)
    bundle = tmp_path / "delta.tar"
    seal_receipt = seal(handoff, candidate / "tree", bundle)
    transport, native = tmp_path / "bytes", tmp_path / "native"
    restore(handoff, base / "tree", bundle, seal_receipt["archive_sha256"], transport)
    restored = materialize(transport, current, metadata, result["topology_sha256"], native)
    assert restored["files"] == 1 and restored["executables"] == 1 and restored["symlinks"] == 1
    assert os.readlink(native / "link") == "bin/run"
    assert (native / "link").read_bytes() == expected
    assert (native / "bin/run").stat().st_mode & 0o100
    assert not (native / CHUNK_DIRECTORY).exists()
    receipt = json.dumps(result).encode()
    checked = topology.verify(native, receipt, policy, max_native_file_bytes=24)
    assert checked == {**result, "status": "topology_verified"}
    with pytest.raises(ValueError, match="topology differs"):
        topology.verify(native, receipt, policy, max_native_file_bytes=25)
    (native / "bin/run").write_bytes(expected[:-1] + b"!")
    with pytest.raises(ValueError, match="capture differs"):
        topology.verify(native, receipt, policy, max_native_file_bytes=24)


@pytest.mark.parametrize("change", ["mode", "link_kind", "target", "empty_directory", "bytes", "policy"])
def test_readback_rejects_drift_without_rewriting_source(tmp_path, change):
    source = tmp_path / "source"
    source.mkdir()
    run = source / "run"
    run.write_bytes(b"abc")
    run.chmod(0o644)
    (source / "alt").write_bytes(b"abc")
    link = source / "link"
    link.symlink_to("run")
    policy = default_collection_policy()
    receipt = json.dumps(project(source, tmp_path / "transport", policy)).encode()
    if change == "mode":
        run.chmod(0o755)
    elif change == "link_kind":
        link.unlink()
        link.write_bytes(b"run")
    elif change == "target":
        link.unlink()
        link.symlink_to("alt")
    elif change == "empty_directory":
        (source / "empty").mkdir()
    elif change == "bytes":
        run.write_bytes(b"abd")
    else:
        policy = {**policy, "max_files": policy["max_files"] - 1}
    kind = "topology" if change in {"mode", "link_kind"} else "capture"
    before = {p: p.lstat().st_ctime_ns for p in source.iterdir()}
    with pytest.raises(ValueError, match=f"{kind} differs"):
        topology.verify(source, receipt, policy)
    assert before == {p: p.lstat().st_ctime_ns for p in source.iterdir()}


def test_verify_cli_needs_only_a_receipt_and_frozen_source(tmp_path, capsys):
    root = tmp_path / "source"
    root.mkdir()
    (root / "a").write_bytes(b"abc")
    projection = tmp_path / "projection"
    assert topology.main(["project", "--source", str(root), "--output", str(projection)]) == 0
    raw = capsys.readouterr().out
    receipt = tmp_path / "receipt.json"
    receipt.write_text(raw)
    argv = ["verify", "--source", str(root), "--receipt", str(receipt)]
    assert topology.main(argv) == 0
    expected = json.loads(raw)
    assert json.loads(capsys.readouterr().out) == {**expected, "status": "topology_verified"}
    for bad in (
        b"",
        b"{}",
        raw.replace("topology_projected", "topology_verified").encode(),
        json.dumps({**expected, "capture_sha256": True}).encode(),
        json.dumps({**expected, "topology_sha256": "0" * 64}).encode(),
    ):
        receipt.write_bytes(bad)
        assert topology.main(argv) == 2
        assert json.loads(capsys.readouterr().out)["status"] == "topology_unverified"


def test_shrinking_a_large_file_removes_its_transport_parts(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "file").write_bytes(b"0123456789")
    policy = {**default_collection_policy(), "max_file_bytes": 4}
    base, candidate = tmp_path / "base", tmp_path / "candidate"
    project(source, base, policy, max_native_file_bytes=12)
    (source / "file").write_bytes(b"0123")
    report = project(source, candidate, policy, max_native_file_bytes=12)
    current = (candidate / "capture.json").read_bytes()
    handoff = plan_handoff((base / "capture.json").read_bytes(), current)
    assert handoff.delta["writes"] == {}
    assert len(handoff.delta["deletes"]) == 2
    bundle = tmp_path / "delta.tar"
    sealed = seal(handoff, candidate / "tree", bundle)
    transport, native = tmp_path / "transport", tmp_path / "native"
    restore(handoff, base / "tree", bundle, sealed["archive_sha256"], transport)
    topology = (candidate / "topology.json").read_bytes()
    materialize(transport, current, topology, report["topology_sha256"], native)
    assert sorted(path.name for path in native.iterdir()) == ["file"]
    assert (native / "file").read_bytes() == b"0123"


@pytest.mark.parametrize(
    ("limit", "overrides", "error"),
    [
        (None, {}, "size limit"),
        (16, {}, "size limit"),
        (24, {"max_files": 2}, "collection limits"),
        (24, {"max_directories": 1}, "projected collection limits"),
        (24, {"max_total_path_bytes": 20}, "projected collection limits"),
    ],
)
def test_chunking_keeps_explicit_capture_bounds(
    tmp_path: Path, limit: int | None, overrides: dict[str, int], error: str
) -> None:
    source = tmp_path / "source"
    (source / "bin").mkdir(parents=True)
    (source / "bin/file").write_bytes(b"x" * 17)
    policy = {**default_collection_policy(), "max_file_bytes": 8, **overrides}
    output = tmp_path / "out"
    with pytest.raises(ValueError, match=error):
        project(source, output, policy, max_native_file_bytes=limit)
    assert not output.exists()


def test_transport_directory_is_reserved_only_for_the_chunked_format(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / CHUNK_DIRECTORY).touch()
    policy = default_collection_policy()
    with pytest.raises(ValueError, match="reserved chunk directory"):
        project(source, tmp_path / "chunked", policy, max_native_file_bytes=16 * 1024**2)
    project(source, tmp_path / "legacy", policy)
    assert (tmp_path / "legacy/tree" / CHUNK_DIRECTORY).is_file()


@pytest.mark.parametrize("change", ["whole_digest", "undeclared_chunks"])
def test_chunk_metadata_must_match_all_parts_and_the_whole_file(tmp_path: Path, change: str) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "large").write_bytes(b"0123456789")
    policy = {**default_collection_policy(), "max_file_bytes": 4}
    projection, output = tmp_path / "projection", tmp_path / "native"
    project(source, projection, policy, max_native_file_bytes=12)
    capture = (projection / "capture.json").read_bytes()
    topology = json.loads((projection / "topology.json").read_bytes())
    if change == "whole_digest":
        topology["large_files"]["large"]["sha256"] = "0" * 64
        error = "differs from its topology digest"
    else:
        topology["large_files"].clear()
        error = "undeclared chunk path"
    forged = json.dumps(topology).encode()
    with pytest.raises(ValueError, match=error):
        materialize(projection / "tree", capture, forged, hashlib.sha256(forged).hexdigest(), output)
    assert not output.exists()


def test_project_cli_rejects_an_oversized_policy_even_with_valid_json(tmp_path, monkeypatch, capsys):
    root = tmp_path / "source"
    root.mkdir()
    output = tmp_path / "projected"
    policy = tmp_path / "policy.json"
    raw_policy = json.dumps(default_collection_policy()).encode("utf-8")
    bound = len(raw_policy)
    policy.write_bytes(raw_policy + b" ")
    monkeypatch.setattr(topology, "MAX_MANIFEST_BYTES", bound)

    status = topology.main(["project", "--source", str(root), "--policy", str(policy), "--output", str(output)])

    assert status == 2
    assert json.loads(capsys.readouterr().out) == {
        "status": "topology_unverified",
        "error": "Collection policy exceeds its manifest size limit",
    }
    assert not output.exists()
