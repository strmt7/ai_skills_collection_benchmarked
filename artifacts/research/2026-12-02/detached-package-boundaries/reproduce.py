"""Measure snapshot allocations or verify managed Markdown routes in a detached package."""

from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.util
import json
import posixpath
import re
import subprocess
import sys
import tempfile
import tracemalloc
import zipfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
import package_skills  # noqa: E402


def git(root: Path, *args: str, data: bytes | None = None) -> bytes:
    return subprocess.check_output(["git", "-C", str(root), *args], input=data, stderr=subprocess.PIPE, timeout=30)


def allocation(module, fixture: Path, tree: str) -> dict:
    digest = hashlib.sha256()
    count = size = 0
    gc.collect()
    tracemalloc.start()
    try:
        for path, mode, oid, data in module.snapshot(fixture, tree, "assets"):
            count += 1
            size += len(data)
            digest.update(f"{path}\0{mode}\0{oid}\0".encode())
            digest.update(data)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    return {
        "resources": count,
        "payload_bytes": size,
        "stream_sha256": digest.hexdigest(),
        "peak_allocated_bytes": peak,
    }


def memory_control(baseline: str, scratch: Path) -> dict:
    if re.fullmatch(r"[0-9a-f]{40}", baseline) is None:
        raise ValueError("An exact baseline commit is required")
    if git(ROOT, "rev-parse", "--verify", baseline + "^{commit}").decode().strip() != baseline:
        raise ValueError("The baseline is unavailable")
    with tempfile.TemporaryDirectory(prefix="skill-snapshot-", dir=scratch) as temporary:
        owned = Path(temporary)
        previous = owned / "baseline_package_skills.py"
        previous.write_bytes(git(ROOT, "show", f"{baseline}:tools/package_skills.py"))
        spec = importlib.util.spec_from_file_location("baseline_package_skills", previous)
        assert spec is not None and spec.loader is not None
        original = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(original)

        fixture = owned / "fixture.git"
        fixture.mkdir()
        git(fixture, "init", "--bare", "--initial-branch=main")
        content = (b"Package byte inventory control\n" * 65536)[: 1024**2]
        blob = git(fixture, "hash-object", "-w", "--stdin", data=content).strip()
        records = []
        for index in range(64):
            mode = b"100644" if index % 2 else b"100755"
            records.append(mode + b" blob " + blob + f"\tinput-{index:03d}.txt\0".encode())
        subtree = git(fixture, "mktree", "-z", data=b"".join(records)).strip()
        tree = git(fixture, "mktree", "-z", data=b"040000 tree " + subtree + b"\tassets\0").decode().strip()
        before = allocation(original, fixture, tree)
        after = allocation(package_skills, fixture, tree)
    for key in ("resources", "payload_bytes", "stream_sha256"):
        if before[key] != after[key]:
            raise ValueError(f"Snapshot bytes differ at {key}")
    return {"baseline": baseline, "git_tree": tree, "git_blob": blob.decode(), "before": before, "after": after}


def walk(value):
    if isinstance(value, list):
        for item in value:
            yield from walk(item)
    elif isinstance(value, dict):
        yield value
        yield from walk(value.get("c"))


def route_control(archive_path: Path) -> dict:
    evidence = package_skills.verify(archive_path)
    own_prefix = "/strmt7/ai_skills_collection_benchmarked/blob/"
    permanent = 0
    relative = 0
    missing = []
    with zipfile.ZipFile(archive_path) as archive:
        files = set(archive.namelist())
        docs = sorted(name for name in files if name.endswith(".md") and not name.startswith("sources/"))
        for name in docs:
            parsed = subprocess.check_output(
                ["pandoc", "-f", "commonmark", "-t", "json"], input=archive.read(name), timeout=15
            )
            for node in walk(json.loads(parsed)["blocks"]):
                if node.get("t") != "Link":
                    continue
                raw = node["c"][2][0]
                url = urlsplit(raw)
                if url.netloc == "github.com" and url.path.startswith(own_prefix):
                    revision, path = url.path.removeprefix(own_prefix).split("/", 1)
                    if re.fullmatch(r"[0-9a-f]{40}", revision):
                        git(ROOT, "cat-file", "-e", f"{revision}:{unquote(path)}")
                        permanent += 1
                if url.scheme or url.netloc or not url.path:
                    continue
                relative += 1
                target = posixpath.normpath(posixpath.join(posixpath.dirname(name), unquote(url.path)))
                if target not in files and not any(member.startswith(target + "/") for member in files):
                    missing.append({"file": name, "link": raw, "resolved": target})
    return {
        "archive_sha256": evidence["sha256"],
        "managed_markdown_files": len(docs),
        "local_links": relative,
        "permanent_collection_files_verified": permanent,
        "unresolved_links": missing,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    memory = modes.add_parser("memory", help="Compare native Git snapshot allocations")
    memory.add_argument("--baseline", required=True)
    memory.add_argument("--scratch", type=Path, required=True)
    links = modes.add_parser("links", help="Parse a verified ZIP's managed Markdown with Pandoc")
    links.add_argument("archive", type=Path)
    args = parser.parse_args()
    if args.mode == "memory":
        report = memory_control(args.baseline, args.scratch)
    else:
        report = route_control(args.archive)
    print(json.dumps(report, indent=2))
    return int(bool(report.get("unresolved_links")))


if __name__ == "__main__":
    raise SystemExit(main())
