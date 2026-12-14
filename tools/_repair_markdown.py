"""Restore literal examples while editing only demonstrably active inline destinations."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

from _skill_links import local_urls, review_links
from markdown_it import MarkdownIt

# This locates simple source spans only. CommonMark decides whether each is a link.
_INLINE = re.compile(r"(?P<image>!)?\[(?P<label>[^\[\]\n]*)\]\((?P<target>[^()\n]+)\)")
_PARSER = MarkdownIt("commonmark")


def literal_examples(text: str) -> list[tuple[str, str, str]]:
    """Retain the ordered language, kind and content of every literal example."""
    return [
        (part.type, part.info, part.content)
        for block in _PARSER.parse(text)
        for part in (block.children or [block])
        if part.type in {"code_inline", "code_block", "fence"}
    ]


def _path(url: str) -> str:
    return unquote(url.partition("#")[0].partition("?")[0])


def _links(text: str) -> Counter[str]:
    return Counter(_path(url) for url, example in local_urls(text) if not example)


def repair_markdown_links(text: str, skill_dir: Path) -> tuple[str, list[dict[str, str]]]:
    """Explain unavailable links without rewriting code, templates or escaped labels.

    Check candidate occurrences individually. The same destination can occur in
    both an example and prose. Unsupported markup stays unresolved for review.
    """
    missing = set(review_links(skill_dir, text).linked)
    actions: list[dict[str, str]] = []
    if not missing:
        return text, actions

    # Tag candidate destinations in a disposable copy. One parse distinguishes
    # identical spellings in prose and code without a full parse per match.
    original = _links(text)
    tags: dict[int, str] = {}

    def mark(match: re.Match[str]) -> str:
        target = match["target"].strip()
        if _path(target) not in missing:
            return match[0]
        tag = f"repair-at-{match.start()}/"
        key = tag + _path(target)
        while key in original:
            tag = "_" + tag
            key = "_" + key
        tags[match.start()] = key
        offset = match.start("target") - match.start()
        return match[0][:offset] + tag + target + ")"

    parsed = _links(_INLINE.sub(mark, text))
    removed: Counter[str] = Counter()

    def replace(match: re.Match[str]) -> str:
        target = match["target"].strip()
        path = _path(target)
        if match.start() not in tags or tags[match.start()] not in parsed:
            return match[0]
        label = match["label"].strip() or target
        kind = "image" if match["image"] else "markdown"
        actions.append({"type": f"replaced-missing-{kind}-link", "label": label, "target": target})
        removed[path] += 1
        what = "image" if match["image"] else "link"
        return f"{label} (unavailable local {what} target: {target})"

    revised = _INLINE.sub(replace, text)
    # Editing a nested label can activate a different destination or expose a
    # second repair on the next pass. Preserve the whole document for review
    # unless this edit removes all missing links and only those links.
    expected = Counter({path: count for path, count in original.items() if path not in missing})
    if (
        expected + removed != original
        or _links(revised) != expected
        or literal_examples(revised) != literal_examples(text)
    ):
        return text, []
    return revised, actions
