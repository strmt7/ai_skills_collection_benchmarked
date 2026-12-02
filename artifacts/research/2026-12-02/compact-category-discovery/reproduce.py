"""Measure compact category pages at two exact collection revisions."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[4]
DIRECTORY = "docs/catalog/by-category"
TOKENIZER_SHA256 = "91f1def9b9391fdabe028cd3f3fcc4efd34e5d1f08c3bf2de513ebb5911a1854"
GUIDE = re.compile(r"^(?:- Skill page: \[[^]]+\]|\[Skill guide\])\(([^)]+)\)", re.MULTILINE)


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(ROOT), *args], timeout=30)


def revision(value: str) -> str:
    return git("rev-parse", "--verify", "--end-of-options", value + "^{commit}").decode("ascii").strip()


def pages(commit: str) -> list[str]:
    raw = git("ls-tree", "-r", "--name-only", "-z", commit, "--", DIRECTORY)
    return [name.decode("utf-8") for name in raw.split(b"\0") if name.endswith(b".md")]


def measure(before: str, after: str, tokenizer_path: Path) -> dict:
    tokenizer_digest = hashlib.sha256(tokenizer_path.read_bytes()).hexdigest()
    if tokenizer_digest != TOKENIZER_SHA256:
        raise ValueError("Tokenizer bytes differ from the qualified WordPiece reference")
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    inventory = pages(before)
    if not inventory or pages(after) != inventory:
        raise ValueError("Category page inventories differ")
    groups = []
    for path in inventory:
        original, revised = (git("show", f"{commit}:{path}").decode("utf-8") for commit in (before, after))
        headings = [line for line in original.splitlines() if line.startswith("## ")]
        if headings != [line for line in revised.splitlines() if line.startswith("## ")]:
            raise ValueError(f"Skill headings changed: {path}")
        original_guides, revised_guides = (GUIDE.findall(text) for text in (original, revised))
        if original_guides != revised_guides or len(revised_guides) != len(headings):
            raise ValueError(f"Skill guide routes changed: {path}")
        groups.append(
            {
                "page": Path(path).name,
                "skills": len(headings),
                "bytes_before": len(original.encode("utf-8")),
                "bytes_after": len(revised.encode("utf-8")),
                "tokens_before": len(tokenizer.encode(original, add_special_tokens=False).ids),
                "tokens_after": len(tokenizer.encode(revised, add_special_tokens=False).ids),
                "category_sha256": hashlib.sha256(revised.encode("utf-8")).hexdigest(),
            }
        )
    fields = ("skills", "bytes_before", "bytes_after", "tokens_before", "tokens_after")
    totals = {field: sum(row[field] for row in groups) for field in fields}
    return {
        "before": before,
        "after": after,
        "tokenizer_sha256": tokenizer_digest,
        "pages": len(groups),
        **totals,
        "wordpiece_tokens_saved": totals["tokens_before"] - totals["tokens_after"],
        "groups": groups,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True, help="Collection revision before category compaction")
    parser.add_argument("--after", default="HEAD", help="Collection revision with compact categories")
    parser.add_argument(
        "--tokenizer",
        type=Path,
        required=True,
        help="Qualified WordPiece tokenizer.json",
    )
    args = parser.parse_args()
    print(
        json.dumps(
            measure(revision(args.before), revision(args.after), args.tokenizer),
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
