from __future__ import annotations

import gzip
import hashlib
import io
import json
import tarfile
import zlib
from pathlib import Path

import pytest
from _native_image_archive import validate_image_archive
from _native_trial_plan import ROOT, execution_sources
from grade_swe_skills_submission import source_hashes


def archive_fixture(path: Path, change: str = "", *, compressed: bool = True) -> tuple[str, str]:
    content = b"fixture application data\n"
    uncompressed = io.BytesIO()
    with tarfile.open(fileobj=uncompressed, mode="w") as inner:
        member = tarfile.TarInfo("app.txt")
        member.size = len(content)
        inner.addfile(member, io.BytesIO(content))
    layer_bytes = uncompressed.getvalue()
    layer = gzip.compress(layer_bytes, mtime=0) if compressed else layer_bytes
    diff_id = "0" * 64 if change == "diff-id" else hashlib.sha256(layer_bytes).hexdigest()
    digest = hashlib.sha256(layer).hexdigest()
    config = json.dumps(
        {
            "os": "windows" if change == "platform" else "linux",
            "architecture": "amd64",
            "rootfs": {"type": "layers", "diff_ids": ["sha256:" + diff_id]},
        }
    ).encode()
    identity = "sha256:" + hashlib.sha256(config).hexdigest()
    config_name = identity
    layer_name = digest + (".tar.gz" if compressed else ".tar")
    manifest = [{"Config": config_name, "RepoTags": [], "Layers": [layer_name]}]
    if change == "tag":
        manifest[0]["RepoTags"] = ["owner/existing:latest"]
    if change == "multiple":
        manifest *= 2
    entries = [(config_name, config), (layer_name, b"wrong layer" if change == "layer" else layer)]
    if change == "traversal":
        entries.append(("../outside", b"unexpected"))
    if change == "extra":
        entries.append(("a" * 64 + ".tar", b"undeclared"))
    if change == "duplicate":
        entries.append(entries[0])
    entries.append(("manifest.json", json.dumps(manifest).encode()))
    with tarfile.open(path, "w") as archive:
        for name, body in entries:
            member = tarfile.TarInfo(name)
            member.size = len(body)
            archive.addfile(member, io.BytesIO(body))
    return hashlib.sha256(path.read_bytes()).hexdigest(), identity


@pytest.mark.parametrize("compressed", [False, True])
def test_admits_one_untagged_content_addressed_linux_image(tmp_path: Path, compressed: bool) -> None:
    path = tmp_path / "image.tar"
    digest, identity = archive_fixture(path, compressed=compressed)
    validate_image_archive(path, digest, identity)


@pytest.mark.parametrize("compressed", [False, True])
def test_legacy_layer_contents_must_match_the_frozen_root_filesystem(tmp_path: Path, compressed: bool) -> None:
    path = tmp_path / "different-filesystem.tar"
    digest, identity = archive_fixture(path, "diff-id", compressed=compressed)
    with pytest.raises(ValueError, match="differ from the image filesystem identity"):
        validate_image_archive(path, digest, identity)


@pytest.mark.parametrize("change", ["platform", "tag", "multiple", "layer", "traversal", "extra", "duplicate"])
def test_rejects_archives_that_could_load_unintended_content(tmp_path: Path, change: str) -> None:
    path = tmp_path / "image.tar"
    digest, identity = archive_fixture(path, change)
    with pytest.raises(ValueError):
        validate_image_archive(path, digest, identity)


@pytest.mark.parametrize("changed", ["archive", "identity"])
def test_requires_both_archive_and_configuration_identity(tmp_path: Path, changed: str) -> None:
    path = tmp_path / "image.tar"
    digest, identity = archive_fixture(path)
    with pytest.raises(ValueError, match="differs"):
        validate_image_archive(
            path,
            "0" * 64 if changed == "archive" else digest,
            "sha256:" + "0" * 64 if changed == "identity" else identity,
        )


def oci_archive_fixture(
    path: Path, *, wrapped: bool = True, compressed_layers: bool = False, change: str = ""
) -> tuple[str, str]:
    records: dict[str, bytes] = {}

    def descriptor(body: bytes, media: str) -> dict[str, str | int]:
        digest = hashlib.sha256(body).hexdigest()
        records[f"blobs/sha256/{digest}"] = body
        return {"mediaType": f"application/vnd.oci.image.{media}", "size": len(body), "digest": "sha256:" + digest}

    def member_name(item: dict[str, str | int]) -> str:
        return f"blobs/sha256/{str(item['digest']).removeprefix('sha256:')}"

    uncompressed = io.BytesIO()
    with tarfile.open(fileobj=uncompressed, mode="w") as archive:
        root = tarfile.TarInfo("sample")
        root.type = tarfile.DIRTYPE
        archive.addfile(root)
    sample = uncompressed.getvalue()
    layer = descriptor(
        gzip.compress(sample, mtime=0) if compressed_layers else sample,
        "layer.v1.tar+gzip" if compressed_layers else "layer.v1.tar",
    )
    diff_id = hashlib.sha256(sample).hexdigest() if change != "filesystem" else "0" * 64
    config = descriptor(
        json.dumps(
            {
                "os": "linux",
                "architecture": "arm64" if change == "platform" else "amd64",
                "rootfs": {"type": "layers", "diff_ids": ["sha256:" + diff_id]},
            }
        ).encode(),
        "config.v1+json",
    )
    manifest = descriptor(
        json.dumps({"schemaVersion": 2, "config": config, "layers": [layer]}).encode(),
        "manifest.v1+json",
    )
    if change == "descriptor-size":
        manifest["size"] = 1
    index_entry = (
        {**manifest, "annotations": {"org.opencontainers.image.ref.name": "owner/fixture:latest"}}
        if change == "oci-tag"
        else manifest
    )
    layout = {
        "manifest.json": json.dumps(
            [
                {
                    "Config": member_name(config),
                    "RepoTags": ["owner/fixture:latest"] if change == "legacy-tag" else None,
                    "Layers": ["blobs/sha256/" + "0" * 64] if change == "legacy-layer" else [member_name(layer)],
                    "LayerSources": {str(layer["digest"]): layer},
                }
            ]
        ).encode(),
        "oci-layout": b'{"imageLayoutVersion":"1.0.0"}',
        "index.json": json.dumps({"schemaVersion": 2, "manifests": [index_entry]}).encode(),
    }
    if change == "blob-content":
        records[member_name(layer)] = sample + b"changed"
    with tarfile.open(path, "w:gz" if wrapped else "w") as archive:
        for name, body in {**layout, **records}.items():
            member = tarfile.TarInfo(name)
            member.size = len(body)
            archive.addfile(member, io.BytesIO(body))
    return hashlib.sha256(path.read_bytes()).hexdigest(), str(config["digest"])


@pytest.mark.parametrize("wrapped", [False, True])
@pytest.mark.parametrize("compressed_layers", [False, True])
def test_admits_docker_oci_archive_with_verified_filesystem(
    tmp_path: Path, wrapped: bool, compressed_layers: bool
) -> None:
    path = tmp_path / "oci-save.tar"
    digest, identity = oci_archive_fixture(path, wrapped=wrapped, compressed_layers=compressed_layers)
    validate_image_archive(path, digest, identity)


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ("filesystem", "filesystem identity"),
        ("platform", "platform is incompatible"),
        ("descriptor-size", "descriptor differs"),
        ("oci-tag", "must be untagged"),
        ("legacy-tag", "untagged OCI image"),
        ("legacy-layer", "untagged OCI image"),
        ("blob-content", "differs from its content address"),
    ],
)
def test_oci_payload_must_match_both_manifests_and_image_config(tmp_path: Path, change: str, error: str) -> None:
    path = tmp_path / "oci-save.tar.gz"
    digest, identity = oci_archive_fixture(path, change=change)
    with pytest.raises(ValueError, match=error):
        validate_image_archive(path, digest, identity)


@pytest.mark.parametrize(
    ("decoder", "error_type"),
    [
        ("has_oci_layout", tarfile.ReadError),
        ("validate_oci_image_archive", EOFError),
        ("validate_oci_image_archive", gzip.BadGzipFile),
        ("validate_oci_image_archive", zlib.error),
    ],
)
def test_archive_decoding_failure_uses_controller_error_contract(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, decoder: str, error_type: type[Exception]
) -> None:
    path = tmp_path / "oci-save.tar.gz"
    digest, identity = oci_archive_fixture(path, compressed_layers=True)
    failure = error_type("simulated decoder failure")

    def fail(*_args: object) -> None:
        raise failure

    monkeypatch.setattr(f"_native_image_archive.{decoder}", fail)
    with pytest.raises(ValueError, match="Could not decode local image archive") as error:
        validate_image_archive(path, digest, identity)
    assert error.value.__cause__ is failure


def test_image_archive_io_errors_keep_their_type(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "oci-save.tar.gz"
    digest, identity = oci_archive_fixture(path)
    failure = PermissionError("simulated archive read failure")

    def fail(*_args: object) -> None:
        raise failure

    monkeypatch.setattr("_native_image_archive.has_oci_layout", fail)
    with pytest.raises(PermissionError) as error:
        validate_image_archive(path, digest, identity)
    assert error.value is failure


def test_image_archive_validators_are_bound_to_grader_and_trial_evidence() -> None:
    names = ("tools/_native_image_archive.py", "tools/_native_oci_image_archive.py")
    expected = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in names}
    for sources in (source_hashes(), execution_sources()):
        assert {name: sources.get(name) for name in names} == expected
