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
INSTRUCTIONS = """---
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


def summary(text: str) -> str:
    """Keep the directory preview on one line inside a Markdown code span."""
    value = " ".join("".join(c if c.isprintable() and c != "`" else " " for c in text).split())
    return value if len(value) <= 144 else value[:143].rstrip() + "…"


def directory(skills: list[dict[str, Any]]) -> dict[str, bytes]:
    """Render a stable index and bounded pages from validated package entrypoints."""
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
        groups[category].append((PurePosixPath(skill["entrypoint"]).parent.name, preview))

    files = {ROUTER: INSTRUCTIONS.encode()}
    index = ["# Installed skills", "", "Choose a page by category and installed name.", ""]
    number = 0
    for category, entries in sorted(groups.items()):
        entries.sort()
        index.extend([f"## {category} ({len(entries)})", ""])
        for offset in range(0, len(entries), PAGE_SIZE):
            number += 1
            page = entries[offset : offset + PAGE_SIZE]
            label = page[0][0] if len(page) == 1 else f"{page[0][0]} – {page[-1][0]}"
            path = f"pages/{number:04d}.md"
            index.append(f"- [{label}]({path})")
            lines = [f"# {category}", "", "[All categories](../index.md)", ""]
            lines.extend(f"- [{name}](../skills/{name}/SKILL.md) `{preview}`" for name, preview in page)
            files["library/" + path] = ("\n".join(lines) + "\n").encode()
        index.append("")
    files["library/index.md"] = "\n".join(index).encode()
    return files
