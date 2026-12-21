"""Bind citations in portable maintained Markdown to the exported collection revision."""

from __future__ import annotations

import hashlib
import posixpath
import re
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

import build_catalog
from _skill_links import local_urls

COLLECTION = next(track[2] for track in build_catalog.TRACKS if track[0] == "source-skill-repository")
COPIES = "provenance/checkout/"
MAX_DOCUMENT = 2 * 1024**2
LOCAL_DOCS = {"docs/agent-tools.md", "docs/benchmark-results.md", "README.md", "AGENTS.md"}


def destinations(names: Iterable[str]) -> set[str]:
    """Include implicit ZIP directories and preserve exact spelling on every host."""
    paths = set(names)
    return paths | {str(parent) for name in paths for parent in PurePosixPath(name).parents}


def checkout_links(
    root: str, name: str, links: Iterable[tuple[str, bool]], available: set[str]
) -> Iterator[tuple[str, str, str]]:
    """Check package-relative paths and yield checkout citations with their original suffixes."""
    for url, example in links:
        if example:
            continue
        encoded = urlsplit(url).path
        path = unquote(encoded)
        target = posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
        if target == root or target.startswith(root + "/"):
            if target not in available:
                raise ValueError(f"Missing package link in {name}: {url}")
            continue
        if target in LOCAL_DOCS:
            continue
        if not target.startswith(("docs/", "benchmarks/", "artifacts/research/")) or not re.fullmatch(
            r"[A-Za-z0-9._/-]+", target
        ):
            raise ValueError(f"Unsupported checkout citation in {name}: {url}")
        yield url, target, url[len(encoded) :]


def inline_body(body: str, source: str, entry: str) -> str:
    """Relocate local Markdown links without editing code examples or external URLs."""
    if not body.strip():
        raise ValueError(f"Missing maintained instructions in {source}")
    base = posixpath.relpath(posixpath.dirname(source), posixpath.dirname(entry))
    expected = Counter(local_urls(body))
    for (url, example), count in list(expected.items()):
        if example:
            continue
        path = urlsplit(url).path
        marker = f"]({url})"
        if not path or path.startswith("/") or body.count(marker) != count:
            raise ValueError(f"Cannot unambiguously relocate a local link in {source}: {url}")
        moved = posixpath.normpath(posixpath.join(base, path)) + url[len(path) :]
        body = body.replace(marker, f"]({moved})")
        del expected[url, False]
        expected[moved, False] += count
    if Counter(local_urls(body)) != expected:
        raise ValueError(f"Relocation changed an unintended reference in {source}")
    return body


def render(root: str, name: str, data: bytes, revision: str, available: set[str]) -> tuple[bytes, set[str]]:
    """Pin explicit checkout citations and preserve all other bytes, including line endings."""
    if len(data) > MAX_DOCUMENT:
        raise ValueError(f"Maintained Markdown exceeds the citation review limit: {name}")
    text = data.decode()
    before = Counter(local_urls(text))
    targets = set()
    for url, target, suffix in list(checkout_links(root, name, before, available)):
        marker = f"]({url})"
        if text.count(marker) != before[url, False]:
            raise ValueError(f"Ambiguous checkout citation in {name}: {url}")
        text = text.replace(marker, f"]({COLLECTION}/blob/{revision}/{target}{suffix})")
        del before[url, False]
        targets.add(target)
    if targets and Counter(local_urls(text)) != before:
        raise ValueError(f"Checkout citation changed an unintended reference in {name}")
    return text.encode(), targets


def verify(archive: ZipFile, files: dict[str, Any], roots: set[str], revision: str, *, copies: bool) -> set[str]:
    """Validate local references and replay rewritten views from their Git-backed copies."""
    derived: set[str] = set()
    available = destinations(files)
    for original, row in files.items():
        root = "/".join(original.split("/", 4)[:4])
        prefix = f"{root}/{COPIES}"
        if root not in roots or not original.startswith(prefix):
            continue
        if not copies:
            raise ValueError(f"Unexpected checkout copy: {original}")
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
        expected, targets = render(root, name, archive.read(original), revision, available)
        if not targets or hashlib.sha256(expected).hexdigest() != view.get("sha256"):
            raise ValueError(f"Installed citations differ from the checkout copy: {name}")
        derived.add(name)
    if copies and not derived:
        raise ValueError("Missing maintained checkout copies")
    for name in files:
        root = "/".join(name.split("/", 4)[:4])
        if root not in roots or name in derived or not name.endswith(".md") or name.startswith(root + "/provenance/"):
            continue
        if archive.getinfo(name).file_size > MAX_DOCUMENT:
            raise ValueError(f"Maintained Markdown exceeds the citation review limit: {name}")
        _, targets = render(root, name, archive.read(name), revision, available)
        if targets:
            raise ValueError(f"Missing checkout copy for {name}")
    return derived
