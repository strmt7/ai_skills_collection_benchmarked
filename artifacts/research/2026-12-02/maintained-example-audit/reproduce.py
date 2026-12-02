"""Read exact maintained Markdown fences and check complete snippets without execution."""

import argparse
import collections
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import yaml

ROOT = Path.cwd()
ENVIRONMENT = {"LC_ALL": "C.UTF-8", "PATH": os.defpath}
NODE_PROGRAM = """
const fs = require('node:fs');
const vm = require('node:vm');
const mod = require('node:module');
const source = fs.readFileSync(0, 'utf8');
const code = process.argv[1] === 'TypeScript' ? mod.stripTypeScriptTypes(source) : source;
new vm.SourceTextModule(code);
"""
ALIASES = {
    **dict.fromkeys(("python", "py", "python3"), "Python"),
    **dict.fromkeys(("bash", "shell"), "Bash"),
    "sh": "POSIX shell",
    **dict.fromkeys(("js", "javascript", "mjs"), "JavaScript"),
    **dict.fromkeys(("ts", "typescript", "mts"), "TypeScript"),
    **dict.fromkeys(("yaml", "yml"), "YAML"),
    "json": "JSON",
    "toml": "TOML",
}


def git(*arguments: str) -> bytes:
    return subprocess.check_output(["git", *arguments], cwd=ROOT, timeout=20)


def git_file(revision: str, name: str) -> bytes:
    return git("show", f"{revision}:{name}")


def code_blocks(value):
    if isinstance(value, dict):
        if value.get("t") == "CodeBlock":
            yield value["c"]
            return
        for item in value.values():
            yield from code_blocks(item)
    if isinstance(value, list):
        for item in value:
            yield from code_blocks(item)


def parse(language: str, text: str, node: Path):
    try:
        if language == "Python":
            compile(text, "maintained-example.py", "exec", dont_inherit=True)
        elif language == "YAML":
            list(yaml.compose_all(text, Loader=yaml.SafeLoader))
        elif language == "JSON":
            json.loads(text)
        elif language == "TOML":
            tomllib.loads(text)
        else:
            command = {
                "Bash": ["/bin/bash", "--noprofile", "--norc", "-n", "-s"],
                "POSIX shell": ["/bin/sh", "-n", "-s"],
            }.get(language)
            if command is None:
                command = [str(node), "--no-warnings", "--experimental-vm-modules", "-e", NODE_PROGRAM, language]
            run = subprocess.run(command, input=text.encode(), capture_output=True, timeout=8, env=ENVIRONMENT)
            if run.returncode:
                stderr = run.stderr.decode(errors="replace").splitlines()
                error = next(
                    (line.strip() for line in stderr if "SyntaxError" in line), stderr[-1] if stderr else "Parse failed"
                )
                category = (
                    "node_strip_unsupported"
                    if any("ERR_UNSUPPORTED_TYPESCRIPT_SYNTAX" in line for line in stderr)
                    else "parse_error"
                )
                return {"category": category, "message": error[:260]}
    except (ValueError, SyntaxError, yaml.YAMLError) as error:
        message = error.msg if isinstance(error, (SyntaxError, json.JSONDecodeError)) else str(error)
        return {"category": "parse_error", "message": message[:260], "parser_line": getattr(error, "lineno", None)}
    return None


def inventory(revision: str, node: Path, pandoc: Path):
    sys.path.insert(0, str(ROOT / "tools"))
    from _overlay_inventory import MANIFEST_PATH, committed_overlay
    from build_catalog import sha256_normalized_bytes

    manifest = json.loads(git_file(revision, MANIFEST_PATH))
    catalog = {item["id"]: item for item in json.loads(git_file(revision, "data/skills_catalog.json"))}
    counts = collections.Counter()
    diagnostics = []
    markdown = set()
    inspected = 0
    for candidate in manifest["skills"]:
        skill = catalog[candidate["skill_id"]]
        if skill["category"] == "Security, compliance & risk" or skill["subcategory"] == "security-reference":
            continue
        entry = committed_overlay(manifest, candidate["skill_id"])
        inspected += 1
        for member, pinned in sorted(entry["package_file_sha256"].items()):
            if not member.lower().endswith((".md", ".markdown")):
                continue
            name = f"{entry['overlay_path']}/{member}"
            origin = (
                "provenance" if name == entry["original_path"] or member.startswith("provenance/") else "maintained"
            )
            raw = git_file(revision, name)
            if sha256_normalized_bytes(raw) != pinned:
                raise ValueError(f"Committed Markdown differs from its manifest for {name}")
            markdown.add(name)
            parsed = json.loads(
                subprocess.check_output(
                    [pandoc, "--sandbox", "-f", "gfm+sourcepos", "-t", "json"], input=raw, timeout=15, env=ENVIRONMENT
                )
            )
            for (_, classes, attributes), text in code_blocks(parsed["blocks"]):
                tag = classes[0].lower().removeprefix("language-") if classes else "untagged"
                language = ALIASES.get(tag)
                counts[(origin, tag, "found")] += 1
                if language is None:
                    continue
                position = dict(attributes).get("data-pos", "")
                start = re.match(r"(\d+):", position)
                if start is None:
                    raise ValueError(f"The Markdown reader did not report a code block location for {name}")
                error = parse(language, text, node)
                counts[(origin, tag, "parsed" if error is None else error["category"])] += 1
                if error is not None:
                    diagnostics.append(
                        {"path": name, "origin": origin, "language": language, "fence_line": int(start[1]), **error}
                    )
    return {
        "source_revision": revision,
        "python": sys.version.split()[0],
        "selected_overlays": inspected,
        "markdown_files": len(markdown),
        "counts": [
            {"origin": origin, "tag": tag, "outcome": outcome, "count": count}
            for (origin, tag, outcome), count in sorted(counts.items())
        ],
        "diagnostics": diagnostics,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="HEAD")
    parser.add_argument("--node", type=Path, required=True)
    parser.add_argument("--pandoc", type=Path, default=shutil.which("pandoc"))
    args = parser.parse_args()
    if args.pandoc is None:
        parser.error("Select the Pandoc executable with --pandoc")
    revision = git("rev-parse", "--verify", "--end-of-options", args.revision + "^{commit}").decode("ascii").strip()
    print(json.dumps(inventory(revision, args.node.resolve(strict=True), args.pandoc.resolve(strict=True)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
