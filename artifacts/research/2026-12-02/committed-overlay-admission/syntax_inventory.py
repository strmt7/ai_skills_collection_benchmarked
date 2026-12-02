"""Parse eligible committed files without executing source or rendering templates."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import subprocess
import sys
import tomllib
from collections import Counter
from pathlib import Path, PurePosixPath

import yaml

ROOT = Path(__file__).resolve().parents[4]
LANGUAGES = {".py": "Python", ".yaml": "YAML", ".yml": "YAML", ".toml": "TOML", ".json": "JSON"}
MAX_FILE_BYTES = 64 * 1024**2


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(ROOT), *args], timeout=30)


def parse(language: str, data: bytes, name: str) -> None:
    if language == "Python":
        ast.parse(data, filename=name)
    elif language == "YAML":
        for _ in yaml.compose_all(data, Loader=yaml.SafeLoader):
            pass
    elif language == "TOML":
        tomllib.loads(data.decode("utf-8"))
    else:
        json.loads(data)


def inventory(revision: str) -> dict:
    commit = git("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode("ascii").strip()
    rows = []
    for entry in git("ls-tree", "-r", "--full-tree", "-l", "-z", commit).split(b"\0")[:-1]:
        header, raw = entry.split(b"\t", 1)
        mode, kind, oid, size = header.decode("ascii").split()
        name = raw.decode("utf-8", errors="surrogateescape")
        language = LANGUAGES.get(PurePosixPath(name).suffix.lower())
        if kind != "blob" or mode not in {"100644", "100755"} or language is None:
            continue
        group = "upstream_mirror" if name.startswith("included/skills/") else "collection"
        if "/provenance/" in name:
            group = "retained_provenance"
        rows.append((name, oid, int(size), language, group))

    counts: Counter[tuple[str, str, str]] = Counter()
    lines: Counter[tuple[str, str]] = Counter()
    failed = []
    skipped = []
    with subprocess.Popen(
        ["git", "-C", str(ROOT), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as worker:
        assert worker.stdin is not None and worker.stdout is not None
        for name, oid, size, language, group in rows:
            if size > MAX_FILE_BYTES:
                skipped.append({"path": name, "git_blob": oid, "bytes": size, "reason": "fixture parser byte limit"})
                continue
            worker.stdin.write(oid.encode("ascii") + b"\n")
            worker.stdin.flush()
            if worker.stdout.readline().decode("ascii").split() != [oid, "blob", str(size)]:
                raise ValueError(f"Git object identity differs for {name}")
            data = worker.stdout.read(size)
            if len(data) != size or worker.stdout.read(1) != b"\n":
                raise ValueError(f"Git object frame differs for {name}")
            try:
                parse(language, data, name)
            except (ValueError, TypeError, SyntaxError, yaml.YAMLError, RecursionError) as error:
                mark = getattr(error, "problem_mark", None)
                line = getattr(error, "lineno", None) or (mark.line + 1 if mark is not None else None)
                failed.append(
                    {
                        "path": name,
                        "git_blob": oid,
                        "sha256": hashlib.sha256(data).hexdigest(),
                        "language": language,
                        "group": group,
                        "error_type": type(error).__name__,
                        "line": line,
                    }
                )
                counts[(group, language, "errors")] += 1
            else:
                counts[(group, language, "passed")] += 1
            lines[(group, language)] += data.count(b"\n") + bool(data and not data.endswith(b"\n"))
        worker.stdin.close()
        if worker.wait(timeout=10):
            raise ValueError("Git did not complete the exact syntax inventory")
    return {
        "revision": commit,
        "python": sys.version.split()[0],
        "yaml": yaml.__version__,
        "eligible_files": len(rows),
        "mechanical_syntax_only": True,
        "summary": [
            {
                "group": group,
                "language": language,
                "lines_parsed": lines[(group, language)],
                "passed": counts[(group, language, "passed")],
                "errors": counts[(group, language, "errors")],
            }
            for group, language in sorted(lines)
        ],
        "parse_errors": failed,
        "skipped": skipped,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="HEAD", help="Exact collection source revision")
    args = parser.parse_args()
    print(json.dumps(inventory(args.revision), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
