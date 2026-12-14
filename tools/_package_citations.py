"""Bind citations in portable maintained Markdown to the exported collection revision."""

from __future__ import annotations

import hashlib
import posixpath
import re
from collections import Counter
from typing import Any
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

import build_catalog
from _skill_links import local_urls

COLLECTION = next(track[2] for track in build_catalog.TRACKS if track[0] == "source-skill-repository")
COPIES = "provenance/checkout/"
MAX_DOCUMENT = 2 * 1024**2
LOCAL_DOCS = {"docs/agent-tools.md", "docs/benchmark-results.md", "README.md", "AGENTS.md"}


def render(root: str, name: str, data: bytes, revision: str) -> tuple[bytes, set[str]]:
    """Pin explicit checkout citations and preserve all other bytes, including line endings."""
    if len(data) > MAX_DOCUMENT:
        raise ValueError(f"Maintained Markdown exceeds the citation review limit: {name}")
    text = data.decode()
    before = Counter(local_urls(text))
    links = {url: count for (url, example), count in before.items() if not example}
    targets = set()
    for url, count in links.items():
        encoded = urlsplit(url).path
        path = unquote(encoded)
        target = posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
        if target == root or target.startswith(root + "/") or target in LOCAL_DOCS:
            continue
        if not target.startswith(("docs/", "benchmarks/", "artifacts/research/")) or not re.fullmatch(
            r"[A-Za-z0-9._/-]+", target
        ):
            raise ValueError(f"Unsupported checkout citation in {name}: {url}")
        marker = f"]({url})"
        if text.count(marker) != count:
            raise ValueError(f"Ambiguous checkout citation in {name}: {url}")
        suffix = url[len(encoded) :]
        text = text.replace(marker, f"]({COLLECTION}/blob/{revision}/{target}{suffix})")
        del before[url, False]
        targets.add(target)
    if targets and Counter(local_urls(text)) != before:
        raise ValueError(f"Checkout citation changed an unintended reference in {name}")
    return text.encode(), targets


def verify(archive: ZipFile, files: dict[str, Any], roots: set[str], revision: str) -> set[str]:
    """Rebuild each installed view from a distinct Git-backed checkout copy."""
    derived: set[str] = set()
    for original, row in files.items():
        root = "/".join(original.split("/", 4)[:4])
        prefix = f"{root}/{COPIES}"
        if root not in roots or not original.startswith(prefix):
            continue
        relative = original.removeprefix(prefix)
        name = f"{root}/{relative}"
        view = files.get(name)
        if (
            not relative.endswith(".md")
            or relative.startswith("provenance/")
            or not isinstance(row, dict)
            or not isinstance(view, dict)
            or "git_blob" in view
            or view.get("mode") != row.get("mode")
            or archive.getinfo(original).file_size > MAX_DOCUMENT
        ):
            raise ValueError(f"Invalid checkout copy for {name}")
        expected, targets = render(root, name, archive.read(original), revision)
        if not targets or hashlib.sha256(expected).hexdigest() != view.get("sha256"):
            raise ValueError(f"Installed citations differ from the checkout copy: {name}")
        derived.add(name)
    if not derived:
        raise ValueError("Missing maintained checkout copies")
    return derived
