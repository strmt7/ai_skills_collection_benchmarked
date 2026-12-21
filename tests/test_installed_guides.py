"""Check the guides as shipped, with checkout-only resources unavailable."""

from __future__ import annotations

import json
import posixpath
from urllib.parse import unquote, urlsplit

import pytest
from _package_citations import LOCAL_DOCS, checkout_links, destinations
from _skill_links import local_urls
from package_skills import OVERLAY_MANIFEST, ROOT, RUNTIME_PATHS


def test_overlay_documents_use_only_declared_files_and_existing_citations() -> None:
    """Check each overlay independently, including repairs outside the maintained ZIP exporter."""
    manifest = json.loads((ROOT / OVERLAY_MANIFEST).read_bytes())
    for item in manifest["skills"]:
        root = item["overlay_path"]
        paths = item["package_file_sha256"]
        available = destinations(f"{root}/{path}" for path in paths)
        for path in paths:
            if not path.endswith(".md") or path.startswith("provenance/"):
                continue
            name = f"{root}/{path}"
            links = local_urls((ROOT / name).read_text(encoding="utf-8"))
            for url, target, _ in checkout_links(root, name, links, available):
                assert (ROOT / target).is_file(), f"{name}: {url}"


@pytest.mark.parametrize("name", [path for path in RUNTIME_PATHS if path.endswith(".md")])
def test_runtime_guide_links_resolve_in_the_minimal_package(name: str) -> None:
    """Runtime files must work without the optional Linux tools or any specific skill."""
    text = (ROOT / name).read_text(encoding="utf-8")
    missing = []
    for destination, example in local_urls(text):
        if example:
            continue
        path = unquote(urlsplit(destination).path)
        target = posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
        if target not in RUNTIME_PATHS and target not in LOCAL_DOCS:
            missing.append(destination)
    assert not missing, f"{name} links outside the portable runtime: {missing}"
