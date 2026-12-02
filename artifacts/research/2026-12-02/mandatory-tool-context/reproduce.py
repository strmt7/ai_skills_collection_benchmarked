"""Verify mandatory-tool routing, links and exact transfer of execution details."""

import argparse
import hashlib
import json
import subprocess
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

PRIMARY = "agent-tools.md"
REFERENCE = "agent-tool-reference.md"
SECTION = b"## Source-bound execution\n"


class Anchors(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids: set[str] = set()

    def handle_starttag(self, tag, attrs):
        self.ids.update(value for name, value in attrs if name == "id" and value is not None)


def pandoc(tool, data, output_format):
    return subprocess.check_output([tool, "-f", "gfm", "-t", output_format], input=data, timeout=20)


def linked_destinations(value):
    if isinstance(value, dict):
        if value.get("t") == "Link":
            yield value["c"][2][0]
        for item in value.values():
            yield from linked_destinations(item)
    elif isinstance(value, list):
        for item in value:
            yield from linked_destinations(item)


def inspect(root, docs, baseline, tool):
    old = Counter(linked_destinations(json.loads(pandoc(tool, baseline, "json"))))
    found = Counter()
    anchors = {}
    for name, data in docs.items():
        found.update(linked_destinations(json.loads(pandoc(tool, data, "json"))))
        page = Anchors()
        page.feed(pandoc(tool, data, "html5").decode())
        anchors[name] = page.ids
    assert old <= found, sorted((old - found).keys())
    required_fragments = {"source-bound-execution", "enforcement-and-its-limits"}
    assert all(required_fragments <= page for page in anchors.values())
    local = set()
    for link in found:
        parsed = urlsplit(link)
        if parsed.scheme or parsed.netloc or not parsed.path:
            continue
        relative = unquote(parsed.path)
        if relative in docs:
            assert not parsed.fragment or unquote(parsed.fragment) in anchors[relative], link
        else:
            assert (root / "docs" / relative).exists(), link
        local.add(link)
    return {
        "original_link_occurrences": sum(old.values()),
        "retained_link_occurrences": sum((old & found).values()),
        "resolved_local_destinations": len(local),
        "preserved_section_anchors": sorted(required_fragments),
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--revision", required=True, help="Previous Git revision for the unsplit policy")
    cli.add_argument("--docs", type=Path, default=Path("docs"))
    cli.add_argument("--pandoc", type=Path, default=Path("/usr/bin/pandoc"))
    args = cli.parse_args()
    root = Path.cwd()
    baseline = subprocess.check_output(["git", "show", f"{args.revision}:docs/{PRIMARY}"], timeout=20)
    docs = {name: (args.docs / name).read_bytes() for name in (PRIMARY, REFERENCE)}
    start = baseline.index(SECTION)
    detail = docs[REFERENCE][docs[REFERENCE].index(SECTION) :]
    assert docs[PRIMARY][:start] + detail == baseline
    result = inspect(root, docs, baseline, args.pandoc.resolve(strict=True))
    result["exact_reconstructed_sha256"] = hashlib.sha256(baseline).hexdigest()
    result["moved_detail_bytes"] = len(detail)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
