"""Check public command output with a Git object graph and a Markdown consumer."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

from markdown_it import MarkdownIt

ROOT = Path(os.environ.get("WIKI_SKILLS", "included/improved/skills")).resolve()
PYTHON = os.environ.get("WIKI_PYTHON", sys.executable)
MERGE = "1e2a2278c049b64f34419ebdfb0643fb2bbbab0b"
BASE = "838f7d42636badc13c6da3c864c8ac1b48bbc5e1"


def run(skill, script, *args):
    return subprocess.run(
        [PYTHON, "-I", "-B", ROOT / skill / "scripts" / script, *args], capture_output=True, timeout=30
    )


class Display(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fields = []
        self.urls = []
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        if tag in {"h1", "h2", "a"}:
            self.fields.append("")
        if tag == "a":
            self.urls.append(dict(attrs)["href"])

    def handle_data(self, text):
        if self.fields:
            self.fields[-1] += text.strip("\n")


class Documentation(unittest.TestCase):
    def test_display_and_routes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            page = root / "notes and tips.md"
            page.write_bytes(b"# Intro\n")
            manifest = root / "index.json"
            target = "./notes%20and%20tips.md?view=1&mode=2#intro"
            for label in (
                "Résumé [v2]",
                "C# &copy; 2026",
                "List<T> and <Type>",
                "Use *name* or _name_",
                "Run `task`",
                "https://example.org/a",
                "A \\ B #",
            ):
                with self.subTest(label=label):
                    entry = dict(label=label, url=target)
                    manifest.write_text(
                        json.dumps(dict(title=label, sections=[dict(title=label, links=[entry])])), encoding="utf-8"
                    )
                    result = run("wiki-llms-index", "render_llms_txt.py", manifest)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    view = Display()
                    view.feed(MarkdownIt("commonmark").render(result.stdout.decode()))
                    self.assertEqual(view.fields, [label] * 3)
                    self.assertEqual(view.tags, ["h1", "h2", "ul", "li", "a"])
                    self.assertEqual(view.urls, [target])
                    for base in ("https://example.org/", "https://example.org/team/project/"):
                        self.assertEqual(urljoin(base + "llms.txt", view.urls[0]), base + target[2:])

    def test_expanded_export(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "guide.md").write_bytes(b"---\ntitle: Doc\n---\n# Sample\n\n*important*\n")
            entry = dict(label="Scope <T> & details", url="guide.md", source="guide.md")
            path = root / "input.json"
            path.write_text(
                json.dumps(dict(title="Docs", sections=[dict(title="Read", links=[entry])])), encoding="utf-8"
            )
            result = run("wiki-llms-index", "render_llms_txt.py", path, "--full")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(
                b'<doc title="Scope &lt;T&gt; &amp; details" path="guide.md">\n# Sample\n\n*important*\n</doc>',
                result.stdout,
            )


class History(unittest.TestCase):
    def test_release_partition(self):
        tip = "513d6f6223924c2e05d534a9f62de498f3203b26"
        start, middle, end = [f"{tip}~{distance}" for distance in (24, 13, 5)]

        def ids(a, b):
            report = run("wiki-changelog-evidence", "collect_changelog.py", "--base", a, "--head", b, "--limit", "100")
            self.assertEqual(report.returncode, 0, report.stderr)
            data = json.loads(report.stdout)
            self.assertFalse(data["shallow"] or data["truncated"])
            actual = [row["commit"] for row in data["commits"]]
            expected = (
                subprocess.check_output(["git", "--no-replace-objects", "rev-list", b, "^" + a, "--"], timeout=15)
                .decode()
                .splitlines()
            )
            self.assertCountEqual(actual, expected)
            return set(actual)

        early, late = ids(start, middle), ids(middle, end)
        self.assertTrue(early.isdisjoint(late))
        self.assertEqual(early | late, ids(start, end))

    def test_merged_history(self):
        pending = [MERGE]
        graph = {}
        while pending:
            oid = pending.pop()
            if oid == BASE or oid in graph:
                continue
            self.assertLess(len(graph), 20)
            raw = subprocess.check_output(["git", "--no-replace-objects", "cat-file", "commit", oid], timeout=10)
            header, body = raw.split(b"\n\n", 1)
            parents = [line.split()[1].decode() for line in header.splitlines() if line.startswith(b"parent ")]
            self.assertTrue(parents)
            graph[oid] = (parents, body.decode().splitlines()[0])
            pending.extend(parents)
        self.assertEqual(len(graph), 16)
        self.assertEqual(len(graph[MERGE][0]), 2)

        def collect(limit):
            result = run(
                "wiki-changelog-evidence",
                "collect_changelog.py",
                "--base",
                BASE,
                "--head",
                MERGE,
                "--limit",
                str(limit),
                "--repo-url",
                "https://github.com/strmt7/ai_skills_collection_benchmarked",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

        full = collect(len(graph))
        self.assertFalse(full["truncated"] or full["shallow"])
        records = full["commits"]
        self.assertCountEqual([row["commit"] for row in records], graph.keys())
        seen = set()
        for row in records:
            oid = row["commit"]
            parents, subject = graph[oid]
            self.assertTrue(seen.isdisjoint(parents))
            self.assertEqual(row["subject"], subject)
            self.assertEqual(
                row["commit_url"], "https://github.com/strmt7/ai_skills_collection_benchmarked/commit/" + oid
            )
            seen.add(oid)
        for size in (1, 4, len(graph) - 1):
            partial = collect(size)
            self.assertTrue(partial["truncated"])
            self.assertEqual(partial["commits"], records[:size])


if __name__ == "__main__":
    unittest.main()
