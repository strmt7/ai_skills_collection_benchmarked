"""Compare local link extraction with the pinned CommonMark example corpus."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

if __name__ == "__main__" and sys.flags.safe_path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from _repair_markdown import repair_markdown_links
from _skill_links import local_urls
from markdown_it import MarkdownIt

CORPUS = "https://spec.commonmark.org/0.31.2/spec.json"
DIGEST = "d431b29d97b6f73e69d547109cf5081578fac931e72afe95639ebe766c1b2a20"
SIZE = 140487


class _RenderedLinks(HTMLParser):
    """Read destinations from the specification's expected HTML, without running it."""

    def __init__(self) -> None:
        super().__init__()
        self.destinations: list[str] = []
        self.nonlocal_urls: list[str] = []
        self.code: list[str] = []
        self.in_code = False

    def handle_data(self, data: str) -> None:
        if self.in_code:
            self.code[-1] += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "code":
            self.in_code = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "code":
            self.code.append("")
            self.in_code = True
        if tag not in ("a", "img"):
            return
        target = dict(attrs).get("src" if tag == "img" else "href")
        if target:
            url = urlsplit(target)
            if url.path and not url.scheme and not url.netloc:
                self.destinations.append(target)
            else:
                self.nonlocal_urls.append(target)


def compare(examples: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare ordered local destinations for every example, including empty sets."""
    errors = []
    destinations = 0
    for row in examples:
        reference = _RenderedLinks()
        reference.feed(row["html"])
        reference.close()
        observed = [url for url, example in local_urls(row["markdown"]) if not example]
        destinations += len(reference.destinations)
        if observed != reference.destinations:
            errors.append({"example": row["example"], "expected": reference.destinations, "actual": observed})
    return {"ok": not errors, "examples": len(examples), "local_destinations": destinations, "errors": errors}


def compare_repairs(examples: list[dict[str, Any]], empty: Path) -> dict[str, Any]:
    """Check rendered examples and nonlocal URLs against the specification.

    An empty fixture models absent files. Unsupported syntax must remain
    visible, and running the repair again must never produce a second edit.
    """
    renderer = MarkdownIt("commonmark")
    errors = []
    changed = retained = code = 0
    for row in examples:
        original = row["markdown"]
        expected = _RenderedLinks()
        expected.feed(row["html"])
        expected.close()
        revised, actions = repair_markdown_links(original, empty)
        actual = _RenderedLinks()
        actual.feed(renderer.render(revised))
        actual.close()
        code += len(expected.code)
        changed += int(original != revised)
        retained += int(bool(actual.destinations))
        reasons = []
        if expected.code != actual.code:
            reasons.append("rendered code")
        if expected.nonlocal_urls != actual.nonlocal_urls:
            reasons.append("nonlocal URLs")
        if actions:
            if original == revised or actual.destinations or len(actions) != len(expected.destinations):
                reasons.append("repair accounting")
        elif original != revised or actual.destinations != expected.destinations:
            reasons.append("unrecorded edit")
        if repair_markdown_links(revised, empty) != (revised, []):
            reasons.append("second pass")
        if reasons:
            errors.append({"example": row["example"], "differences": reasons})
    return {"ok": not errors, "changed": changed, "retained": retained, "code_elements": code, "errors": errors}


def build_parser() -> argparse.ArgumentParser:
    """Declare the required local input and output format."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, required=True, help=f"Unmodified JSON downloaded from {CORPUS}")
    parser.add_argument("--json", action="store_true", help="Print ordered mismatch details as JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Admit only the frozen public example set, then run all comparisons offline."""
    args = build_parser().parse_args(argv)
    try:
        with args.corpus.open("rb") as stream:
            raw = stream.read(SIZE + 1)
        if len(raw) != SIZE or hashlib.sha256(raw).hexdigest() != DIGEST:
            raise ValueError(f"Expected the exact CommonMark corpus from {CORPUS}")
        examples = json.loads(raw)
        report = compare(examples)
        with tempfile.TemporaryDirectory() as directory:
            repairs = compare_repairs(examples, Path(directory))
        report["repairs"] = repairs
        report["ok"] = report["ok"] and repairs["ok"] and repairs["changed"] > 0
        report.update(corpus=CORPUS, sha256=DIGEST)
    except (OSError, ValueError) as error:
        report = {"ok": False, "errors": [str(error)]}
    if args.json:
        print(json.dumps(report, indent=2))
    elif report["ok"]:
        print(f"Matched {report['local_destinations']} local destinations across {report['examples']} examples.")
        print(f"Repaired {repairs['changed']} examples. Retained local destinations in {repairs['retained']}.")
    else:
        print(f"Local link qualification failed. {report}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
