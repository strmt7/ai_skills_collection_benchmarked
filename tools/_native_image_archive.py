"""Validate a content-addressed, untagged local benchmark image before loading it."""

from __future__ import annotations

import gzip
import hashlib
import os
import re
import tarfile
import zlib
from pathlib import Path

from _native_oci_image_archive import MAX_IMAGE_BYTES, has_oci_layout, read_blob, validate_oci_image_archive
from _trial_transcript import strict_json


def validate_image_archive(path: Path, expected_sha256: str, image_id: str) -> None:
    """Admit one Linux AMD64 image without changing any existing engine tags."""
    if not re.fullmatch(r"[a-f0-9]{64}", expected_sha256) or not re.fullmatch(r"sha256:[a-f0-9]{64}", image_id):
        raise ValueError("Malformed local image digest")
    with path.open("rb") as stream:
        if not 0 < os.fstat(stream.fileno()).st_size <= 2 * 1024**3:
            raise ValueError("Local image archive exceeds its byte budget")
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected_sha256:
            raise ValueError("Local image archive differs from its declared digest")
        stream.seek(0)
        try:
            oci_layout = has_oci_layout(stream)
            stream.seek(0)
            with tarfile.open(fileobj=stream, mode="r|*" if oci_layout else "r:") as archive:
                if oci_layout:
                    validate_oci_image_archive(archive, image_id)
                else:
                    _validate_flat_image_archive(archive, image_id)
        except (tarfile.TarError, gzip.BadGzipFile, EOFError, zlib.error) as error:
            raise ValueError(f"Could not decode local image archive ({error})") from error


def _validate_flat_image_archive(archive: tarfile.TarFile, image_id: str) -> None:
    members: dict[str, tarfile.TarInfo] = {}
    for member in archive:
        if (
            not member.isfile()
            or member.name in members
            or len(members) >= 130
            or not re.fullmatch(r"manifest\.json|(?:sha256:)?[a-f0-9]{64}(?:\.json|\.tar(?:\.gz)?)?", member.name)
        ):
            raise ValueError("Unexpected local image archive resource")
        members[member.name] = member

    def read_metadata(name: str) -> bytes:
        if name not in members or members[name].size > 1024**2:
            raise ValueError("Missing or oversized image metadata")
        source = archive.extractfile(members[name])
        if source is None:
            raise ValueError("Missing image metadata bytes")
        with source:
            return source.read()

    manifest = strict_json(read_metadata("manifest.json").decode("utf-8"))
    if not isinstance(manifest, list) or len(manifest) != 1 or not isinstance(manifest[0], dict):
        raise ValueError("Expected exactly one local image")
    item = manifest[0]
    if set(item) != {"Config", "RepoTags", "Layers"} or item["RepoTags"] not in (None, []):
        raise ValueError("Local image archive must be untagged")
    config_name, layers = item["Config"], item["Layers"]
    if (
        not isinstance(config_name, str)
        or not isinstance(layers, list)
        or not 1 <= len(layers) <= 128
        or any(not isinstance(name, str) for name in layers)
        or len(set(layers)) != len(layers)
        or set(members) != {"manifest.json", config_name, *layers}
    ):
        raise ValueError("Image resources differ from the manifest")
    config_raw = read_metadata(config_name)
    if "sha256:" + hashlib.sha256(config_raw).hexdigest() != image_id:
        raise ValueError("Local image configuration differs from the declared identity")
    config = strict_json(config_raw.decode("utf-8"))
    if not isinstance(config, dict) or config.get("os") != "linux" or config.get("architecture") != "amd64":
        raise ValueError("Local image platform is incompatible")
    rootfs = config.get("rootfs")
    if (
        not isinstance(rootfs, dict)
        or rootfs.get("type") != "layers"
        or not isinstance(rootfs.get("diff_ids"), list)
        or len(rootfs["diff_ids"]) != len(layers)
        or any(
            not isinstance(value, str) or not re.fullmatch(r"sha256:[a-f0-9]{64}", value)
            for value in rootfs["diff_ids"]
        )
    ):
        raise ValueError("Local image filesystem metadata is inconsistent")
    remaining = MAX_IMAGE_BYTES
    for name, expected_diff_id in zip(layers, rootfs["diff_ids"], strict=True):
        if not re.fullmatch(r"[a-f0-9]{64}\.tar(?:\.gz)?", name):
            raise ValueError("Expected content-addressed image layers")
        member = members[name]
        source = archive.extractfile(member)
        if source is None:
            raise ValueError("Missing image layer bytes")
        expected_digest = "sha256:" + name.split(".", 1)[0]
        with source:
            layer, _ = read_blob(source, member.size, expected_digest, remaining)
        if layer.diff_id != expected_diff_id:
            raise ValueError("Local image layer contents differ from the image filesystem identity")
        remaining -= layer.expanded_size
