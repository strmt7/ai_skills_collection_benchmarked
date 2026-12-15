"""Check the guides as shipped, with checkout-only resources unavailable."""

from __future__ import annotations

import posixpath
from urllib.parse import unquote, urlsplit

import pytest
from _package_citations import LOCAL_DOCS
from _skill_links import local_urls
from package_skills import ROOT, RUNTIME_PATHS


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
