"""Exercise portable skill selection in the Markdown a file-only client actually sees."""

from __future__ import annotations

import hashlib
import posixpath
from collections import Counter

import _package_library as library
import pytest
from markdown_it import MarkdownIt


def entry(name: str, category: str = "Tools") -> dict[str, str]:
    return {"entrypoint": f"library/skills/{name}/SKILL.md", "category": category, "preview": "Example"}


def links(files: dict[str, bytes], path: str) -> list[str]:
    return [
        posixpath.normpath(posixpath.join(posixpath.dirname(path), str(child.attrs["href"])))
        for token in MarkdownIt("commonmark").parse(files[path].decode())
        for child in token.children or []
        if child.type == "link_open"
    ]


def test_old_directory_bytes_and_new_names_are_independent():
    rows = [entry(f"task-{number:02}") for number in (3, 0, 9)]
    # Captured with the original exporter at 4e4f08e2. Includes the original final newline.
    legacy = library.directory(rows, version=1)
    assert {path: hashlib.sha256(data).hexdigest() for path, data in legacy.items()} == {
        library.ROUTER: "bc72690330911fb09b8e5883c5543b45d88e1e10954fdfb14cd1cfb1fa5335e4",
        "library/pages/0001.md": "191b0d6ca3aaff925984f160ab5706df64a98496365df27de905b9f5874f8ef3",
        "library/index.md": "bfe38ff223ddcd31e3b72e4c115cfa23a92b5d875668f788f88c9dc8ec7119bb",
    }
    current = library.directory(rows)
    assert b"task-00 task-03 task-09" in current["library/index.md"]
    assert current["library/pages/0001.md"] == legacy["library/pages/0001.md"]


@pytest.mark.parametrize("size", [1, 16, 17, 32, 99, 300])
def test_navigation_reaches_every_wrapper_once_without_losing_names(size):
    # Exercise the UTF-8 byte budget, not the length in code points.
    names = [f"task-{number:04}-" + "z" * 54 for number in range(size)]
    rows = [entry(name, "界" * 96) for name in names] + [entry("plain", "A & B")]
    rendered = library.directory(rows)
    assert rendered == library.directory(list(reversed(rows)))
    index = "library/index.md"
    hops = links(rendered, index)
    lists = [path for path in hops if path.startswith("library/names/")]
    if size >= 32:
        assert len(lists) >= 3 and lists == hops
    if size == 1:
        assert not lists
    wrappers = []
    visited = []
    for path in lists or [index]:
        assert len(rendered[path]) <= 2048
        pages = [p for p in links(rendered, path) if p != index]
        lines = [line for line in rendered[path].decode().splitlines() if line.startswith("- ")]
        for page, line in zip(pages, lines, strict=True):
            labels = line.split(") ", 1)[1].split()
            assert 0 < len(labels) <= 16
            assert links(rendered, page) == [index, *(f"library/skills/{name}/SKILL.md" for name in labels)]
            wrappers.extend(links(rendered, page)[1:])
            visited.append(page)
    assert Counter(wrappers) == Counter(row["entrypoint"] for row in rows)
    assert sorted(visited) == sorted(p for p in rendered if p.startswith("library/pages/"))


@pytest.mark.parametrize("version", [True, False, 2.0, "2", 0, None, 3.0, 4])
def test_unsupported_routing_is_rejected(version):
    with pytest.raises(ValueError, match="routing version"):
        library.directory([entry("example")], version=version)


@pytest.mark.parametrize("name", ["two words", "a" * 65, "a](", "x--y"])
def test_name_rows_require_canonical_aliases(name):
    with pytest.raises(ValueError, match="library name"):
        library.directory([entry(name)])
