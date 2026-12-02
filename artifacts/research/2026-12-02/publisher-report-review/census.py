"""Inventory tracked source files and line counts at an exact collection revision."""

from __future__ import annotations

import argparse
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


def census(revision: str, include_files: bool = False) -> dict[str, Any]:
    commit = git("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode("ascii").strip()
    inventory = git("ls-tree", "-r", "--full-tree", "-z", commit)
    by_directory: dict[str, Counter[str]] = defaultdict(Counter)
    contents: dict[str, tuple[int, int | None]] = {}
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
                contents[oid] = (size, text_lines(data))
            size, lines = contents[oid]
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
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="HEAD")
    parser.add_argument("--files", action="store_true", help="Include the full inventory for file-by-file review")
    args = parser.parse_args()
    print(json.dumps(census(args.revision, args.files), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
