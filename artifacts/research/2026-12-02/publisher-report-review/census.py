"""Inventory tracked source files and line counts at an exact collection revision."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[4]
SOURCE_SUFFIXES = frozenset(
    [
        ".py",
        ".pyi",
        ".ps1",
        ".psd1",
        ".psm1",
        ".sh",
        ".zsh",
        ".bash",
        ".fish",
        ".bat",
        ".cmd",
        ".ts",
        ".tsx",
        ".js",
        ".jsx",
        ".cjs",
        ".mjs",
        ".vue",
        ".svelte",
        ".go",
        ".rs",
        ".c",
        ".cc",
        ".cpp",
        ".h",
        ".hpp",
        ".cs",
        ".java",
        ".kt",
        ".rb",
        ".pl",
        ".php",
        ".sql",
        ".r",
        ".jl",
        ".lua",
        ".swift",
        ".cmake",
        ".yml",
        ".yaml",
        ".toml",
        ".ini",
        ".cfg",
        ".nix",
        ".tf",
        ".dockerfile",
    ]
)
SOURCE_NAMES = frozenset(
    ["makefile", "gnumakefile", "dockerfile", "cargofile", "jenkinsfile", "rakefile", "gemfile", "justfile"]
)


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(ROOT), *args], timeout=30)


def text_lines(data: bytes) -> int | None:
    if b"\0" in data:
        return None
    try:
        data.decode("utf-8")
    except UnicodeError:
        return None
    return data.count(b"\n") + int(bool(data and not data.endswith(b"\n")))


def review_ranges(commit: str) -> dict[str, list[tuple[str, int, int]]]:
    index = json.loads(git("show", f"{commit}:data/native_qualification_index.json"))
    references: dict[str, str] = {}
    for group in ("components", "historical_reviews"):
        for row in index[group]:
            path, digest = row["review"]["path"], row["review"]["sha256"]
            if references.setdefault(path, digest) != digest:
                raise ValueError(f"qualification index has conflicting review identities: {path}")
    ranges: dict[str, list[tuple[str, int, int]]] = defaultdict(list)
    for path, digest in references.items():
        raw = git("show", f"{commit}:{path}")
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"review identity differs from the qualification index: {path}")
        review = json.loads(raw)
        for record in review.get("code_read_ranges", []):
            ranges[record["path"]].append((record["sha256"], record["first_line"], record["last_line"]))
    return ranges


def covered_lines(ranges: list[tuple[str, int, int]], digest: str, line_count: int) -> int:
    matched = sorted((first, last) for identity, first, last in ranges if identity == digest)
    total = end = 0
    for first, last in matched:
        if type(first) is not int or type(last) is not int or not 1 <= first <= last <= line_count:
            raise ValueError("review range exceeds the exact source line count")
        if last > end:
            total += last - max(first - 1, end)
            end = last
    return total


def census(revision: str, include_files: bool = False, include_reviews: bool = False) -> dict[str, Any]:
    commit = git("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode("ascii").strip()
    inventory = git("ls-tree", "-r", "--full-tree", "-z", commit)
    by_directory: dict[str, Counter[str]] = defaultdict(Counter)
    contents: dict[str, tuple[int, int | None, str]] = {}
    ranges = review_ranges(commit) if include_reviews else {}
    reviewed = {}
    files = []
    with subprocess.Popen(
        ["git", "-C", str(ROOT), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as worker:
        assert worker.stdin is not None and worker.stdout is not None
        for row in inventory.split(b"\0")[:-1]:
            header, raw_path = row.split(b"\t", 1)
            mode, kind, oid = header.decode("ascii").split()
            name = raw_path.decode("utf-8", errors="surrogateescape")
            path = PurePosixPath(name)
            directory = "/".join(path.parts[:2]) if name.startswith("included/") else path.parts[0]
            tally = by_directory[directory if len(path.parts) > 1 else "(root)"]
            if kind != "blob":
                tally["other_paths"] += 1
                continue
            if oid not in contents:
                worker.stdin.write(oid.encode("ascii") + b"\n")
                worker.stdin.flush()
                observed, object_kind, length = worker.stdout.readline().decode("ascii").split()
                size = int(length)
                data = worker.stdout.read(size)
                if observed != oid or object_kind != "blob" or len(data) != size or worker.stdout.read(1) != b"\n":
                    raise ValueError(f"Git returned different object bytes for {name}")
                contents[oid] = (size, text_lines(data), hashlib.sha256(data).hexdigest() if ranges else "")
            size, lines, digest = contents[oid]
            source = mode != "120000" and (
                path.suffix.lower() in SOURCE_SUFFIXES
                or path.name.lower() in SOURCE_NAMES
                or bool(int(mode, 8) & 0o111)
            )
            tally["tracked_blobs"] += 1
            if lines is not None:
                tally["text_files"] += 1
                tally["text_lines"] += lines
                if source:
                    tally["source_files"] += 1
                    tally["source_lines"] += lines
            if lines is not None and name in ranges:
                matched = covered_lines(ranges[name], digest, lines)
                if matched:
                    reviewed[name] = {"lines": matched, "source_lines": lines, "complete": matched == lines}
            if include_files:
                files.append(
                    {
                        "path": name,
                        "git_blob": oid,
                        "mode": mode,
                        "bytes": size,
                        "lines": lines,
                        "source_or_build_configuration": source and lines is not None,
                    }
                )
        worker.stdin.close()
        if worker.wait(timeout=10):
            raise ValueError("Git did not complete the exact source inventory")
    report = {
        "schema_version": 1,
        "baseline_revision": commit,
        "scope": "Tracked Git objects and text line counts. File review requires separate dispositions.",
        "totals": dict(sum(by_directory.values(), Counter())),
        "by_directory": {key: dict(value) for key, value in sorted(by_directory.items())},
    }
    if include_files:
        report["files"] = files
    if include_reviews:
        report["reviews"] = {
            "matching_files": len(reviewed),
            "matching_lines": sum(row["lines"] for row in reviewed.values()),
            "fully_reviewed_files": sum(row["complete"] for row in reviewed.values()),
            "files": dict(sorted(reviewed.items())),
        }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="HEAD")
    parser.add_argument("--files", action="store_true", help="Include the full inventory for file-by-file review")
    parser.add_argument("--reviewed", action="store_true", help="Count source-bound reviewed lines at this revision")
    args = parser.parse_args()
    print(json.dumps(census(args.revision, args.files, args.reviewed), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
