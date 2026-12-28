"""Build a movable, integrity-checked installation of selected catalog skills."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import posixpath
import re
import stat
import subprocess
import sys
import tempfile
import time
import unicodedata
import zipfile
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager, nullcontext
from io import BufferedReader
from itertools import chain, islice
from pathlib import Path, PurePosixPath
from typing import Any

import _installed_search
import _package_citations as citations
import _package_library as library_layout
import _package_recovery
import _package_search
import build_catalog
import yaml
from _bootstrap_paths import publish_fresh_directory
from _lib_b.frontmatter_utils import parse
from _lib_b.source_lock import GITHUB_HTTPS, canonical_origin, normalize_origin
from _overlay_inventory import MANIFEST_PATH as OVERLAY_MANIFEST
from _overlay_inventory import (
    canonical_package_path,
    committed_overlay,
    frontmatter_errors,
    has_supported_manifest_version,
    verified_overlay_files,
)
from _package_ranking import Document
from _skill_risk import audit_record
from _source_admission import require_admitted_source, require_admitted_sources
from _source_history import HISTORY_PATH, version_records
from _trial_protocol import relative_path
from _trial_transcript import strict_json
from archive_catalog_source import git_bytes

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "package-manifest.json"
MAINTAINED_ROOT = "included/improved/skills"
MAX_BYTES = 512 * 1024**2
MAX_WRAPPER_BYTES = 1024**2
MAX_GIT_BATCH_BYTES = 8 * 1024**2
MAX_GIT_PATH_BYTES = 16 * 1024
MAX_FILES = 32768
GIT_MODES = {"100644", "100755"}
TOOL_SKILLS = ("caveman", "cocoindex-code-search", "crawl4ai-research")
RUNTIME_PATHS = (
    "dev.ps1",
    "pyproject.toml",
    "requirements-dev-lock.txt",
    "requirements-reports-lock.txt",
    "toolchains/bootstrap/ArchiveLayers.ps1",
    "toolchains/bootstrap/CompileSupervisor.ps1",
    "toolchains/bootstrap/FRAMEWORK-REFERENCES-LICENSE.txt",
    "toolchains/bootstrap/NativeCabinet.cs",
    "toolchains/bootstrap/NativeSupervisor.dll",
    "toolchains/bootstrap/OwnedProcess.cs",
    "toolchains/bootstrap/README.md",
    "toolchains/bootstrap/bootstrap.ps1",
    "toolchains/bootstrap/build_supervisor.ps1",
    "toolchains/bootstrap/codex.json",
    "toolchains/bootstrap/framework-reference-source.json",
    "toolchains/bootstrap/framework-references.json",
    "toolchains/bootstrap/manifest.json",
    "toolchains/bootstrap/powershell.json",
    "toolchains/bootstrap/requirements.txt",
    "toolchains/bootstrap/supervisor.json",
    "toolchains/bootstrap/uv.toml",
    "toolchains/cocoindex-code/CATALOG_BUILD_NOTICE.txt",
    "toolchains/cocoindex-code/LICENSE",
    "toolchains/cocoindex-code/README.md",
    "toolchains/cocoindex-code/model.json",
    "toolchains/cocoindex-code/requirements-bootstrap.txt",
    "toolchains/cocoindex-code/requirements-build.txt",
    "toolchains/cocoindex-code/requirements.txt",
    "toolchains/cocoindex-code/source.json",
    "toolchains/crawl4ai/CATALOG_BUILD_NOTICE.txt",
    "toolchains/crawl4ai/README.md",
    "toolchains/crawl4ai/browser.json",
    "toolchains/crawl4ai/requirements-bootstrap.txt",
    "toolchains/crawl4ai/requirements-build.txt",
    "toolchains/crawl4ai/requirements.txt",
    "toolchains/crawl4ai/source.json",
    "toolchains/crawl4ai/vendor/LICENSE",
    "toolchains/crawl4ai/vendor/crawl4ai_download_opener.py",
    *(f".agents/skills/{name}/SKILL.md" for name in TOOL_SKILLS),
    *(
        f"tools/{name}.py"
        for name in (
            "_agent_tool_runtime",
            "_bootstrap_archive",
            "_bootstrap_doctor",
            "_bootstrap_launch",
            "_bootstrap_paths",
            "_catalog_publication",
            "_provider_launch",
            "_windows_owned_python",
            "check_crawl4ai_browser",
            "check_crawl4ai_contracts",
            "cocoindex_runtime",
            "cocoindex_tool",
            "crawl4ai_capture",
            "crawl4ai_runtime",
            "crawl4ai_tool",
            "prepare_cocoindex_source",
            "prepare_crawl4ai_source",
            "prepare_semantic_corpus",
            "search_semantic_corpus",
            "verify_cocoindex_wheel",
            "verify_crawl4ai_wheel",
        )
    ),
)

LINUX_COCOINDEX_PATHS = (
    "toolchains/cocoindex-code/linux.json",
    "tools/_linux_provider_process.py",
    "tools/cocoindex_linux_search.py",
    "tools/setup_cocoindex_linux.py",
    "tools/verify_cocoindex_linux.py",
)

AGENT_POLICY = """# Agent tools

Choose tools only when useful. Follow the active project rules and any
dependencies of the selected skill. Report material failures.

- [Caveman](../.agents/skills/caveman/SKILL.md) helps condense internal context
  while preserving exact technical meaning and clear public prose.
- [CocoIndex Code](../.agents/skills/cocoindex-code-search/SKILL.md) helps locate
  unfamiliar concepts. Bind results to the project and verify live source.
- [Crawl4AI](../.agents/skills/crawl4ai-research/SKILL.md) captures web evidence.
  Use an isolated browser, honor access denials and retain native results.

On Windows x64, the package launcher provisions missing tools in isolated
caches. Run commands from the package root. Select your working Git checkout
with CocoIndex Code's explicit root option. Keep your project files and search
index there. [CocoIndex Code setup](../toolchains/cocoindex-code/README.md#search-another-project)
and [Crawl4AI setup](../toolchains/crawl4ai/README.md#install-and-use).
"""

DIRECT_INTRO = """# Use the installed skills

Open this directory as a local workspace in a client that discovers skills in
`.agents/skills`. In another client, point its local skill setting or File tool
at a selected `SKILL.md` in that directory. Extract the archive into a new
location when moving to another workspace or computer. The package manifest
lists the installed catalog IDs and source commits.

"""
PACKAGE_SETUP = """Run the following from this directory on Windows x64 to prepare optional
providers. The launcher installs locked dependencies into owned caches.

```powershell
.\\dev.ps1 cocoindex check
.\\dev.ps1 crawl4ai check
```

Choose [agent tools](docs/agent-tools.md) as needed. Follow
the linked source requirements when running its resources. The
[benchmark status](docs/benchmark-results.md) describes the evidence for each
skill. For original mirrors, review the listed static findings before use.
For a `{baseDir}` placeholder in an original skill, use the directory
containing its source mirror. The installed wrapper identifies that directory.
The report links to matched Markdown files and lists other files by path.
Check unresolved targets before relying on them.
"""

MAINTAINED_README = """
The selected skills use maintained instructions. Their original source and
license accompany each package. Links to research outside the installation
point to the exported collection revision on GitHub. They require a published
commit and network access. For offline use, match the collection checkout to
the manifest commit. The original form of each adjusted document is under
its skill's `provenance/checkout/` directory.
"""

LINUX_README = """
## Local code search on Linux

Use Linux x86_64 with glibc 2.28 or later, Python 3.11–3.14 and the uv version
in the [bootstrap manifest](toolchains/bootstrap/manifest.json). From this
installation, provision the CPU provider and select the Git project to search.

```sh
python3 tools/setup_cocoindex_linux.py setup
python3 tools/cocoindex_linux_search.py --root /path/to/project index \\
  --corpus .venv/semantic/task-a --prefix src
python3 tools/cocoindex_linux_search.py --root /path/to/project search \\
  --corpus .venv/semantic/task-a --query 'Where is input validated?' --limit 5
```

Use an existing project path and relevant source prefixes. Keep `.venv/`
ignored in that project. The installed provider builds a private index from
those sources and returns a receipt with verified source spans. For page
research, use an admitted Crawl4AI provider.
"""


def json_bytes(value: Any) -> bytes:
    """Serialize a package report as deterministic UTF-8 JSON.

    Parameters
    ----------
    value : Any
        JSON-serializable value.

    Returns
    -------
    bytes
        Key-sorted JSON with a final newline.
    """
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def git_blob_header(size: int) -> bytes:
    """Render the Git header for a regular file payload.

    Parameters
    ----------
    size : int
        Length of the raw Git blob in bytes.

    Returns
    -------
    bytes
        ASCII object type and size terminated by a null byte.
    """
    return f"blob {size}\0".encode("ascii")


def _blob_batches(
    expected: dict[str, tuple[str, str, int]],
) -> Iterator[list[tuple[str, tuple[str, str, int]]]]:
    """Group ordered Git object declarations by their payload size.

    Parameters
    ----------
    expected : dict
        File paths mapped to Git mode, blob SHA-1 and size.

    Yields
    ------
    list
        Ordered groups within the byte target. A larger blob forms its own group.
    """
    batch: list[tuple[str, tuple[str, str, int]]] = []
    total = 0
    for name, metadata in expected.items():
        size = metadata[2]
        if batch and total + size > MAX_GIT_BATCH_BYTES:
            yield batch
            batch = []
            total = 0
        batch.append((name, metadata))
        total += size
    if batch:
        yield batch


def snapshot(root: Path, revision: str, *paths: str, ordered: bool = False) -> Iterator[tuple[str, str, str, bytes]]:
    """Read exact regular-file Git objects from a committed tree.

    Parameters
    ----------
    root : Path
        Collection Git checkout containing the requested revision.
    revision : str
        Git revision from which to read the package inputs.
    *paths : str
        Repository-relative files or directories required in that revision.
    ordered : bool
        Stream disjoint roots in argument order, retaining Git order within each root.

    Yields
    ------
    tuple
        Repository-relative path, Git mode, blob identity and verified raw bytes
        for each selected member.

    Raises
    ------
    ValueError
        If a required input is missing, a resource exceeds package bounds or
        Git object identities differ from the requested tree.
    subprocess.SubprocessError
        If Git cannot complete a bounded tree or object read.
    """
    expected: dict[str, tuple[str, str, int]] = {}
    for record in git_bytes(root, "--literal-pathspecs", "ls-tree", "-r", "-l", "-z", revision, "--", *paths).split(
        b"\0"
    ):
        if not record:
            continue
        header, raw_path = record.split(b"\t", 1)
        mode, kind, oid, size_text = header.decode("ascii").split()
        path = relative_path(raw_path.decode("utf-8"))
        if mode not in GIT_MODES or kind != "blob" or path in expected:
            raise ValueError(f"Unsupported or duplicate Git resource: {path}")
        expected[path] = (mode, oid, int(size_text))
    if not expected:
        raise ValueError("A required package input is missing at the catalog revision")
    if len(expected) > MAX_FILES or sum(row[2] for row in expected.values()) > MAX_BYTES:
        raise ValueError("Package input exceeds the resource budget")

    if ordered:
        # Assign in path-depth time, retaining Git order within each directory.
        groups: dict[str, list[str]] = {path: [] for path in paths}
        if len(groups) != len(paths):
            raise ValueError("Duplicate ordered Git path")
        for name in expected:
            owner = name
            while owner and owner not in groups:
                owner = owner.rpartition("/")[0]
            if not owner:
                raise ValueError(f"Unrequested Git resource: {name}")
            groups[owner].append(name)
        for path, group in groups.items():
            parent = path.rpartition("/")[0]
            while parent:
                if parent in groups:
                    raise ValueError(f"Overlapping ordered Git paths: {path}")
                parent = parent.rpartition("/")[0]
            if not group:
                raise ValueError("A required package input is missing at the catalog revision")
        expected = {name: expected[name] for group in groups.values() for name in group}
    elif any(name not in expected and not any(p.startswith(name + "/") for p in expected) for name in paths):
        raise ValueError("A required package input is missing at the catalog revision")

    time_budget = 60.0
    for batch in _blob_batches(expected):
        if time_budget <= 0:
            raise ValueError("Git package reads exceeded the time budget")
        started = time.monotonic()
        result = subprocess.run(
            ["git", "--no-optional-locks", "-c", "core.longpaths=true", "-C", str(root), "cat-file", "--batch"],
            input="".join(oid + "\n" for _, (_, oid, _) in batch).encode("ascii"),
            capture_output=True,
            check=True,
            timeout=time_budget,
        )
        time_budget -= time.monotonic() - started
        if result.stderr.strip():
            raise ValueError("Git reported diagnostics reading package objects")
        raw = result.stdout
        view = memoryview(raw)
        position = 0
        for name, (mode, oid, size) in batch:
            header = f"{oid} blob {size}\n".encode("ascii")
            start = position + len(header)
            stop = start + size
            if raw[position:start] != header or raw[stop : stop + 1] != b"\n":
                raise ValueError(f"Git blob stream differs from its tree record: {name}")
            data = bytes(view[start:stop])
            algorithm = "sha1" if len(oid) == 40 else "sha256"
            digest = hashlib.new(algorithm, git_blob_header(size), usedforsecurity=False)
            digest.update(data)
            if digest.hexdigest() != oid:
                raise ValueError(f"Git blob checksum differs from its tree record: {name}")
            yield name, mode, oid, data
            position = stop + 1
        if position != len(raw):
            raise ValueError("Git returned unexpected package object bytes")
        # Release this capture before starting the next Git process.
        del result, raw, view


def _path_batches(groups: Iterable[tuple[str, ...]]) -> Iterator[list[str]]:
    """Bound Windows Git arguments in UTF-8 bytes, keeping related paths together."""
    paths: list[str] = []
    size = 0
    for group in groups:
        cost = sum(len(name.encode()) + 3 for name in group)
        if cost > MAX_GIT_PATH_BYTES:
            raise ValueError("Skill paths exceed the Git argument budget")
        if size + cost > MAX_GIT_PATH_BYTES:
            yield paths
            paths = []
            size = 0
        paths.extend(group)
        size += cost
    if paths:
        yield paths


def _mirror_path(entry: dict[str, Any]) -> str:
    mirror = relative_path(entry["mirrored_path"])
    if not mirror.startswith("included/skills/by-category/"):
        raise ValueError("The source mirror lies outside the catalog mirrors")
    return mirror


def _resource_stream(
    root: Path, revision: str, runtime: tuple[str, ...], groups: Iterable[tuple[str, ...]]
) -> Iterator[tuple[str, str, str, bytes]]:
    """Share the first Git batch with runtime files while preserving ZIP order and path budgets."""
    for paths in _path_batches(chain(((name,) for name in runtime), groups)):
        yield from snapshot(root, revision, *paths, ordered=True)


def _mirror_stream(
    root: Path, revision: str, rows: list[tuple[dict[str, Any], dict[str, Any]]], runtime: tuple[str, ...] = ()
) -> Iterator[tuple[str, str, str, bytes]]:
    """Read each mirror followed by its wrapper in bounded Git argument groups."""
    groups = []
    for entry, _ in rows:
        mirror = _mirror_path(entry)
        wrapper = build_catalog.skill_agent_ready_path(entry["category"], entry["subcategory"], entry["install_name"])
        if entry["agent_ready_path"] != wrapper:
            raise ValueError(f"Agent-ready path differs from the canonical catalog route: {entry['id']}")
        groups.append((mirror, wrapper))
    return _resource_stream(root, revision, runtime, groups)


CATALOG = "data/skills_catalog.json"
SOURCE_LOCK = "data/source_lock.json"
MIRROR_AUDIT = "data/skill_risk_audit.json"


def selected_rows(
    root: Path, revision: str, identifiers: list[str] | None, *, metadata: dict[str, bytes] | None = None
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Select catalog rows and validate their committed source lock entries.

    Parameters
    ----------
    root : Path
        Collection Git checkout used for catalog and source admission reads.
    revision : str
        Git revision containing the catalog and its source lock.
    identifiers : list[str] or None
        Exact catalog IDs, deduplicated. None selects the committed catalog.
    metadata : dict or None
        Files already verified together against this revision during discovery.

    Returns
    -------
    list[tuple[dict, dict]]
        Catalog and source-lock records in ascending catalog ID order.

    Raises
    ------
    ValueError
        If selection is empty, an ID has ambiguous or missing records, or its
        committed source identity fails admission.
    """
    if metadata is None:
        metadata = {name: git_bytes(root, "show", f"{revision}:{name}") for name in (CATALOG, SOURCE_LOCK)}
    catalog: list[dict[str, Any]] = strict_json(metadata[CATALOG])
    lock = strict_json(metadata[SOURCE_LOCK])
    selected = {row["id"] for row in catalog} if identifiers is None else set(identifiers)
    catalog_matches: dict[str, list[dict[str, Any]]] = {identifier: [] for identifier in selected}
    locked_matches: dict[str, list[tuple[dict[str, Any], dict[str, Any]]]] = {identifier: [] for identifier in selected}
    for entry in catalog:
        if entry["id"] in selected:
            catalog_matches[entry["id"]].append(entry)
    for source in lock["sources"]:
        for skill in source["skills"]:
            if skill["id"] in selected:
                locked_matches[skill["id"]].append((source, skill))

    rows: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for identifier in sorted(selected):
        matches = catalog_matches[identifier]
        if len(matches) != 1:
            raise ValueError(f"Expected one catalog entry for {identifier!r}")
        entry = matches[0]
        locked = locked_matches[identifier]
        if len(locked) != 1:
            raise ValueError(f"Expected one source lock for {identifier!r}")
        source, skill = locked[0]
        if any(
            entry[key] != skill[key] for key in ("source_path", "install_name", "skill_file_sha256", "skill_dir_sha256")
        ) or (entry["source_repo"], entry["commit_sha"], entry["selected_ref"]) != (
            source["repo"],
            source["commit_sha"],
            source["selected_ref"],
        ):
            raise ValueError(f"Catalog entry differs from its source lock: {identifier}")
        rows.append((entry, source))
    if not rows:
        raise ValueError("Select at least one catalog skill")
    require_admitted_sources(root, ((source["repo"], source["commit_sha"]) for _, source in rows))
    return rows


def put(archive: zipfile.ZipFile, name: str, data: bytes, mode: str) -> None:
    """Write a compressed member with a fixed timestamp and portable mode.

    Parameters
    ----------
    archive : zipfile.ZipFile
        Open writable package ZIP.
    name : str
        Validated package-relative member path.
    data : bytes
        Original member payload.
    mode : str
        Git mode string for a regular or executable file.

    Returns
    -------
    None
        The member is written to the open archive.
    """
    item = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    item.create_system = 3
    item.external_attr = int(mode, 8) << 16
    archive.writestr(item, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)


def _portable_path_key(name: str) -> str:
    """Return the canonical caseless identity of a relative path.

    Parameters
    ----------
    name : str
        Path in its original spelling.

    Returns
    -------
    str
        Canonically decomposed comparison key.
    """
    decomposed = unicodedata.normalize("NFD", name)
    return unicodedata.normalize("NFD", decomposed.casefold())


def portable_inventory(names: Iterable[str]) -> set[str]:
    """Validate file and directory names for portable extraction.

    Parameters
    ----------
    names : iterable of str
        ZIP member names using relative POSIX paths.

    Returns
    -------
    set[str]
        Validated member names in their original spelling.

    Raises
    ------
    ValueError
        If a member path is nonportable, equivalent names collide, or a
        path is used as both a file and a directory.
    """
    members: set[str] = set()
    directories: dict[str, str] = {}
    file_keys: set[str] = set()
    for name in names:
        path = PurePosixPath(relative_path(name))
        folded = _portable_path_key(name)
        if folded in file_keys:
            raise ValueError(f"Package file paths collide: {name}")
        file_keys.add(folded)
        members.add(name)
        for parent in path.parents:
            if parent == PurePosixPath("."):
                continue
            spelling = parent.as_posix()
            if directories.setdefault(_portable_path_key(spelling), spelling) != spelling:
                raise ValueError(f"Package directory paths collide: {name}")
    if file_keys & directories.keys():
        raise ValueError("Package paths overlap as files and directories")
    return members


def _rebase_agent_ready(
    raw: bytes, entry: dict[str, Any], installed: str, installed_source: str, *, manual_only: bool = False
) -> bytes:
    """Adjust verified generated routes to the portable ZIP layout.

    Parameters
    ----------
    raw : bytes
        Archived agent-ready entrypoint.
    entry : dict
        Catalog record for its original layout.
    installed : str
        Entrypoint's package-relative path.
    installed_source : str
        Source mirror's package-relative entrypoint path.
    manual_only : bool
        Require the invocation restriction recorded in the source.

    Returns
    -------
    bytes
        Archived instructions with routes recalculated for the installation.

    Raises
    ------
    ValueError
        If the archived header or required route markers are inconsistent.
    """
    checkout_parent = PurePosixPath(entry["agent_ready_path"]).parent
    installed_parent = PurePosixPath(installed).parent
    original_source = posixpath.relpath(PurePosixPath(entry["mirrored_path"]) / "SKILL.md", checkout_parent)
    new_source = posixpath.relpath(installed_source, installed_parent)
    header, separator, body = raw.decode("utf-8").partition("\n---\n")
    fields = checkout_parent.name, entry["description"], entry["id"], entry["category"]
    expected_header = build_catalog.mirror_header(*fields, original_source, manual_only)
    title = f"\n# {entry['name']}\n\n"
    if (
        not separator
        or header != expected_header
        or checkout_parent.name != installed_parent.name
        or not body.startswith(title)
    ):
        raise ValueError(f"Unrecognized agent-ready header or title: {entry['id']}")

    instructions = _mirror_routes(
        body.removeprefix(title), entry["id"], checkout_parent, installed_parent, original_source, new_source
    )
    header = build_catalog.mirror_header(*fields, new_source, manual_only)
    return f"{header}{separator}{title}{instructions}".encode()


def _mirror_routes(
    instructions: str,
    identifier: str,
    checkout_parent: PurePosixPath,
    installed_parent: PurePosixPath,
    original_source: str,
    new_source: str,
) -> str:
    """Check all declared routes, rebasing them only when moving to a different layout."""
    mirror_marker = "- Source mirror:"
    old_mirror = f"\n{mirror_marker} `{original_source}`\n"
    if instructions.count(mirror_marker) != 1 or old_mirror not in instructions:
        raise ValueError(f"Missing or ambiguous agent-ready source route: {identifier}")
    instructions = instructions.replace(old_mirror, f"\n{mirror_marker} `{new_source}`\n")

    # Older wrappers also name the mirror in the first paragraph.
    legacy_opening = f"; open `{original_source}` only when "
    if instructions.count("; open `") != instructions.count(legacy_opening) or instructions.count(legacy_opening) > 1:
        raise ValueError(f"Ambiguous agent-ready source route: {identifier}")
    instructions = instructions.replace(legacy_opening, f"; open `{new_source}` only when ")
    if original_source != new_source and original_source in instructions:
        raise ValueError(f"Unrecognized agent-ready source route: {identifier}")

    for label, target in (
        ("Agent tools", "docs/agent-tools.md"),
        ("Static benchmark results", "docs/benchmark-results.md"),
    ):
        marker = f"[{label}]("
        old_link = posixpath.relpath(target, checkout_parent)
        if (
            instructions.count(marker) != 1
            or instructions.count(old_link) != 1
            or f"{marker}{old_link})" not in instructions
        ):
            raise ValueError(f"Missing or ambiguous agent-ready {label} link: {identifier}")
        new_link = posixpath.relpath(target, installed_parent)
        instructions = instructions.replace(f"{marker}{old_link})", f"{marker}{new_link})")

    return instructions


def _source_details(entry: dict[str, Any]) -> dict[str, Any]:
    """Select the catalog identity fields recorded in a portable package.

    Parameters
    ----------
    entry : dict
        Catalog row for the selected source version.

    Returns
    -------
    dict
        Skill ID, repository, revision, source paths and source hashes.
    """
    return {
        key: entry[key]
        for key in (
            "id",
            "source_repo",
            "commit_sha",
            "selected_ref",
            "source_path",
            "immutable_source_url",
            "skill_file_sha256",
            "skill_dir_sha256",
        )
    }


def _source_upstream(skill: dict[str, Any]) -> str | None:
    """Read the GitHub repository from an exact, commit-pinned source URL.

    Parameters
    ----------
    skill : dict
        Source metadata containing the URL, commit and repository-relative path.

    Returns
    -------
    str or None
        Canonical owner and repository from the URL, or None if inconsistent.
    """
    url, commit, path = (skill.get(key) for key in ("immutable_source_url", "commit_sha", "source_path"))
    if (
        not isinstance(url, str)
        or not url.startswith(GITHUB_HTTPS)
        or not isinstance(commit, str)
        or re.fullmatch(r"[0-9a-f]{40}", commit) is None
        or not isinstance(path, str)
        or not path
    ):
        return None
    repository, marker, selector = url.removeprefix(GITHUB_HTTPS).partition("/blob/")
    if (
        not marker
        or selector != f"{commit}/{path}"
        or normalize_origin(GITHUB_HTTPS + repository) != canonical_origin(repository)
    ):
        return None
    return repository


def _portable_selection(manifest: Any) -> tuple[list[str], list[str]]:
    """Partition the declared inventory without silently dropping malformed entries."""
    if not has_supported_manifest_version(manifest) or not isinstance(manifest.get("skills"), list):
        raise ValueError("Invalid maintained package manifest")
    portable: set[str] = set()
    repairs: set[str] = set()
    for item in manifest["skills"]:
        identity = item.get("skill_id") if isinstance(item, dict) else None
        if not isinstance(identity, str) or not identity.strip() or identity in portable or identity in repairs:
            raise ValueError("Missing or duplicate maintained skill identifier")
        path = item.get("overlay_path")
        parent = PurePosixPath(path).parent.as_posix() if canonical_package_path(path) else None
        if parent == MAINTAINED_ROOT:
            portable.add(identity)
        elif parent == "included/repaired/skills":
            repairs.add(identity)
        else:
            raise ValueError(f"{identity}: invalid maintained overlay path")
    return sorted(portable), sorted(repairs)


def _read_manifest(root: Path, revision: str) -> Any:
    return strict_json(git_bytes(root, "show", f"{revision}:{OVERLAY_MANIFEST}").decode("utf-8"))


def _select_maintained(
    root: Path,
    revision: str,
    rows: list[tuple[dict[str, Any], dict[str, Any]]],
    *,
    portable_subset: bool = False,
    manifest: dict[str, Any] | None = None,
) -> dict[str, tuple[dict[str, Any], dict[str, Any]]]:
    """Bind each maintained package to its recorded source and ZIP routes.

    Parameters
    ----------
    root : Path
        Collection Git checkout.
    revision : str
        Commit carrying the overlay manifest and source history.
    rows : list
        Selected catalog entries paired with their committed source locks.
    portable_subset : bool
        For discovery only, select the declared portable overlays among the rows.
        Export always requires a portable overlay for every requested ID.
    manifest : dict or None
        Already read from the same immutable tree during full preflight.

    Returns
    -------
    dict
        Skill IDs mapped to the overlay declaration and ZIP manifest row.

    Raises
    ------
    ValueError
        If the source, layout, provenance or license differs from its declaration.
    """
    if manifest is None:
        manifest = _read_manifest(root, revision)
    if portable_subset:
        portable, _ = _portable_selection(manifest)
        ids = set(portable)
        rows = [row for row in rows if row[0]["id"] in ids]
        if len(rows) != len(ids):
            raise ValueError("Maintained package is missing from the catalog")
    selected = [(entry, locked, committed_overlay(manifest, entry["id"])) for entry, locked in rows]
    history = {}
    if any(entry["commit_sha"] != item["source_commit"] for entry, _, item in selected):
        source_history = strict_json(git_bytes(root, "show", f"{revision}:{HISTORY_PATH}").decode("utf-8"))
        history = {
            (row["entry"]["id"], row["entry"]["commit_sha"]): row["entry"] for row in version_records(source_history)
        }
    details = {}
    for entry, locked, item in selected:
        identity = entry["id"]
        commit = item["source_commit"]
        source = entry if commit == entry["commit_sha"] else history.get((identity, commit))
        if source is None:
            raise ValueError(f"{identity}: maintained provenance has no recorded source version")
        if source is not entry:
            require_admitted_source(root, source["source_repo"], commit)
        overlay = PurePosixPath(item["overlay_path"])
        original = PurePosixPath(item["original_path"])
        alias = overlay.name
        files = item["package_file_sha256"]
        license_name = item.get("license")
        if overlay.parent.as_posix() != MAINTAINED_ROOT:
            raise ValueError(f"{identity}: maintained ZIP export requires an overlay under {MAINTAINED_ROOT}")
        if (
            build_catalog.agent_ready_name(alias) != alias
            or alias in TOOL_SKILLS
            or not original.parent.is_relative_to(overlay / "provenance")
            or files[original.relative_to(overlay).as_posix()] != source["skill_file_sha256"]
            or item["source_file_sha256"] != source["skill_file_sha256"]
            or item["source_url"] != source["immutable_source_url"]
            or files["SKILL.md"] != item["overlay_sha256"]
            or not isinstance(license_name, str)
            or not license_name.strip()
            or "LICENSE" not in files
            or files["LICENSE"] != item.get("license_file_sha256")
            or item.get("performance_status") != "unbenchmarked"
        ):
            raise ValueError(
                f"{identity}: maintained entrypoint, provenance or license differs from the recorded package"
            )
        upstream = _source_upstream(source)
        repository = source["source_repo"]
        origin = locked.get("origin_url", canonical_origin(repository))
        if upstream is None or (source is entry and canonical_origin(upstream) != normalize_origin(origin)):
            raise ValueError(f"{identity}: maintained source URL differs from its pinned repository or file")
        provenance = _source_details(source)
        if upstream != repository:
            provenance["upstream_repo"] = upstream
        details[identity] = (
            item,
            provenance
            | {
                "entrypoint": f".agents/skills/{alias}/SKILL.md",
                "maintained_entrypoint": f"{overlay}/SKILL.md",
                "source_entrypoint": original.as_posix(),
                "source_notice": f"{overlay}/LICENSE",
                "license": license_name,
                "performance_status": "unbenchmarked",
            },
        )
    return details


def _maintained_content(text: str, details: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """Validate the same frontmatter for search and export without rendering a wrapper for search."""
    metadata, body = parse(text)
    installed = PurePosixPath(details["entrypoint"]).parent
    errors = frontmatter_errors(metadata, installed.name)
    if metadata.get("license") != details["license"]:
        errors.append("license differs from the recorded package")
    if errors:
        raise ValueError(f"{details['id']}: " + "; ".join(errors))
    return metadata, body


def _maintained_wrapper(
    data: bytes, details: dict[str, Any], *, inline: bool = False, manual_only: bool = False
) -> tuple[bytes, str]:
    """Build the installed agent entrypoint for a maintained package.

    Parameters
    ----------
    data : bytes
        Original maintained instructions with their frontmatter.
    details : dict
        Verified routes and provenance for the selected package.
    inline : bool
        Include the rendered guide body at the discovery path.
    manual_only : bool
        Carry forward the pinned source's explicit invocation requirement.

    Returns
    -------
    tuple[bytes, str]
        Installed wrapper and validated description from the same source.

    Raises
    ------
    ValueError
        If the entrypoint's frontmatter differs from its manifest.
    """
    metadata, body = _maintained_content(data.decode("utf-8"), details)
    installed = PurePosixPath(details["entrypoint"]).parent
    description = metadata["description"]
    frontmatter: dict[str, Any] = {
        "name": installed.name,
        "description": description,
        "license": details["license"],
        "metadata": {"source_skill_id": details["id"], "variant": "maintained"},
    }
    if manual_only:
        frontmatter["disable-model-invocation"] = True
    for field in ("compatibility", "allowed-tools"):
        if field in metadata:
            frontmatter[field] = metadata[field]
    header = yaml.safe_dump(frontmatter, sort_keys=False, allow_unicode=True, width=4096)
    target = posixpath.relpath(details["maintained_entrypoint"], installed)
    policy = posixpath.relpath("docs/agent-tools.md", installed)
    intro = f"---\n{header}---\n\nOptionally use [agent tools]({policy})"
    if inline:
        body = citations.inline_body(body, details["maintained_entrypoint"], details["entrypoint"])
        wrapper = f"{intro}. Resolve bare filenames relative to the [original guide]({target}).\n\n{body}".encode()
        if max(len(wrapper), len(data)) > MAX_WRAPPER_BYTES:
            raise ValueError("Inline instructions exceed the wrapper byte budget")
    else:
        wrapper = f"{intro} and follow the [maintained instructions]({target}).\n".encode()
    return wrapper, description


def _overlay_stream(
    root: Path, revision: str, items: Iterable[dict[str, Any]], runtime: tuple[str, ...] = ()
) -> Iterator[tuple[str, str, str, bytes]]:
    """Read disjoint overlays in selection order within the existing path and blob budgets."""
    return _resource_stream(root, revision, runtime, ((item["overlay_path"],) for item in items))


def _overlay_members(
    item: dict[str, Any], resources: Iterator[tuple[str, str, str, bytes]]
) -> Iterator[tuple[str, str, str, bytes]]:
    """Verify each declared member. Callers must check for trailing resources after the final overlay."""
    return verified_overlay_files(item, islice(resources, len(item["package_file_sha256"])))


def _require_tree(root: Path, tree: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{40}", tree) or git_bytes(root, "cat-file", "-t", tree).strip() != b"tree":
        raise ValueError("Supply a full Git tree ID for the input check")


def preflight(
    root: Path,
    tree: str,
    identifiers: list[str],
    *,
    layout: str | None = None,
    linux_cocoindex: bool = False,
    inline: bool = False,
    original: bool = False,
    all_portable: bool = False,
) -> dict[str, Any]:
    """Check maintained inputs or a complete layout in a Git tree without producing a package."""
    if all_portable and (original or identifiers):
        raise ValueError("--original or explicit --skill IDs cannot be combined with --all-portable")
    _require_tree(root, tree)
    manifest = None
    extra: dict[str, list[str]] = {}
    if all_portable:
        manifest = _read_manifest(root, tree)
        identifiers, repairs = _portable_selection(manifest)
        if not identifiers:
            raise ValueError("The tree contains no portable maintained skills")
        extra["checkout_only_ids"] = repairs
    if not identifiers or len(set(identifiers)) != len(identifiers):
        raise ValueError("Select distinct catalog IDs for the input check")
    if inline and layout != "direct":
        raise ValueError("Inline instructions require the direct layout")
    if original and layout is None:
        raise ValueError("Select a layout to check original skills")
    if layout is not None:
        if layout not in {"direct", "library"}:
            raise ValueError("Choose direct or library for the layout check")
        summary = _render_layout(
            root,
            tree,
            identifiers,
            None,
            maintained=not original,
            portable_manifest=manifest,
            library=layout == "library",
            linux_cocoindex=linux_cocoindex,
            inline=inline,
        )
        return {
            "scope": "original_layout" if original else "maintained_layout",
            "collection_tree": tree,
            "layout": layout,
            "linux_cocoindex": linux_cocoindex,
            **({"inline": True} if inline else {}),
            **summary,
            **extra,
        }
    if linux_cocoindex:
        raise ValueError("Select a layout to check the Linux runtime")
    rows = selected_rows(root, tree, identifiers)
    overlays = _select_maintained(root, tree, rows, manifest=manifest)
    resources = _overlay_stream(root, tree, (item for item, _ in overlays.values()))
    observations = []
    for identity, (item, details) in overlays.items():
        total = 0
        for path, _, _, data in _overlay_members(item, resources):
            total += len(data)
            if path == details["maintained_entrypoint"]:
                _maintained_wrapper(data, details)
            elif path == details["source_entrypoint"]:
                build_catalog.manual_invocation(data, MAX_WRAPPER_BYTES)
        observations.append(
            {
                "id": identity,
                "files": len(item["package_file_sha256"]),
                "bytes": total,
                "original_raw_sha256": item["original_raw_sha256"],
            }
        )
    if next(resources, None) is not None:
        raise ValueError("Unexpected trailing package resource")
    return {"scope": "maintained_inputs", "collection_tree": tree, "skills": observations, **extra}


def _resolve_package_commit(root: Path, revision: str) -> str:
    """Resolve a Git revision to the full commit ID stored in a package.

    Parameters
    ----------
    root : Path
        Collection Git checkout containing the requested revision.
    revision : str
        Git revision or commit ID to resolve exactly once.

    Returns
    -------
    str
        Full lowercase SHA-1 of the collection commit.

    Raises
    ------
    ValueError
        If Git reports a commit ID the package manifest cannot represent.
    subprocess.SubprocessError
        If the input cannot be resolved to a commit.
    """
    commit = git_bytes(root, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}").decode().strip()
    if re.fullmatch(r"[0-9a-f]{40}", commit) is None:
        raise ValueError("An immutable collection revision is required")
    return commit


def _source_references(source: bytes, folder: str, files: dict[str, Any]) -> list[str]:
    """List only simple inline targets present in this exact mirror's ZIP inventory."""
    targets = set(re.findall(rb"\]\(\{baseDir\}/([A-Za-z0-9_./-]+)\)", source))
    links = []
    for target in sorted(targets):
        name = target.decode("ascii")
        if f"{folder}/{name}" in files:
            if name.endswith(".md"):
                links.append(f"- [`{name}`](../{folder}/{name})")
            else:
                links.append(f"- File `{folder}/{name}`")
    return ["Packaged references for `{baseDir}` links", "", *links, ""] if links else []


def _mirror_audits(raw: bytes, rows: list[tuple[dict[str, Any], dict[str, Any]]]) -> dict[str, dict[str, Any]]:
    """Verify findings from the same committed revision as the selected catalog rows."""
    audit = strict_json(raw)
    if audit["audit_version"] != 1 or not isinstance(audit["skills"], list):
        raise ValueError("Unsupported mirror audit format")
    entries = {entry["id"]: entry for entry, _ in rows}
    records: dict[str, dict[str, Any]] = {}
    for record in audit["skills"]:
        identity = record["skill_id"]
        if identity not in entries:
            continue
        entry = entries[identity]
        findings = record["findings"]
        if not isinstance(findings, list):
            raise ValueError(f"{identity}: invalid mirror audit findings")
        expected = audit_record(entry, findings)
        if identity in records or record != expected:
            raise ValueError(f"{identity}: duplicate or mismatched mirror audit")
        records[identity] = expected
    if missing := entries.keys() - records.keys():
        raise ValueError(f"Missing mirror audit for {', '.join(sorted(missing))}")
    return records


def _compatibility_notes(
    root: Path, revision: str, rows: list[tuple[dict[str, Any], dict[str, Any]]]
) -> dict[str, str]:
    """Read reviewed observations for exact mirror trees, including their supporting evidence."""
    path = "data/skill_compatibility.json"
    if not git_bytes(root, "ls-tree", revision, "--", path):
        return {}  # Earlier catalog revisions did not publish observations.
    table = strict_json(git_bytes(root, "show", f"{revision}:{path}"))
    if not isinstance(table, dict):
        raise ValueError("Invalid skill compatibility table")
    notes: dict[str, str] = {}
    evidence: dict[str, str] = {}
    for entry, _ in rows:
        key = entry["id"]
        if key not in table:
            continue
        record = table[key]
        if not isinstance(record, dict) or set(record) != {"note", "skill_dir_sha256", "evidence", "sha256"}:
            raise ValueError(f"Invalid compatibility record: {key}")
        if record["skill_dir_sha256"] != entry["skill_dir_sha256"]:
            raise ValueError(f"Stale compatibility record: {key}")
        _installed_search.compatibility_footer(record["note"])
        source = relative_path(record["evidence"])
        if not source.startswith("artifacts/research/") or not source.endswith(".json"):
            raise ValueError(f"Invalid compatibility evidence path: {key}")
        if evidence.setdefault(source, record["sha256"]) != record["sha256"]:
            raise ValueError(f"Conflicting compatibility evidence: {key}")
        notes[key] = record["note"]
    for paths in _path_batches((name,) for name in evidence):
        for name, _, _, raw in snapshot(root, revision, *paths):
            if hashlib.sha256(raw).hexdigest() != evidence.pop(name, None):
                raise ValueError(f"Stale compatibility evidence: {name}")
    if evidence:
        raise ValueError("Missing compatibility evidence")
    return notes


def _mirror_findings(
    root: Path, revision: str, rows: list[tuple[dict[str, Any], dict[str, Any]]]
) -> dict[str, list[str]]:
    """Render the admitted findings as literal offline text for the ZIP."""
    notes = {}
    raw = git_bytes(root, "show", f"{revision}:{MIRROR_AUDIT}")
    for identity, expected in _mirror_audits(raw, rows).items():
        findings = expected["findings"]
        lines = [f"    [{item['severity']}] {' '.join(item['detail'].split())}" for item in findings]
        notes[identity] = [f"Static audit `{expected['risk_level']}`", "", *lines]
    return notes


def _task_documents(
    root: Path,
    revision: str,
    rows: list[tuple[dict[str, Any], dict[str, Any]]],
    packages: dict[str, tuple[dict[str, Any], dict[str, Any]]],
    maintained: bool,
) -> Iterator[tuple[Document, str]]:
    """Read only the chosen variant's instructions. Bound Git argument length on Windows."""
    requested: dict[str, tuple[dict[str, Any], str]] = {}
    for entry, _ in rows:
        identity = entry["id"]
        if maintained:
            if identity not in packages:
                continue
            item, details = packages[identity]
            path = details["maintained_entrypoint"]
            digest = item["package_file_sha256"]["SKILL.md"]
        else:
            path = _mirror_path(entry) + "/SKILL.md"
            digest = entry["skill_file_sha256"]
        if path in requested:
            raise ValueError(f"Duplicate instruction path: {path}")
        requested[path] = (entry, digest)

    total = 0
    for paths in _path_batches((path,) for path in requested):
        for name, _, oid, raw in snapshot(root, revision, *paths):
            entry, digest = requested[name]
            if build_catalog.sha256_normalized_bytes(raw) != digest:
                raise ValueError(f"Instruction digest mismatch: {name}")
            total += len(raw)
            if total > 64 * 1024**2:
                raise ValueError("Skill instructions exceed the search budget")
            text = raw.decode("utf-8")
            title, summary = entry["name"], entry["description"]
            if maintained:
                item, details = packages[entry["id"]]
                title = PurePosixPath(item["overlay_path"]).name
                metadata, _ = _maintained_content(text, details)
                summary = metadata["description"]
            yield Document(entry["id"], title, summary, text), oid


def _distinct_instructions(matches: list[dict[str, Any]], digests: dict[str, str]) -> list[dict[str, Any]]:
    """Keep the first ranked source and all other matching IDs for each verified instruction file."""
    groups = _installed_search.instruction_groups((match["id"] for match in matches), digests)
    return [{**match, "same_instruction_ids": groups[match["id"]]} for match in matches if match["id"] in groups]


def _compact_lookup(page: dict[str, Any], maintained: bool) -> dict[str, Any]:
    """Project a verified page onto the selected install variant without changing ranking."""
    if "pages" in page:
        return {**page, "pages": [_compact_lookup(item, maintained) for item in page["pages"]]}
    matches = []
    for row in page["matches"]:
        selected = row["maintained"] if maintained else row
        item = {
            "id": row["id"],
            "install_name": selected["install_name"],
            "description": selected["description"],
            "mirror_risk": row["mirror_risk"],
        }
        if maintained:
            item["performance_status"] = selected["performance_status"]
        for field in ("compatibility", "same_instruction_ids", "overlap"):
            if field in row:
                item[field] = row[field]
        matches.append(item)
    return {**page, "variant": "maintained" if maintained else "original", "matches": matches}


def _task_page(
    entries: list[dict[str, Any]],
    digests: dict[str, str] | None,
    *,
    maintained: bool,
    varied: bool,
    limit: int,
    offset: int,
) -> dict[str, Any]:
    """Group and page a single independent ranking."""
    matches = _distinct_instructions(entries, digests) if digests is not None else entries
    return {
        "ranked_by": "maintained" if maintained else "original",
        **({"varied": True} if varied else {}),
        **({"matched_entries": len(entries)} if digests is not None else {}),
        **_package_search.window(matches, limit, offset),
    }


def find(
    root: Path,
    query: str,
    *,
    also: tuple[str, ...] = (),
    maintained: bool = False,
    limit: int = 5,
    offset: int = 0,
    task: bool = False,
    distinct: bool = False,
    varied: bool = False,
    explain: bool = False,
    tree: str | None = None,
) -> dict[str, Any]:
    """Look up metadata or rank a task against verified instructions from HEAD or an explicit Git tree."""
    if explain and not task:
        raise ValueError("--explain requires --task")
    if varied and not task:
        raise ValueError("--varied requires --task")
    if distinct and not task:
        raise ValueError("--distinct requires --task")
    queries = (query, *also)
    if len(queries) > 8:
        raise ValueError("Supply at most eight searches per lookup")
    if task and any(not text.strip() or len(text) > 4096 for text in queries):
        raise ValueError("Task search requires a description of 1 to 4096 characters")
    _package_search.check_window(limit, offset)
    if tree is None:
        revision = _resolve_package_commit(root, "HEAD")
        identity_field = "collection_commit"
    else:
        _require_tree(root, tree)
        revision = tree
        identity_field = "collection_tree"
    names = (CATALOG, SOURCE_LOCK, MIRROR_AUDIT, OVERLAY_MANIFEST)
    metadata = {name: data for name, _, _, data in snapshot(root, revision, *names)}
    if metadata.keys() != set(names):
        raise ValueError("Expected regular files for all discovery metadata")
    rows = selected_rows(root, revision, None, metadata=metadata)
    audits = _mirror_audits(metadata[MIRROR_AUDIT], rows)
    manifest = strict_json(metadata[OVERLAY_MANIFEST].decode("utf-8"))
    packages = _select_maintained(root, revision, rows, portable_subset=True, manifest=manifest)
    del metadata
    entries = []
    for entry, _ in rows:
        identity = entry["id"]
        overlay = None
        if identity in packages:
            item, details = packages[identity]
            overlay = {
                "install_name": PurePosixPath(item["overlay_path"]).name,
                "entrypoint": details["maintained_entrypoint"],
                "performance_status": details["performance_status"],
            }
        entries.append(
            {
                **{
                    key: entry[key]
                    for key in ("id", "name", "category", "description", "source_repo", "agent_ready_path")
                },
                "install_name": build_catalog.agent_ready_name(entry["install_name"]),
                "mirror_risk": audits[identity]["risk_level"],
                "maintained": overlay,
            }
        )
    by_id = {item["id"]: item for item in entries}

    # Catalog digests normalize whitespace. Only identical Git blobs are exact copies.
    blobs: dict[str, str] | None = {} if distinct else None

    def indexed() -> Iterator[Document]:
        for doc, oid in _task_documents(root, revision, rows, packages, maintained):
            if blobs is not None:
                blobs[doc.identifier] = oid
            if maintained:
                by_id[doc.identifier]["maintained"]["description"] = doc.description
            yield doc

    if task:
        batch = _package_search.TaskBatch(indexed(), queries)
        pages = []
        for position, keys in enumerate(batch.rank(varied=varied)):
            results = _task_page(
                [by_id[key] for key in keys], blobs, maintained=maintained, varied=varied, limit=limit, offset=offset
            )
            if explain:
                matches = results["matches"]
                overlap = batch.explain(position, [row["id"] for row in matches])
                # The same entry can occur on multiple pages with different overlap.
                results["matches"] = [{**row, "overlap": overlap[row["id"]]} for row in matches]
            pages.append(results)
    else:
        if maintained:
            entries = [by_id[doc.identifier] for doc in indexed()]
        pages = [
            _package_search.page(entries, text, maintained=maintained, limit=limit, offset=offset) for text in queries
        ]
    if not maintained:
        # Distinct groups can be different objects on each page. Verify the union, then annotate every occurrence.
        visible = {match["id"] for page in pages for match in page["matches"]}
        if visible:
            notes = _compatibility_notes(root, revision, [row for row in rows if row[0]["id"] in visible])
            for page in pages:
                for match in page["matches"]:
                    if match["id"] in notes:
                        match["compatibility"] = notes[match["id"]]
    return {identity_field: revision, **({"pages": pages} if also else pages[0])}


def project_instructions(library: bool) -> bytes:
    """Keep the installed project policy and the layout-specific entrypoint together."""
    header = "# Package instructions\n\nOptionally use [agent tools](docs/agent-tools.md).\n"
    return (header + ("\n" + library_layout.ROUTING if library else "")).encode()


def assemble(
    root: Path,
    revision: str,
    identifiers: list[str] | None,
    output: Path,
    *,
    linux_cocoindex: bool = False,
    maintained: bool = False,
    library: bool = False,
    inline: bool = False,
) -> None:
    """Assemble a new package archive from one committed collection tree.

    Parameters
    ----------
    root : Path
        Collection Git checkout containing the required package inputs.
    revision : str
        Git revision supplying the catalog, selected packages and tool runtime.
        Every revision, including a full object ID, must resolve to a commit before reading package inputs.
    identifiers : list[str] or None
        Exact IDs or None for a library of all original mirrors.
    output : Path
        New archive path with an existing parent directory.
    linux_cocoindex : bool
        Include Linux x86_64 CPU setup and search files when true.
    maintained : bool
        Include the committed maintained package for each selected ID when
        true. The default uses the source-mirror package variant.
    library : bool
        Expose one discovery skill and a paged index for on-demand access.
    inline : bool
        Include the guide body in each direct maintained entrypoint.

    Returns
    -------
    None
        A new ZIP is written to the requested output path.

    Raises
    ------
    ValueError
        If package inputs are inconsistent or the uncompressed members,
        including the manifest, exceed the package budget.
    subprocess.SubprocessError
        If Git cannot resolve the supplied revision or read its package inputs.

    Notes
    -----
    Use `export` to verify the ZIP in private staging before publishing it
    to the caller's output path.
    """
    _render_layout(
        root,
        revision,
        identifiers,
        output,
        linux_cocoindex=linux_cocoindex,
        maintained=maintained,
        library=library,
        inline=inline,
    )


def _render_layout(
    root: Path,
    revision: str,
    identifiers: list[str] | None,
    output: Path | None,
    *,
    linux_cocoindex: bool,
    maintained: bool,
    library: bool,
    legacy_router: library_layout.LegacyRouter | None = None,
    inline: bool = False,
    observe: Callable[[str, bytes], None] | None = None,
    portable_manifest: dict[str, Any] | None = None,
) -> dict[str, int | str]:
    """Render a commit archive or observe a maintained tree without producing a ZIP."""
    if inline and (not maintained or library):
        raise ValueError("Inline instructions require direct maintained skills")
    if observe is not None:
        if output is not None or not maintained or not identifiers or len(set(identifiers)) != len(identifiers):
            raise ValueError("Discovery requires distinct maintained skills and no archive output")
        _require_tree(root, revision)
    if output is not None:
        revision = _resolve_package_commit(root, revision)
    if identifiers is None and (not library or maintained):
        raise ValueError("Select at least one catalog skill")
    rows = selected_rows(root, revision, identifiers)
    wrapper_root = "library/skills" if library else ".agents/skills"
    overlays = _select_maintained(root, revision, rows, manifest=portable_manifest) if maintained else {}
    findings = {} if maintained else _mirror_findings(root, revision, rows)
    notes = {} if maintained else _compatibility_notes(root, revision, rows)
    files: dict[str, Any] = {}
    portable_paths: set[str] = set()
    skills: list[dict[str, Any]] = []
    results = ["# Benchmark status", ""]
    total_bytes = 0
    with (
        zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6)
        if output is not None
        else nullcontext()
    ) as archive:

        def write(name: str, data: bytes, mode: str = "100644", *, git_blob: str | None = None) -> None:
            nonlocal total_bytes
            relative_path(name)
            normalized = _portable_path_key(name)
            if normalized in portable_paths:
                raise ValueError(f"Package file paths collide: {name}")
            total_bytes += len(data)
            if total_bytes > MAX_BYTES or len(files) >= MAX_FILES:
                raise ValueError("Package exceeds the resource budget")
            portable_paths.add(normalized)
            if archive is not None:
                put(archive, name, data, mode)
            if observe is not None:
                observe(name, data)
            files[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "mode": mode}
            if git_blob:
                files[name]["git_blob"] = git_blob

        runtime = (*RUNTIME_PATHS, *LINUX_COCOINDEX_PATHS) if linux_cocoindex else RUNTIME_PATHS
        search = library_layout.SEARCH_FILES if library else {}
        # Git lists these individual files in byte order in the original ZIP layout.
        inputs = tuple(sorted((*runtime, *search)))
        resources = (
            _overlay_stream(root, revision, (item for item, _ in overlays.values()), inputs)
            if maintained
            else _mirror_stream(root, revision, rows, inputs)
        )
        programs = []
        for expected, (name, mode, oid, data) in zip(inputs, islice(resources, len(inputs)), strict=True):
            if name != expected:
                raise ValueError("Package runtime differs from the required file list")
            if name in search:
                programs.append((search[name][0], mode, oid, data))
                continue
            write(name, data, mode, git_blob=oid)
        if set(files) != set(runtime):
            raise ValueError("Package runtime differs from the required file list")
        readme = (
            "# Use the installed library\n\n" + library_layout.ROUTING + "\n" if library else DIRECT_INTRO
        ) + PACKAGE_SETUP
        search_version = library_layout.SearchVersion.PREVIEW
        if library:
            for program_path, mode, oid, data in programs:
                write(program_path, data, mode, git_blob=oid)
            search_version = library_layout.verify_search_program(files)
            readme += "\n" + library_layout.search_help(search_version, legacy_router)
        if linux_cocoindex:
            readme += LINUX_README
        if maintained:
            readme += MAINTAINED_README
        policy = AGENT_POLICY
        if linux_cocoindex:
            policy += "\nFor Linux setup and source-bound search, see [local code search](../README.md#local-code-search-on-linux).\n"
        write("README.md", readme.encode())
        write("AGENTS.md", project_instructions(library))
        write(".gitignore", b".venv/\n")
        write("docs/agent-tools.md", policy.encode())

        notices: dict[str, str] = {}
        checkout_targets: set[str] = set()
        for entry, source in rows:
            if maintained:
                item, details = overlays[entry["id"]]
                if library:
                    details = details | {
                        "entrypoint": f"{wrapper_root}/{PurePosixPath(item['overlay_path']).name}/SKILL.md"
                    }
                overlay = item["overlay_path"]
                available = citations.destinations(f"{overlay}/{path}" for path in item["package_file_sha256"])
                guide = None
                manual_only = False
                for name, mode, oid, data in _overlay_members(item, resources):
                    relative = name.removeprefix(overlay + "/")
                    if relative.startswith(citations.COPIES):
                        raise ValueError(f"Reserved checkout provenance path: {name}")
                    installed_blob: str | None = oid
                    if relative.endswith(".md") and not relative.startswith("provenance/"):
                        rendered, targets = citations.render(overlay, name, data, revision, available)
                        if targets:
                            checkout_targets.update(targets)
                            write(f"{overlay}/{citations.COPIES}{relative}", data, mode, git_blob=oid)
                            data, installed_blob = rendered, None
                    write(name, data, mode, git_blob=installed_blob)
                    if name == details["maintained_entrypoint"]:
                        guide = data
                    elif name == details["source_entrypoint"]:
                        manual_only = build_catalog.manual_invocation(data, MAX_WRAPPER_BYTES)
                if guide is None:
                    raise ValueError("Missing maintained guide")
                wrapper, description = _maintained_wrapper(guide, details, inline=inline, manual_only=manual_only)
                if library:
                    details.update(
                        category=entry["category"],
                        preview=library_layout.summary(description),
                        search_name=PurePosixPath(overlay).name,
                        search_description=description,
                    )
                write(details["entrypoint"], wrapper)
                skills.append(details)
                results.extend(
                    [
                        f"## {entry['name']}",
                        "",
                        f"Catalog ID `{details['id']}`",
                        f"Original source revision `{details['commit_sha']}`",
                        "Maintained evaluation status `unbenchmarked`",
                        "",
                        f"[Pinned original instructions]({details['immutable_source_url']})",
                        "",
                    ]
                )
                continue
            alias = build_catalog.agent_ready_name(entry["install_name"])
            prefix = f"{wrapper_root}/{alias}"
            mirror = entry["mirrored_path"] + "/"
            mirror_target = f"sources/{alias}"
            expected_entrypoint = mirror_target + "/SKILL.md"
            source_text = b""
            for name, mode, oid, data in resources:
                if name == entry["agent_ready_path"]:
                    archived = data
                    break
                if not name.startswith(mirror):
                    raise ValueError(f"Unexpected mirror resource: {name}")
                if name == mirror + "SKILL.md":
                    source_text = data
                write(mirror_target + "/" + name.removeprefix(mirror), data, mode, git_blob=oid)
            else:
                raise ValueError(f"Missing agent-ready file: {entry['id']}")
            if expected_entrypoint not in files:
                raise ValueError(f"Source mirror entrypoint is missing: {entry['id']}")
            installed_entrypoint = prefix + "/SKILL.md"
            wrapper = _rebase_agent_ready(
                archived,
                entry,
                installed_entrypoint,
                expected_entrypoint,
                manual_only=build_catalog.manual_invocation(source_text, MAX_WRAPPER_BYTES),
            )
            if b"{baseDir}" in source_text:
                folder = posixpath.relpath(mirror_target, prefix)
                wrapper += f"\nResolve the original skill's `baseDir` placeholder from `{folder}` relative to this file.\n".encode()
            note = notes.get(entry["id"])
            if note:
                wrapper += _installed_search.compatibility_footer(note)
            write(installed_entrypoint, wrapper)
            details = _source_details(entry) | {
                "entrypoint": installed_entrypoint,
                "source_entrypoint": expected_entrypoint,
                **({"compatibility": note} if note else {}),
            }
            if library:
                details.update(
                    category=entry["category"],
                    preview=library_layout.summary(entry["description"]),
                    search_name=entry["name"],
                    search_description=entry["description"],
                )
            if notice := source.get("preserved_notice"):
                if notice["commit_sha"] != entry["commit_sha"] or not notice["path"].startswith(
                    "artifacts/source-notices/"
                ):
                    raise ValueError(f"Preserved notice binding differs: {entry['id']}")
                path = notice["path"]
                target = notices.get(path)
                if target is None:
                    [(name, mode, oid, data)] = list(snapshot(root, revision, path))
                    if name != path or hashlib.sha256(data).hexdigest() != notice["sha256"]:
                        raise ValueError(f"Preserved notice bytes differ: {entry['id']}")
                    target = "docs/source-notices/" + notice["sha256"] + "/" + PurePosixPath(path).name
                    if target not in files:
                        write(target, data, mode, git_blob=oid)
                    notices[path] = target
                details["source_notice"] = target
            skills.append(details)
            results.extend(
                [
                    f"## {entry['name']}",
                    "",
                    f"Catalog ID `{entry['id']}`",
                    f"Source revision `{entry['commit_sha']}`",
                    f"Recorded catalog status `{entry['benchmark_status']}`",
                    "",
                    *findings[entry["id"]],
                    "",
                    *_source_references(source_text, mirror_target, files),
                    f"[Pinned upstream instructions]({entry['immutable_source_url']})",
                    "",
                ]
            )

        # Exhaust the final Git batch so its framing and trailing bytes are checked.
        if next(resources, None) is not None:
            raise ValueError("Unexpected trailing package resource")
        results.extend(
            [
                "Catalog records describe the pinned skill. Package integrity and discovery are separate from",
                "runtime outcomes and comparative model effectiveness.",
                "",
            ]
        )
        write("docs/benchmark-results.md", "\n".join(results).encode())
        # Preflight and worker staging must hash exactly the same tree manifest.
        identity = "collection_commit" if archive is not None else "collection_tree"
        record: dict[str, Any] = {
            "schema_version": 1,
            identity: revision,
            "skills": skills,
            "files": files,
        }
        if library:
            record.update(
                schema_version=3,
                variant="maintained" if maintained else "original",
                routing_version=library_layout.ROUTING_VERSION,
            )
            for name, data in library_layout.directory(skills, search=search_version, legacy=legacy_router).items():
                write(name, data)
        elif maintained:
            record.update(schema_version=2, variant="maintained")
        if inline:
            record["inline"] = True
        if checkout_targets:
            # Resolve only regular files in this commit. No cited executable enters the archive.
            actual = {name for name, *_ in snapshot(root, revision, *sorted(checkout_targets), ordered=True)}
            if actual != checkout_targets:
                raise ValueError("A checkout citation does not refer to a committed file")
            record.update(schema_version=4, library=library)
        if linux_cocoindex:
            record["linux_cocoindex"] = True
        manifest = json_bytes(record)
        size = total_bytes + len(manifest)
        summary: dict[str, int | str] = {
            "skills": len(skills),
            "files": len(files),
            "checkout_targets": len(checkout_targets),
        }
        if archive is None:
            summary["manifest_sha256"] = hashlib.sha256(manifest).hexdigest()
            if observe is None:
                # The export estimate includes the longer key. Both object IDs have the same width.
                summary["preview_uncompressed_bytes"] = size
                size += len("collection_commit") - len(identity)
        if size > MAX_BYTES:
            raise ValueError("Package exceeds the resource budget")
        if archive is not None:
            put(archive, MANIFEST, manifest, "100644")
        if observe is not None:
            observe(MANIFEST, manifest)
        summary["uncompressed_bytes"] = size
        return summary


def _verify_maintained_routes(skill: dict[str, Any], alias: str, inventory: set[str]) -> str:
    """Validate a maintained entrypoint, notice and source identity.

    Parameters
    ----------
    skill : dict
        Selected package skill metadata.
    alias : str
        Verified installed skill directory name.
    inventory : set[str]
        Canonical ZIP member paths.

    Returns
    -------
    str
        Maintained skill directory within the archive.

    Raises
    ------
    ValueError
        If any required route or recorded source identity is inconsistent.
    """
    root = PurePosixPath(MAINTAINED_ROOT, alias)
    original = PurePosixPath(relative_path(skill.get("source_entrypoint")))
    maintained_entrypoint = f"{root}/SKILL.md"
    notice = f"{root}/LICENSE"
    repository = skill.get("source_repo")
    upstream = _source_upstream(skill)
    if (
        skill.get("maintained_entrypoint") != maintained_entrypoint
        or skill.get("source_notice") != notice
        or not original.parent.is_relative_to(root / "provenance")
        or {maintained_entrypoint, notice, original.as_posix()} - inventory
        or not isinstance(skill.get("license"), str)
        or not skill["license"].strip()
        or skill.get("performance_status") != "unbenchmarked"
        or not isinstance(repository, str)
        or not repository
        or upstream is None
        or skill.get("upstream_repo", repository) != upstream
    ):
        raise ValueError(f"{skill['id']}: packaged maintained routes or source identity differ")
    return root.as_posix()


@contextmanager
def _open_package_for_verification(path: Path) -> Iterator[BufferedReader]:
    """Use one file handle for ZIP reads and check its metadata afterward.

    Parameters
    ----------
    path : Path
        Archive to open for binary reading.

    Yields
    ------
    io.BufferedReader
        Open archive handle used for member reads and the raw SHA-256.

    Raises
    ------
    ValueError
        If the open archive changes size or modification time during reading.
    """
    with path.open("rb") as raw:
        before = os.fstat(raw.fileno())
        yield raw
        after = os.fstat(raw.fileno())
        if (after.st_size, after.st_mtime_ns) != (before.st_size, before.st_mtime_ns):
            raise ValueError("Package changed during verification")


def _verify_search(manifest: dict[str, Any], archive: zipfile.ZipFile) -> library_layout.SearchVersion:
    """Verify version 3 search inputs and identify the installed launcher's capabilities."""
    files = manifest["files"]
    search_version = library_layout.verify_search_program(files)
    rows = _installed_search.entries(manifest)
    if any(library_layout.summary(row["search_description"]) != row["preview"] for row in rows.values()):
        raise ValueError("Library search description differs from its preview")
    size = archive.getinfo(MANIFEST).file_size
    total = sum(
        archive.getinfo(path).file_size
        for row in rows.values()
        for path in _installed_search.instruction_paths(manifest, row)
    )
    if size > _installed_search.MAX_MANIFEST or total > _installed_search.MAX_INSTRUCTIONS:
        raise ValueError("Package exceeds the library search budget")
    return search_version


def _verify_mirror_wrapper(raw: bytes, entry: PurePosixPath, skill: dict[str, Any], manual_only: bool) -> str:
    """Check both visible instructions and machine-readable mirror metadata."""
    header, separator, body = raw.decode("utf-8").partition("\n---\n")
    lines = header.split("\n")
    if not separator or len(lines) != 8 + int(manual_only):
        raise ValueError("Missing mirror header")
    # The generated header uses JSON scalars, including escaped Unicode.
    description = strict_json(lines[2].removeprefix("description: "))
    category = strict_json(lines[-3].removeprefix("  category: "))
    source = posixpath.relpath(skill["source_entrypoint"], entry.parent)
    commit = skill.get("commit_sha")
    if (
        not isinstance(description, str)
        or not isinstance(category, str)
        or header
        != build_catalog.mirror_header(entry.parent.name, description, skill["id"], category, source, manual_only)
        or skill.get("category", category) != category
        or not isinstance(commit, str)
        or body.count("- Source commit:") != 1
        or f"\n- Source commit: `{commit}`\n" not in body
    ):
        raise ValueError("Mirror metadata differs")
    _mirror_routes(body, skill["id"], entry.parent, entry.parent, source, source)
    return description


def _verify_wrapper(archive: zipfile.ZipFile, skill: dict[str, Any], maintained: bool, *, inline: bool = False) -> None:
    """Check what the client reads against the routes declared in the manifest."""
    entry = PurePosixPath(skill["entrypoint"])
    try:
        if archive.getinfo(entry.as_posix()).file_size > MAX_WRAPPER_BYTES:
            raise ValueError("Wrapper exceeds its byte budget")
        raw = archive.read(entry.as_posix())
        _installed_search.check_compatibility(raw, skill, original=not maintained)
        with archive.open(skill["source_entrypoint"]) as stream:
            manual_only = build_catalog.manual_invocation(stream.read(MAX_WRAPPER_BYTES + 1), MAX_WRAPPER_BYTES)
        if maintained:
            # Linked wrappers only need the header. Inline verification also binds every body byte.
            if inline and archive.getinfo(skill["maintained_entrypoint"]).file_size > MAX_WRAPPER_BYTES:
                raise ValueError("Inline guide exceeds its byte budget")
            with archive.open(skill["maintained_entrypoint"]) as stream:
                prefix = stream.read(MAX_WRAPPER_BYTES)
            fence = re.search(rb"\n---\r?\n", prefix)
            if not fence:
                raise ValueError("Missing or oversized maintained header")
            expected, description = _maintained_wrapper(
                prefix if inline else prefix[: fence.end()], skill, inline=inline, manual_only=manual_only
            )
            if raw != expected:
                raise ValueError("Maintained instructions differ")
        else:
            description = _verify_mirror_wrapper(raw, entry, skill, manual_only)
        if skill.get("search_description", description) != description:
            raise ValueError("Library description differs")
    except ValueError as exc:
        raise ValueError(f"Package wrapper differs from its declared instructions: {entry}") from exc


def _install_permissions(target: Path, entry: zipfile.ZipInfo) -> None:
    """Check the effective mode while failure can still discard the staging tree."""
    if os.name == "nt":
        return
    permissions = (entry.external_attr >> 16) & 0o777
    target.chmod(permissions)
    if stat.S_IMODE(target.lstat().st_mode) != permissions:
        raise ValueError(f"Cannot preserve POSIX permissions for {entry.filename}. Choose a compatible filesystem.")


def _check_installation(root: Path, entries: list[zipfile.ZipInfo], digests: dict[str, str]) -> None:
    """Compare a quiescent installation with the verified archive, including implicit directories."""
    pending = {entry.filename: entry for entry in entries}
    directories = {parent.as_posix() for name in pending for parent in PurePosixPath(name).parents}
    stack = [root]
    while stack:
        path = stack.pop()
        name = path.relative_to(root).as_posix()
        info = path.lstat()
        if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Installation contains a reparse point")
        if name in directories:
            if not stat.S_ISDIR(info.st_mode):
                raise ValueError("Expected an installation directory")
            with os.scandir(path) as children:
                for child in children:
                    item = path / child.name
                    relative = item.relative_to(root).as_posix()
                    if relative not in directories and relative not in pending:
                        raise ValueError("Unexpected installation entry")
                    stack.append(item)
            continue
        entry = pending.pop(name)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size != entry.file_size:
            raise ValueError(f"Installed file type, link count or size differs: {name}")
        if os.name == "posix" and stat.S_IMODE(info.st_mode) != (entry.external_attr >> 16) & 0o777:
            raise ValueError(f"Installed file permissions differ: {name}")
        with path.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != digests[name]:
                raise ValueError(f"Installed file digest differs: {name}")
    if pending:
        raise ValueError(f"Missing installed file: {min(pending)}")


def _verify_package(
    path: Path,
    destination: Path | None = None,
    *,
    rebuild_from: Path | None = None,
    installed: Path | None = None,
    recovery: tuple[str, Path] | None = None,
) -> dict[str, Any]:
    """Validate an archive and optionally write verified members to staging.

    Parameters
    ----------
    path : Path
        ZIP supplying the manifest and member bytes.
    destination : Path or None
        Private staging directory. None skips installation.
    rebuild_from : Path or None
        Optional local checkout for reproducing the manifest from its recorded commit.
    installed : Path or None
        Existing installation to compare without modifying it.
    recovery : tuple[str, Path] or None
        Selected catalog ID and staging path for one reviewed upstream Markdown file.

    Returns
    -------
    dict
        Collection identity, counts, archive SHA-256 and active package flags.

    Raises
    ------
    ValueError
        If metadata, names, sizes or content disagree with the package contract.
    OSError
        If the archive cannot be read or verified bytes cannot be staged.
    zipfile.BadZipFile
        If the input cannot be parsed as a ZIP.
    """
    with _open_package_for_verification(path) as raw, zipfile.ZipFile(raw) as archive:
        entries = archive.infolist()
        if len(entries) > MAX_FILES + 1 or sum(item.file_size for item in entries) > MAX_BYTES:
            raise ValueError("Package exceeds its resource budget")
        if any(
            item.is_dir() or item.create_system != 3 or item.external_attr >> 16 not in {0o100644, 0o100755}
            for item in entries
        ):
            raise ValueError("Package members must be regular files with portable modes")
        inventory = portable_inventory(item.filename for item in entries)
        if MANIFEST not in inventory:
            raise ValueError("Package manifest is missing")
        manifest_bytes = archive.read(MANIFEST)
        manifest = strict_json(manifest_bytes.decode("utf-8"))
        if not isinstance(manifest, dict):
            raise ValueError("Package manifest must be a JSON object")
        files, skills, revision = (manifest.get(key) for key in ("files", "skills", "collection_commit"))
        schema = manifest.get("schema_version")
        library = manifest.get("library") if schema == 4 else schema == 3
        variant = manifest.get("variant")
        maintained = variant == "maintained"
        if (
            type(schema) is not int
            or type(library) is not bool
            or (schema, variant)
            not in ((1, None), (2, "maintained"), (3, "original"), (3, "maintained"), (4, "maintained"))
            or not isinstance(files, dict)
            or inventory != set(files) | {MANIFEST}
            or MANIFEST in files
            or not isinstance(revision, str)
            or re.fullmatch(r"[0-9a-f]{40}", revision) is None
            or not isinstance(skills, list)
            or not skills
        ):
            raise ValueError("Package manifest differs from its expected schema or file inventory")
        linux_cocoindex = manifest.get("linux_cocoindex", False)
        inline = manifest.get("inline", False)
        if "inline" in manifest and (inline is not True or not maintained or library):
            raise ValueError("Invalid inline package declaration")
        linux_files = set(LINUX_COCOINDEX_PATHS)
        if type(linux_cocoindex) is not bool or linux_files & files.keys() != (
            linux_files if linux_cocoindex else set()
        ):
            raise ValueError("Package Linux CocoIndex runtime differs from its manifest")
        runtime = {*RUNTIME_PATHS, *linux_files} if linux_cocoindex else set(RUNTIME_PATHS)
        required = {*runtime, "README.md", "AGENTS.md", "docs/agent-tools.md", "docs/benchmark-results.md"}
        if required - files.keys():
            raise ValueError("The package is missing a required runtime or policy file")
        identities: set[str] = set()
        discovery = {f".agents/skills/{name}/SKILL.md" for name in TOOL_SKILLS}
        entrypoints: set[str] = set()
        wrapper_root = "library/skills" if library else ".agents/skills"
        maintained_roots = set()
        for skill in skills:
            if not isinstance(skill, dict):
                raise ValueError("A packaged skill must be a JSON object")
            identifier = skill.get("id")
            entry = PurePosixPath(relative_path(skill.get("entrypoint")))
            notice = skill.get("source_notice")
            if (
                not isinstance(identifier, str)
                or not identifier
                or identifier in identities
                or entry.as_posix() not in inventory
                or entry.name != "SKILL.md"
                or entry.parent.parent.as_posix() != wrapper_root
                or entry.as_posix() in entrypoints
                or entry.as_posix() in discovery
                or len(entry.parent.name) > 64
                or build_catalog.agent_ready_name(entry.parent.name) != entry.parent.name
                or ("source_notice" in skill and (not isinstance(notice, str) or notice not in inventory))
            ):
                raise ValueError("A packaged skill has an inconsistent source or entrypoint")
            if maintained:
                maintained_roots.add(_verify_maintained_routes(skill, entry.parent.name, inventory))
            else:
                mirror = f"sources/{entry.parent.name}/SKILL.md"
                if mirror not in inventory or skill.get("source_entrypoint") != mirror:
                    raise ValueError("A packaged skill has an inconsistent source or entrypoint")
            identities.add(identifier)
            entrypoints.add(entry.as_posix())
        legacy_router = None
        expected_library: set[str] = set()
        if library:
            discovery.add(library_layout.ROUTER)
            version = manifest.get("routing_version", 1)
            search_version = _verify_search(manifest, archive) if version == 3 else library_layout.SearchVersion.PREVIEW
            legacy_router = library_layout.legacy_router(files, search_version)
            generated = library_layout.directory(skills, version=version, search=search_version, legacy=legacy_router)
            expected_library = entrypoints | (generated.keys() - discovery)
            if version == 3:
                expected_library.update(path for path, _ in library_layout.SEARCH_FILES.values())
            for name, payload in generated.items():
                metadata = files.get(name)
                if not isinstance(metadata, dict) or metadata.get("sha256") != hashlib.sha256(payload).hexdigest():
                    raise ValueError(f"Package library routing differs: {name}")
        else:
            if "routing_version" in manifest:
                raise ValueError("Direct packages cannot declare library routing")
            discovery.update(entrypoints)
        if {name for name in files if name.casefold().startswith("library/")} != expected_library:
            raise ValueError("Package library inventory differs from the selected skills")
        if {name for name in files if name.casefold().startswith(".agents/skills/")} != discovery:
            raise ValueError("Package skill discovery inventory differs from the selected and bundled skills")
        if maintained:
            roots = {"/".join(name.split("/", 4)[:4]) for name in files if name.startswith(MAINTAINED_ROOT + "/")}
            if roots != maintained_roots or any(name.startswith("sources/") for name in files):
                raise ValueError("Package maintained inventory differs from the selected skills")
        derived = (
            citations.verify(archive, files, maintained_roots, revision, copies=schema == 4) if maintained else set()
        )
        committed_paths = (MAINTAINED_ROOT + "/",) if maintained else ("sources/", "docs/source-notices/")
        for name, row in files.items():
            member = archive.getinfo(name)
            mode = member.external_attr >> 16
            if not isinstance(row, dict):
                raise ValueError(f"Package file metadata must be a JSON object: {name}")
            recorded_mode, recorded_size = row.get("mode"), row.get("bytes")
            if (
                not isinstance(recorded_mode, str)
                or recorded_mode not in GIT_MODES
                or mode != int(recorded_mode, 8)
                or type(recorded_size) is not int
                or member.file_size != recorded_size
            ):
                raise ValueError(f"Package file metadata differs: {name}")
            blob = row.get("git_blob")
            if (
                name not in derived
                and (name in runtime or name.startswith(committed_paths))
                and not isinstance(blob, str)
            ):
                raise ValueError(f"Package Git blob identity is missing: {name}")
            sha256 = hashlib.sha256()
            sha1 = hashlib.sha1(git_blob_header(member.file_size), usedforsecurity=False) if blob is not None else None
            target = destination / name if destination is not None else None
            if target is not None:
                target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, target.open("xb") if target is not None else nullcontext() as copy:
                while block := source.read(1024 * 1024):
                    sha256.update(block)
                    if sha1 is not None:
                        sha1.update(block)
                    if copy is not None:
                        copy.write(block)
            if sha256.hexdigest() != row.get("sha256"):
                raise ValueError(f"Package file digest differs: {name}")
            if name == "AGENTS.md" and sha256.digest() != hashlib.sha256(project_instructions(library)).digest():
                raise ValueError("Package project instructions differ from the selected layout")
            if sha1 is not None and sha1.hexdigest() != blob:
                raise ValueError(f"Package Git blob checksum differs: {name}")
            if target is not None:
                _install_permissions(target, member)
        for skill in skills:
            _verify_wrapper(archive, skill, maintained, inline=inline)
        raw.seek(0)
        digest = hashlib.file_digest(raw, "sha256").hexdigest()
        if destination is not None:
            target = destination / MANIFEST
            with target.open("xb") as copy:
                copy.write(manifest_bytes)
            _install_permissions(target, archive.getinfo(MANIFEST))
        report: dict[str, Any] = {
            "collection_commit": revision,
            "skills": len(skills),
            "files": len(files),
            "sha256": digest,
        }
        if linux_cocoindex:
            report["linux_cocoindex"] = True
        if inline:
            report["inline"] = True
        if library:
            report["library"] = True
        if maintained or library:
            report["variant"] = variant
        if rebuild_from is not None:
            with tempfile.TemporaryDirectory() as folder:
                rebuilt = Path(folder) / "rebuilt.zip"
                _render_layout(
                    rebuild_from,
                    revision,
                    [skill["id"] for skill in skills],
                    rebuilt,
                    linux_cocoindex=linux_cocoindex,
                    maintained=maintained,
                    library=library,
                    legacy_router=legacy_router,
                    inline=inline,
                )
                with zipfile.ZipFile(rebuilt) as expected:
                    if expected.read(MANIFEST) != manifest_bytes:
                        raise ValueError("Package manifest differs from the recorded commit rebuild")
            report["manifest_reproduced"] = True
        if installed is not None:
            digests = {name: row["sha256"] for name, row in files.items()}
            digests[MANIFEST] = hashlib.sha256(manifest_bytes).hexdigest()
            try:
                _check_installation(installed, entries, digests)
            except OSError as error:
                raise ValueError(f"Cannot read installation ({type(error).__name__})") from error
            report["installation_verified"] = True
        if recovery is not None:
            if not maintained:
                raise ValueError("Source recovery requires a maintained package")
            identifier, staging = recovery
            content, report["recovery"] = _package_recovery.recover(archive, skills, identifier)
            staging.write_bytes(content)
        return report


def verify(path: Path, *, rebuild_from: Path | None = None, installed: Path | None = None) -> dict[str, Any]:
    """Verify a skill ZIP and report its content identity.

    Parameters
    ----------
    path : Path
        Existing package ZIP to read without extracting members.
    rebuild_from : Path or None
        Rebuild from this checkout and compare the manifest after checking all members.
        None performs standalone verification without Git.
    installed : Path or None
        Check an existing, idle installation against every verified ZIP member.

    Returns
    -------
    dict
        Collection commit, selected skill and file counts, ZIP SHA-256 and
        any selected package variant or Linux runtime flag. A successful
        rebuild adds manifest_reproduced with the value True. A matching
        installation adds installation_verified with the value True.

    Raises
    ------
    OSError
        If the package cannot be read.
    ValueError
        If its inventory, recorded identities or resource limits are invalid.
    subprocess.SubprocessError
        If Git cannot supply the requested rebuild inputs.
    zipfile.BadZipFile
        If the input cannot be parsed as a ZIP.
    NotImplementedError
        If this Python runtime cannot read a required ZIP version or feature.
    """
    return _verify_package(path, rebuild_from=rebuild_from, installed=installed)


def _stage_beside(destination: Path, prefix: str) -> tempfile.TemporaryDirectory[str]:
    """Allocate temporary staging on the destination's filesystem.

    Parameters
    ----------
    destination : Path
        Requested final path beneath an existing directory.
    prefix : str
        Prefix for the temporary directory name.

    Returns
    -------
    tempfile.TemporaryDirectory[str]
        Owned staging directory. Enter its context to ensure removal.

    Raises
    ------
    OSError
        If staging cannot be created. A missing or invalid parent is reported
        using the requested parent path.
    """
    try:
        return tempfile.TemporaryDirectory(prefix=prefix, dir=destination.parent)
    except (FileNotFoundError, NotADirectoryError) as error:
        raise type(error)(
            error.errno, "Package output requires an existing parent directory", os.fspath(destination.parent)
        ) from error


def extract(package: Path, destination: Path) -> dict[str, Any]:
    """Verify and install a skill ZIP into a fresh directory.

    Parameters
    ----------
    package : Path
        Existing package ZIP supplying the installed files and manifest.
    destination : Path
        New installation directory beneath an existing parent.

    Returns
    -------
    dict
        The same package identity and counts returned by `verify`.

    Raises
    ------
    OSError
        If the archive cannot be read or the installation cannot be written.
    ValueError
        If the destination already exists or archive verification fails.
    zipfile.BadZipFile
        If the input cannot be parsed as a ZIP.
    NotImplementedError
        If this Python runtime cannot read a required ZIP version or feature.

    Notes
    -----
    Members are verified in a private staging directory before the chosen
    path is installed. POSIX extraction preserves portable executable modes.
    """
    if destination.exists() or destination.is_symlink():
        raise ValueError("Choose a new installation directory")
    with _stage_beside(destination, ".skill-install-") as scratch:
        staging = Path(scratch) / "package"
        staging.mkdir(mode=0o700)
        report = _verify_package(package, staging)
        publish_fresh_directory(staging, destination)
    return report


def _publish_file(staged: Path, output: Path) -> None:
    """Publish a complete sibling file without replacing an existing target."""
    if os.name == "nt":
        staged.rename(output)
    else:
        os.link(staged, output)


def _recover_source(package: Path, identifier: str, output: Path) -> dict[str, Any]:
    """Recover a separate Markdown file without installing or rewriting the ZIP."""
    if output.suffix.lower() != ".md" or output.exists() or output.is_symlink():
        raise ValueError("Choose a new .md output file")
    if output.resolve().is_relative_to(ROOT):
        raise ValueError("Choose a recovery path outside the collection checkout")
    with _stage_beside(output, ".skill-recovery-") as scratch:
        staged = Path(scratch) / "source.md"
        report = _verify_package(package, recovery=(identifier, staged))
        _publish_file(staged, output)
    return report


def export(
    root: Path,
    identifiers: list[str] | None,
    output: Path,
    *,
    linux_cocoindex: bool = False,
    maintained: bool = False,
    library: bool = False,
    inline: bool = False,
    expect_commit: str | None = None,
) -> dict[str, Any]:
    """Export selected skills from the current committed collection revision.

    Parameters
    ----------
    root : Path
        Collection Git checkout whose committed HEAD supplies the inputs.
    identifiers : list[str] or None
        Exact IDs or None for a library of all original mirrors.
    output : Path
        New `.zip` path under an existing parent directory.
    linux_cocoindex : bool
        Include the Linux x86_64 CPU setup and search files when true.
    maintained : bool
        Export each selected ID's committed maintained package when true.
    library : bool
        Expose one discovery skill and a paged index for on-demand access.
    inline : bool
        Include the guide body in each direct maintained entrypoint.

    expect_commit : str or None
        If supplied, stop before staging unless HEAD matches the discovery result.

    Returns
    -------
    dict
        Verified archive identity and counts, including the ZIP SHA-256.

    Raises
    ------
    OSError
        If Git inputs or the ZIP output cannot be read or written.
    ValueError
        If a selection or its source identity is invalid, an archive bound is
        exceeded, or the output is unavailable.
    subprocess.SubprocessError
        If a required Git operation fails.
    """
    if output.suffix.lower() != ".zip" or output.is_symlink() or output.exists():
        raise ValueError("Choose a new .zip output file")
    revision = _resolve_package_commit(root, "HEAD")
    if expect_commit is not None and revision != expect_commit:
        raise ValueError("HEAD differs from the expected collection commit. Repeat find before exporting.")
    with _stage_beside(output, ".skill-package-") as scratch:
        package = Path(scratch) / "package.zip"
        assemble(
            root,
            revision,
            identifiers,
            package,
            linux_cocoindex=linux_cocoindex,
            maintained=maintained,
            library=library,
            inline=inline,
        )
        report = verify(package)
        _publish_file(package, output)
    return report


def build_parser() -> argparse.ArgumentParser:
    """Declare discovery, export, verification and extraction operations.

    Returns
    -------
    argparse.ArgumentParser
        Parser with the package operations and their required arguments.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    operation = parser.add_subparsers(dest="operation", required=True)
    check = operation.add_parser("preflight", help="Check skills in a Git tree without creating a ZIP")
    check.add_argument("--tree", required=True, help="Full tree ID, for example the output of git write-tree")
    selection = check.add_mutually_exclusive_group(required=True)
    selection.add_argument("--skill", action="append", help="Exact catalog ID. Repeat to select more.")
    check.add_argument("--original", action="store_true", help="Check original skills with --skill and --layout")
    selection.add_argument("--all-portable", action="store_true", help="Check all portable maintained skills together")
    check.add_argument("--layout", choices=("direct", "library"), help="Exercise the full layout without writing a ZIP")
    check.add_argument("--linux-cocoindex", action="store_true", help="Include the Linux runtime in a layout check")
    check.add_argument("--inline", action="store_true", help="Check direct entrypoints with embedded guide bodies")
    lookup = operation.add_parser("find", help="Find skill IDs, installed names and mirror findings before export")
    lookup.add_argument("--tree", help="Inspect a full Git tree ID instead of HEAD. This cannot authorize export.")
    lookup.add_argument("query", nargs="?", default="", help="Exact ID, installed name or quoted keywords")
    lookup.add_argument(
        "--also",
        action="append",
        default=[],
        metavar="QUERY",
        help="Add an independent search on the same revision (up to eight total)",
    )
    lookup.add_argument("--maintained", action="store_true", help="Only show skills with portable maintained packages")
    lookup.add_argument(
        "--task",
        action="store_true",
        help="Rank a task description using the selected revision of the skill instructions",
    )
    lookup.add_argument(
        "--explain", action="store_true", help="Count distinct --task words by match location for each visible skill"
    )
    lookup.add_argument(
        "--varied", action="store_true", help="Diversify the first nine --task results for multi-part requests"
    )
    lookup.add_argument(
        "--distinct", action="store_true", help="Group --task matches with identical SKILL.md bytes before paging"
    )
    lookup.add_argument(
        "--compact", action="store_true", help="Return one-line JSON with the selected variant, export IDs and warnings"
    )
    lookup.add_argument("--limit", type=int, default=5, help="Results per page, 1 to 25 (default 5)")
    lookup.add_argument("--offset", type=int, default=0, help="Skip this many matches")
    builder = operation.add_parser("export", help="Export selected published skills into a new ZIP")
    builder.add_argument("--expect-commit", help="Require the full collection_commit returned by find")
    builder.add_argument("--skill", action="append", help="Exact catalog skill ID. Repeat to select more.")
    builder.add_argument(
        "--library", action="store_true", help="Expose one library skill. Omit --skill to include all original mirrors."
    )
    builder.add_argument("--output", type=Path, required=True, help="New ZIP path beneath an existing directory")
    builder.add_argument(
        "--maintained", action="store_true", help="Export maintained instructions and their provenance"
    )
    builder.add_argument("--inline", action="store_true", help="Embed guide bodies in direct maintained entrypoints")
    builder.add_argument(
        "--linux-cocoindex", action="store_true", help="Include the Linux x86_64 CPU setup and search tools"
    )
    verifier = operation.add_parser("verify", help="Verify the file inventory and digests of a skill ZIP")
    verifier.add_argument("package", type=Path)
    verifier.add_argument(
        "--rebuild", action="store_true", help="Reproduce the verified manifest from its commit in this checkout"
    )
    verifier.add_argument("--installed", type=Path, help="Compare an existing installation with the verified ZIP")
    recovery = operation.add_parser("recover", help="Recover one reviewed upstream Markdown file from a maintained ZIP")
    recovery.add_argument("package", type=Path)
    recovery.add_argument("--skill", required=True, help="Exact catalog ID")
    recovery.add_argument("--output", type=Path, required=True, help="New .md file outside the collection checkout")
    extractor = operation.add_parser("extract", help="Verify a skill ZIP and install it into a new directory")
    extractor.add_argument("package", type=Path)
    extractor.add_argument(
        "--destination", type=Path, required=True, help="New installation path beneath an existing directory"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run one package operation with its normal JSON result.

    Parameters
    ----------
    argv : list[str] or None
        Command arguments without the script name. None reads the process
        argument list.

    Returns
    -------
    int
        Zero on success or one for reported operation errors. Success prints
        the operation result as JSON. Operation errors go to standard error.
        Argument parsing uses argparse's usual exit behavior.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.operation == "export" and not args.skill and (not args.library or args.maintained):
        parser.error("--skill is required unless exporting a library of all original mirrors")
    try:
        if args.operation == "find":
            result = find(
                ROOT,
                args.query,
                also=tuple(args.also),
                maintained=args.maintained,
                limit=args.limit,
                offset=args.offset,
                task=args.task,
                distinct=args.distinct,
                varied=args.varied,
                explain=args.explain,
                tree=args.tree,
            )
            if args.compact:
                print(json.dumps(_compact_lookup(result, args.maintained), separators=(",", ":")))
                return 0
        elif args.operation == "preflight":
            result = preflight(
                ROOT,
                args.tree,
                args.skill or [],
                all_portable=args.all_portable,
                layout=args.layout,
                linux_cocoindex=args.linux_cocoindex,
                inline=args.inline,
                original=args.original,
            )
        elif args.operation == "export":
            result = export(
                ROOT,
                args.skill,
                args.output,
                linux_cocoindex=args.linux_cocoindex,
                maintained=args.maintained,
                library=args.library,
                inline=args.inline,
                expect_commit=args.expect_commit,
            )
        elif args.operation == "recover":
            result = _recover_source(args.package, args.skill, args.output)
        elif args.operation == "extract":
            result = extract(args.package, args.destination)
        else:
            result = verify(args.package, rebuild_from=ROOT if args.rebuild else None, installed=args.installed)
    except subprocess.SubprocessError as error:
        # Git command arguments include the absolute checkout path.
        if isinstance(error, subprocess.CalledProcessError):
            reason = f"exited with status {error.returncode}"
        elif isinstance(error, subprocess.TimeoutExpired):
            reason = "timed out"
        else:
            reason = "failed"
        print(f"Package error: Git {reason}. Check the checkout and required revision objects.", file=sys.stderr)
        return 1
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        NotImplementedError,
        zipfile.BadZipFile,
    ) as error:
        print(f"Package error: {error}", file=sys.stderr)
        for note in getattr(error, "__notes__", ()):
            print(note, file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
