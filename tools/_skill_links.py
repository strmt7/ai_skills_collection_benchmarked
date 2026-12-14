"""Distinguish local Markdown destinations from link-shaped text inside code."""

from __future__ import annotations

import re
from collections.abc import Iterator
from html.parser import HTMLParser
from pathlib import Path
from typing import NamedTuple
from urllib.parse import unquote

from markdown_it import MarkdownIt
from markdown_it.token import Token

# Retain the original conservative signal only within literal examples.
_EXAMPLE = re.compile(r"\[[^\[\]]+\]\(([^)]+)\)")
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*:")
_PARSER = MarkdownIt("commonmark")


class LinkReview(NamedTuple):
    """Unresolved targets by syntax, with linked destinations taking precedence."""

    linked: list[str]
    examples: list[str]

    def targets(self) -> list[str]:
        """Retain a deterministic combined inventory for readiness checks."""
        return sorted(self.linked + self.examples)


class _HtmlDestinations(HTMLParser):
    """Collect anchors and images from literal HTML without rendering or fetching it."""

    def __init__(self) -> None:
        super().__init__()
        self.urls: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        key = {"a": "href", "img": "src"}.get(tag)
        if key:
            for name, value in attrs:
                if name == key:
                    if value:
                        self.urls.append(value)
                    break


def _destinations(tokens: list[Token]) -> Iterator[tuple[str, bool]]:
    for token in tokens:
        if token.type in {"link_open", "image"}:
            yield str(token.attrs["href" if token.type == "link_open" else "src"]), False
            # Nested markup in image descriptions contributes only to alt text.
            continue
        if token.type in {"html_inline", "html_block"}:
            parser = _HtmlDestinations()
            parser.feed(token.content)
            parser.close()
            for url in parser.urls:
                yield url, False
        elif token.type in {"code_inline", "code_block", "fence"}:
            for match in _EXAMPLE.finditer(token.content):
                yield match[1], True
        if token.children:
            yield from _destinations(token.children)


def local_urls(text: str) -> Iterator[tuple[str, bool]]:
    """Yield local Markdown URLs and code candidates before path decoding."""
    for raw, example in _destinations(_PARSER.parse(text)):
        raw = raw.strip()
        if raw and not raw.startswith(("//", "#", "?")) and not _SCHEME.match(raw):
            yield raw, example


def _available(root: Path, target: str, children: dict[Path, set[str]]) -> bool:
    """Check exact spelling on every host and never follow a link outside the skill."""
    if target.startswith("/") or "\\" in target or "\x00" in target:
        return False
    current = root
    for part in target.split("/"):
        if not current.is_dir():
            return False
        if part in ("", "."):
            continue
        if part == "..":
            if current == root:
                return False
            current = current.parent
            continue
        if current not in children:
            children[current] = {child.name for child in current.iterdir()}
        if part not in children[current]:
            return False
        current = current / part
        if current.is_symlink() or current.resolve() != current:
            return False
    return current.is_file() or current.is_dir()


def review_links(skill_dir: Path, text: str) -> LinkReview:
    """Classify unavailable paths once per skill without fetching remote resources.

    A code sample can describe a resource the skill needs. Keep it visible even
    though CommonMark does not turn it into a navigable link. Unescape the path
    only after removing literal query and fragment separators.
    """
    root = skill_dir.resolve()
    linked: set[str] = set()
    examples: set[str] = set()
    for raw, example in local_urls(text):
        target = unquote(raw.partition("#")[0].partition("?")[0])
        if target:
            (examples if example else linked).add(target)
    children: dict[Path, set[str]] = {}
    return LinkReview(
        sorted(path for path in linked if not _available(root, path, children)),
        sorted(path for path in examples - linked if not _available(root, path, children)),
    )
