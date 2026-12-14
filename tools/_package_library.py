"""Generate the portable library's single discovery skill and bounded directory pages."""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import PurePosixPath
from typing import Any

ROUTER = ".agents/skills/skill-library/SKILL.md"
PAGE_SIZE = 16
ROUTING = """Use [skill-library](.agents/skills/skill-library/SKILL.md) to find installed
skills on demand. You can also browse the [category index](library/index.md).
Individual skills live under `library/skills/` and are opened by path.
"""
# Older archives must still reconstruct their original router and page index.
_ORIGINAL_INSTRUCTIONS = """---
name: skill-library
description: Find and apply a task-specific skill from this installation. Use when asked for an installed skill by name or when choosing guidance for a focused task.
---

Apply the [mandatory agent tools](../../../docs/agent-tools.md).

1. If you know the installed name, open `../../../library/skills/<name>/SKILL.md`
   relative to this file. For a catalog ID, look up its exact entrypoint in
   [the manifest](../../../package-manifest.json) without loading the entire file into context.
2. Otherwise, choose the relevant [category](../../../library/index.md) and
   inspect its most promising page. Use descriptions only to select a match.
3. Check the selected ID in the [benchmark report](../../../docs/benchmark-results.md)
   for limitations. Read its wrapper and follow its linked instructions.
   Resolve each reference from the file containing it. Load only needed resources.
4. If no skill fits, say so and proceed with the task under the workspace rules.
   Verify the result against the user's requirements.
"""


ROUTING_VERSION = 2
NAME_LIST_BYTES = 2048
INSTRUCTIONS = """---
name: skill-library
description: Find an installed skill by name, ID or task. Use to select focused guidance.
---

Apply the [mandatory tools](../../../docs/agent-tools.md).

Open `../../../library/skills/<name>/SKILL.md` by name. For an ID, look up
its entrypoint in the [manifest](../../../package-manifest.json).
For a task, use the [index](../../../library/index.md) or search
`../../../library/pages/*.md` for matching descriptions. If no skill
fits, say so and continue under workspace rules.

Check [limitations](../../../docs/benchmark-results.md) by ID. Follow the
wrapper and linked instructions, resolve paths from each file and verify.
"""


def summary(text: str) -> str:
    """Keep the directory preview on one line inside a Markdown code span."""
    value = " ".join("".join(c if c.isprintable() and c != "`" else " " for c in text).split())
    return value if len(value) <= 144 else value[:143].rstrip() + "…"


def directory(skills: list[dict[str, Any]], *, version: int = ROUTING_VERSION) -> dict[str, bytes]:
    """Render a stable index and bounded pages from validated package entrypoints."""
    if type(version) is not int or version not in (1, ROUTING_VERSION):
        raise ValueError("Unsupported library routing version")
    groups: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for skill in skills:
        category, preview = skill.get("category"), skill.get("preview")
        if (
            not isinstance(category, str)
            or not re.fullmatch(r"[\w][\w ,&/-]{0,95}", category)
            or not isinstance(preview, str)
            or not 1 <= len(preview) <= 144
            or summary(preview) != preview
        ):
            raise ValueError("Invalid skill library category or preview")
        name = PurePosixPath(skill["entrypoint"]).parent.name
        if len(name) > 64 or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
            raise ValueError("Invalid skill library name")
        groups[category].append((name, preview))

    files: dict[str, bytes] = {}
    pages: dict[str, list[tuple[str, list[str]]]] = defaultdict(list)
    for category, entries in sorted(groups.items()):
        entries.sort()
        for offset in range(0, len(entries), PAGE_SIZE):
            page = entries[offset : offset + PAGE_SIZE]
            path = f"pages/{len(files) + 1:04d}.md"
            pages[category].append((path, [name for name, _ in page]))
            lines = [f"# {category}", "", "[All categories](../index.md)", ""]
            lines.extend(f"- [{name}](../skills/{name}/SKILL.md) `{preview}`" for name, preview in page)
            files["library/" + path] = ("\n".join(lines) + "\n").encode()

    if version == 1:
        files[ROUTER] = _ORIGINAL_INSTRUCTIONS.encode()
        index = ["# Installed skills", "", "Choose a page by category and installed name.", ""]
        for category, rows in pages.items():
            index.extend([f"## {category} ({len(groups[category])})", ""])
            index.extend(f"- [{_span(names)}]({path})" for path, names in rows)
            index.append("")
        files["library/index.md"] = "\n".join(index).encode()
    else:
        files[ROUTER] = INSTRUCTIONS.encode()
        files.update(_name_index(pages))
    return files


def _span(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{names[0]} – {names[-1]}"


def _row(label: str, path: str, names: list[str]) -> str:
    return f"- [{label}]({path}) " + " ".join(names) + "\n"


def _name_index(pages: dict[str, list[tuple[str, list[str]]]]) -> dict[str, bytes]:
    """Keep small selections together. Split larger lists at complete preview pages."""
    title = "# Installed skills\n"
    sections = [
        _row(category if len(rows) == 1 else f"{category} ({number}/{len(rows)})", path, names)
        for category, rows in pages.items()
        for number, (path, names) in enumerate(rows, 1)
    ]
    combined = (title + "\n" + "".join(sections)).encode()
    if len(combined) <= NAME_LIST_BYTES:
        return {"library/index.md": combined}

    files: dict[str, bytes] = {}
    index = [title]
    for category, rows in pages.items():
        heading = f"# {category}\n\n[All categories](../index.md)\n\n".encode()
        chunks: list[tuple[bytearray, list[str]]] = []
        for number, (path, names) in enumerate(rows, 1):
            line = _row(f"Page {number}", "../" + path, names).encode()
            if not chunks or len(chunks[-1][0]) + len(line) > NAME_LIST_BYTES:
                chunks.append((bytearray(heading), []))
            data, labels = chunks[-1]
            data.extend(line)
            labels.extend(names)
        for data, labels in chunks:
            path = f"names/{len(files) + 1:04d}.md"
            files["library/" + path] = bytes(data)
            label = category if len(chunks) == 1 else f"{category} ({_span(labels)})"
            index.append(f"- [{label}]({path})")
    files["library/index.md"] = ("\n".join(index) + "\n").encode()
    return files
