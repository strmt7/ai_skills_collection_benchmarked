"""Verify Docker's content-addressed OCI save layout without extracting it."""

from __future__ import annotations

import gzip
import hashlib
import io
import re
import tarfile
from dataclasses import dataclass
from typing import IO, Any

from _trial_transcript import strict_json

BLOB_PREFIX = "blobs/sha256/"
METADATA = {"index.json", "oci-layout", "manifest.json"}
DIRECTORIES = {"blobs", "blobs/sha256"}
DIGEST = re.compile(r"sha256:[a-f0-9]{64}")
MAX_METADATA_BYTES = 1024**2
MAX_IMAGE_BYTES = 4 * 1024**3
OCI_INDEX = "application/vnd.oci.image.index.v1+json"
OCI_MANIFEST = "application/vnd.oci.image.manifest.v1+json"
OCI_CONFIG = "application/vnd.oci.image.config.v1+json"
OCI_LAYER = "application/vnd.oci.image.layer.v1.tar"
TAG_ANNOTATIONS = {"org.opencontainers.image.ref.name", "io.containerd.image.name"}


@dataclass(frozen=True)
class Blob:
    size: int
    expanded_size: int
    diff_id: str
    compressed: bool


class DigestReader(io.BufferedIOBase):
    def __init__(self, source: IO[bytes]) -> None:
        self.source = source
        self.digest = hashlib.sha256()

    def read(self, size: int | None = -1) -> bytes:
        block = self.source.read(-1 if size is None else size)
        self.digest.update(block)
        return block


def has_oci_layout(stream: IO[bytes]) -> bool:
    with tarfile.open(fileobj=stream, mode="r|*") as archive:
        first = archive.next()
        if first is not None and first.name == "manifest.json" and first.size <= MAX_METADATA_BYTES:
            first = archive.next()
        return first is not None and (
            first.name in (METADATA - {"manifest.json"}) | DIRECTORIES or first.name.startswith(BLOB_PREFIX)
        )


def read_blob(source: IO[bytes], size: int, expected: str, remaining: int) -> tuple[Blob, bytes | None]:
    # TarFile returns a buffered reader, so peeking leaves the digest stream intact.
    compressed = isinstance(source, io.BufferedReader) and source.peek(2).startswith(b"\x1f\x8b")
    if compressed:
        stored = DigestReader(source)
        expanded_size = 0
        expanded = hashlib.sha256()
        with gzip.GzipFile(fileobj=stored) as layer:
            while block := layer.read(1024**2):
                expanded_size += len(block)
                if expanded_size > remaining:
                    raise ValueError("Image archive exceeds its expanded byte budget")
                expanded.update(block)
        digest, diff_id, data = stored.digest.hexdigest(), expanded.hexdigest(), None
    else:
        if size > remaining:
            raise ValueError("Image archive exceeds its expanded byte budget")
        expanded_size = size
        data = source.read() if size <= MAX_METADATA_BYTES else None
        stored_digest = hashlib.sha256(data or b"")
        if data is None:
            while block := source.read(1024**2):
                stored_digest.update(block)
        digest = stored_digest.hexdigest()
        diff_id = digest
    if "sha256:" + digest != expected:
        raise ValueError("Image archive blob differs from its content address")
    return Blob(size, expanded_size, "sha256:" + diff_id, compressed), data


def read_layout(archive: tarfile.TarFile) -> tuple[dict[str, Blob], dict[str, bytes]]:
    entries: set[str] = set()
    blobs = {}
    metadata = {}
    expanded_bytes = metadata_bytes = 0
    for member in archive:
        name = member.name
        if name in entries or len(entries) >= 512:
            raise ValueError("Duplicate or too many resources in the OCI archive")
        entries.add(name)
        if member.isdir() and name in DIRECTORIES:
            continue
        if not member.isfile() or not 0 <= member.size <= MAX_IMAGE_BYTES:
            raise ValueError("Unexpected OCI archive resource")
        source = archive.extractfile(member)
        assert source is not None
        with source:
            if name in METADATA:
                if member.size > MAX_METADATA_BYTES:
                    raise ValueError("Oversized OCI archive metadata")
                metadata[name] = source.read()
                continue
            expected = "sha256:" + name.removeprefix(BLOB_PREFIX)
            if not name.startswith(BLOB_PREFIX) or DIGEST.fullmatch(expected) is None:
                raise ValueError("Unexpected OCI archive resource")
            blob, data = read_blob(source, member.size, expected, MAX_IMAGE_BYTES - expanded_bytes)
            blobs[expected] = blob
            expanded_bytes += blob.expanded_size
            if data is not None:
                metadata_bytes += len(data)
                if metadata_bytes > 16 * MAX_METADATA_BYTES:
                    raise ValueError("OCI archive exceeds its metadata byte budget")
                metadata[expected] = data
    return blobs, metadata


def object_data(metadata: dict[str, bytes], key: str) -> dict[str, Any]:
    value = strict_json(metadata.get(key, b"null").decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("Missing or invalid OCI metadata")
    return value


def verified_descriptor(value: Any, blobs: dict[str, Blob], media_type: str) -> str:
    if (
        not isinstance(value, dict)
        or value.get("mediaType") != media_type
        or not isinstance(digest := value.get("digest"), str)
        or digest not in blobs
        or type(value.get("size")) is not int
        or value["size"] != blobs[digest].size
    ):
        raise ValueError("OCI descriptor differs from the verified blob")
    return digest


def require_untagged(*objects: dict[str, Any]) -> None:
    for item in objects:
        annotations = item.get("annotations", {})
        if not isinstance(annotations, dict) or TAG_ANNOTATIONS.intersection(annotations):
            raise ValueError("OCI image archive must be untagged")


def validate_oci_image_archive(archive: tarfile.TarFile, image_id: str) -> None:
    blobs, metadata = read_layout(archive)
    if object_data(metadata, "oci-layout").get("imageLayoutVersion") != "1.0.0":
        raise ValueError("Unsupported OCI image layout")
    index = object_data(metadata, "index.json")
    manifests = index.get("manifests")
    if (
        index.get("schemaVersion") != 2
        or index.get("mediaType", OCI_INDEX) != OCI_INDEX
        or not isinstance(manifests, list)
        or len(manifests) != 1
    ):
        raise ValueError("Expected exactly one OCI image")
    manifest_digest = verified_descriptor(manifests[0], blobs, OCI_MANIFEST)
    manifest = object_data(metadata, manifest_digest)
    require_untagged(index, manifests[0], manifest)
    if (
        manifest.get("schemaVersion") != 2
        or manifest.get("mediaType", OCI_MANIFEST) != OCI_MANIFEST
        or verified_descriptor(manifest.get("config"), blobs, OCI_CONFIG) != image_id
    ):
        raise ValueError("OCI image configuration differs from the declared identity")
    config = object_data(metadata, image_id)
    if config.get("os") != "linux" or config.get("architecture") != "amd64":
        raise ValueError("Local image platform is incompatible")
    layers = manifest.get("layers")
    if not isinstance(layers, list) or not 1 <= len(layers) <= 128:
        raise ValueError("Expected a bounded set of OCI image layers")
    names = []
    diff_ids = []
    for layer in layers:
        media = layer.get("mediaType") if isinstance(layer, dict) else None
        if media not in (OCI_LAYER, OCI_LAYER + "+gzip"):
            raise ValueError("Unsupported OCI layer format")
        digest = verified_descriptor(layer, blobs, media)
        if blobs[digest].compressed != (media == OCI_LAYER + "+gzip"):
            raise ValueError("OCI layer compression differs from its descriptor")
        names.append(BLOB_PREFIX + digest.removeprefix("sha256:"))
        diff_ids.append(blobs[digest].diff_id)
    rootfs = config.get("rootfs")
    if not isinstance(rootfs, dict) or rootfs.get("type") != "layers" or rootfs.get("diff_ids") != diff_ids:
        raise ValueError("OCI layer contents differ from the image filesystem identity")
    legacy = strict_json(metadata.get("manifest.json", b"null").decode("utf-8"))
    if not isinstance(legacy, list) or len(legacy) != 1 or not isinstance(legacy[0], dict):
        raise ValueError("Expected exactly one Docker save manifest")
    item = legacy[0]
    if (
        set(item) - {"Config", "RepoTags", "Layers", "LayerSources"}
        or "RepoTags" not in item
        or item["RepoTags"] not in (None, [])
        or item.get("Config") != BLOB_PREFIX + image_id.removeprefix("sha256:")
        or item.get("Layers") != names
        or ("LayerSources" in item and item["LayerSources"] != {layer["digest"]: layer for layer in layers})
    ):
        raise ValueError("Docker save manifest differs from the untagged OCI image")
