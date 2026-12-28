#!/usr/bin/env python3
"""Validate experimental overlays, original provenance, and recorded hashes."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import subprocess
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path
from typing import Any

from _catalog_publication import _writer_guard, checked_path
from _installed_search import MAX_ACTIONS_FILE
from _lib_b.frontmatter_utils import parse
from _lib_b.io_utils import read_json, write_text
from _overlay_inventory import (
    ACTION_PATH,
    MANIFEST_PATH,
    canonical_package_path,
    check_actions,
    check_procedure_names,
    committed_overlay,
    frontmatter_errors,
    has_supported_manifest_version,
    original_bytes_match,
    verified_overlay_files,
)
from _source_history import historical_entries, resolve_entry
from build_catalog import sha256_file, sha256_normalized_bytes

ROOT = Path(__file__).resolve().parents[1]


def inside(root: Path, value: Any) -> Path:
    """Resolve a canonical manifest path within the collection checkout.

    Parameters
    ----------
    root : Path
        Collection checkout containing the package.
    value : Any
        Manifest path value to validate and resolve.

    Returns
    -------
    Path
        Resolved path inside the checkout.

    Raises
    ------
    ValueError
        If the path is noncanonical or escapes the checkout.
    """
    if not isinstance(value, str) or not value or Path(value).is_absolute():
        raise ValueError("manifest paths must be nonempty relative strings")
    if value == ".." or value.startswith("../"):
        raise ValueError("manifest path escapes the repository")
    if not canonical_package_path(value):
        raise ValueError("manifest paths must use canonical relative POSIX paths")
    path = (root / value).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("manifest path escapes the repository")
    return path


def refresh_packages(manifest: Any, skill_ids: list[str], root: Path) -> dict[str, Any]:
    """Rehash declared files for the selected maintained packages.

    Parameters
    ----------
    manifest : Any
        Parsed overlay manifest containing the selected skill records.
    skill_ids : list[str]
        Exact nonempty catalog IDs to refresh. Repeated selections are processed
        once; each selected ID must identify a single manifest record.
    root : Path
        Collection checkout containing the selected packages.

    Returns
    -------
    dict[str, Any]
        Copied manifest with refreshed maintained file and entrypoint digests.

    Raises
    ------
    ValueError
        If the selection, package paths, or file declarations are invalid.
    OSError
        If a declared input cannot be read.
    """
    if not isinstance(manifest, dict) or not isinstance(manifest.get("skills"), list):
        raise ValueError("Overlay manifest must contain a skills list")
    if not isinstance(skill_ids, list) or not skill_ids:
        raise ValueError("select at least one overlay skill ID")
    if any(not isinstance(skill_id, str) or not skill_id.strip() for skill_id in skill_ids):
        raise ValueError("overlay skill IDs must be nonempty strings")
    candidate = copy.deepcopy(manifest)
    selected = set(skill_ids)
    records = [
        item
        for item in candidate["skills"]
        if isinstance(item, dict) and isinstance(item.get("skill_id"), str) and item["skill_id"] in selected
    ]
    record_ids = [item["skill_id"] for item in records]
    missing = selected - set(record_ids)
    if missing:
        raise ValueError("unknown overlay skill IDs: " + ", ".join(sorted(missing)))
    if len(record_ids) != len(set(record_ids)):
        raise ValueError("selected overlay skill IDs must identify unique manifest records")
    for item in records:
        skill_id = item["skill_id"]
        overlay = checked_path(root, item["overlay_path"])
        package = item.get("package_file_sha256")
        if not isinstance(package, dict) or "SKILL.md" not in package:
            raise ValueError(f"{skill_id}: complete package file hashes required")
        original = checked_path(root, item["original_path"])
        for name in package:
            if not canonical_package_path(name):
                raise ValueError(f"{skill_id}: invalid package hash record")
            file = checked_path(overlay, name)
            if not file.is_file():
                raise ValueError(f"{skill_id}: package input must be a regular file: {name}")
            if name != "LICENSE" and not name.startswith("provenance/") and file != original:
                package[name] = sha256_file(file)
        item["overlay_sha256"] = package["SKILL.md"]
    return candidate


def package_inventory(manifest_path: Path, skill_id: str, root: Path, *, commit: str | None = None) -> dict[str, Any]:
    """Report the byte identities of a selected committed overlay.

    Parameters
    ----------
    manifest_path : Path
        Checkout path of the manifest to read from the same Git commit.
    skill_id : str
        Exact catalog ID to report.
    root : Path
        Collection Git checkout.
    commit : str or None
        Full commit ID to replay. Defaults to the current HEAD.

    Returns
    -------
    dict[str, Any]
        Git commit, provenance and per-file raw and normalized identities.

    Raises
    ------
    ValueError
        If the path, selection, or committed package inventory is invalid.
    subprocess.SubprocessError
        If Git cannot read a required commit or blob.
    """
    from _trial_protocol import relative_path
    from _trial_transcript import strict_json
    from archive_catalog_source import git_bytes
    from package_skills import snapshot

    manifest_name = relative_path(manifest_path.absolute().relative_to(root).as_posix())
    if commit is not None and not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("A full collection commit ID is required")
    target = commit if commit is not None else "HEAD"
    revision = git_bytes(root, "rev-parse", "--verify", "--end-of-options", target + "^{commit}").decode().strip()
    if commit is not None and revision != commit:
        raise ValueError("A tag or reference cannot stand in for the collection commit")
    item = committed_overlay(strict_json(git_bytes(root, "show", f"{revision}:{manifest_name}")), skill_id)
    overlay = item["overlay_path"]
    prefix = overlay + "/"
    files = {
        path.removeprefix(prefix): {
            "recorded_normalized_sha256": item["package_file_sha256"][path.removeprefix(prefix)],
            "raw_sha256": hashlib.sha256(data).hexdigest(),
            "git_mode": mode,
            "git_blob": blob,
        }
        for path, mode, blob, data in verified_overlay_files(item, snapshot(root, revision, overlay))
    }
    return {
        "collection_commit": revision,
        "git_state": "committed",
        "manifest_path": manifest_name,
        "skill_id": skill_id,
        "overlay_path": overlay,
        "original_path": item["original_path"],
        "source_commit": item["source_commit"],
        "source_url": item["source_url"],
        "performance_status": item["performance_status"],
        "files": files,
    }


def validate(manifest: Any, catalog: list[dict[str, Any]], root: Path) -> list[str]:
    """Validate maintained packages against the catalog and retained provenance.

    Parameters
    ----------
    manifest : Any
        Decoded overlay manifest with the current package records.
    catalog : list[dict[str, Any]]
        Catalog entries identifying unique current source IDs, commit identities
        and immutable mirrors.
    root : Path
        Collection checkout for repository-relative source and package paths.

    Returns
    -------
    list[str]
        Diagnostics in manifest order. An empty list means validation passed.
    """
    errors = []
    if not isinstance(manifest, dict):
        return ["overlay manifest must be an object"]
    if not has_supported_manifest_version(manifest):
        errors.append("unsupported manifest_version")
    if not isinstance(catalog, list):
        return [*errors, "catalog must be a list of source records"]
    by_id: dict[str, dict[str, Any]] = {}
    for entry in catalog:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("id"), str)
            or not entry["id"].strip()
            or not isinstance(entry.get("commit_sha"), str)
            or not entry["commit_sha"].strip()
        ):
            return [*errors, "catalog records must have nonempty id and commit_sha strings"]
        if entry["id"] in by_id:
            return [*errors, f"duplicate catalog skill: {entry['id']}"]
        by_id[entry["id"]] = entry
    try:
        by_version = {(entry["id"], entry["commit_sha"]): entry for entry in historical_entries(root)}
    except (OSError, ValueError) as exc:
        return [*errors, f"source history: {exc}"]
    by_version.update(((entry["id"], entry["commit_sha"]), entry) for entry in catalog)
    seen = set()
    items = manifest.get("skills")
    if not isinstance(items, list) or not items:
        return [*errors, "overlay manifest must contain a nonempty skills list"]
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("skill_id"), str):
            errors.append("each overlay record must be an object with a string skill_id")
            continue
        skill_id: str = item["skill_id"]
        if skill_id in seen:
            errors.append(f"duplicate overlay: {skill_id}")
        seen.add(skill_id)
        current = by_id.get(skill_id)
        if not current:
            errors.append(f"unknown source skill: {skill_id}")
            continue
        try:
            source = by_version.get((skill_id, item.get("source_commit")))
            if source is None:
                errors.append(f"{skill_id}: source commit is absent from the catalog and source history")
                continue
            overlay = inside(root, item["overlay_path"])
            original = inside(root, item["original_path"])
            mirror = inside(root, current["mirrored_path"])
            if overlay == mirror or overlay.is_relative_to(mirror) or mirror.is_relative_to(overlay):
                errors.append(f"{skill_id}: overlay overlaps immutable source mirror")
            if not original.resolve().is_relative_to(overlay.resolve()):
                errors.append(f"{skill_id}: original provenance must be inside overlay")
            expected = source["skill_file_sha256"]
            preserved = original.read_bytes()
            if item.get("source_file_sha256") != expected or sha256_normalized_bytes(preserved) != expected:
                errors.append(f"{skill_id}: original provenance differs from locked source")
            elif not original_bytes_match(item, preserved):
                errors.append(f"{skill_id}: original provenance bytes differ from the recorded SHA-256")
            if sha256_file(mirror / "SKILL.md") != current["skill_file_sha256"]:
                errors.append(f"{skill_id}: immutable source mirror was changed")
            if item.get("source_url") != source["immutable_source_url"]:
                errors.append(f"{skill_id}: provenance URL differs from the recorded source")
            skill_file = overlay / "SKILL.md"
            if sha256_file(skill_file) != item.get("overlay_sha256"):
                errors.append(f"{skill_id}: overlay hash mismatch")
            meta, body = parse(skill_file.read_text(encoding="utf-8"))
            if not meta:
                errors.append(f"{skill_id}: missing YAML frontmatter")
                continue
            errors.extend(f"{skill_id}: {error}" for error in frontmatter_errors(meta, overlay.name))
            if meta.get("license") != item.get("license") or not (overlay / "LICENSE").is_file():
                errors.append(f"{skill_id}: missing or inconsistent license notice")
            elif sha256_file(overlay / "LICENSE") != item.get("license_file_sha256"):
                errors.append(f"{skill_id}: license notice hash mismatch")
            package_files = item.get("package_file_sha256")
            if not isinstance(package_files, dict) or not package_files:
                errors.append(f"{skill_id}: complete package file hashes required")
            else:
                actual_files = {}
                for file in overlay.rglob("*"):
                    if file.is_symlink() or not file.resolve().is_relative_to(overlay.resolve()):
                        errors.append(f"{skill_id}: linked or escaping package input")
                    elif file.is_file():
                        actual_files[file.relative_to(overlay).as_posix()] = sha256_file(file)
                for name, digest in package_files.items():
                    if (
                        not canonical_package_path(name)
                        or not isinstance(digest, str)
                        or not re.fullmatch(r"[0-9a-f]{64}", digest)
                    ):
                        errors.append(f"{skill_id}: invalid package hash record")
                if actual_files != package_files:
                    errors.append(f"{skill_id}: package file coverage or hash mismatch")
                if ACTION_PATH in actual_files:
                    with (overlay / ACTION_PATH).open("rb") as stream:
                        labels = check_actions(stream.read(MAX_ACTIONS_FILE + 1))
                    check_procedure_names(labels, body)
            if item.get("performance_status") != "unbenchmarked":
                errors.append(f"{skill_id}: performance claims require the separate agent-trial evidence system")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            errors.append(f"{skill_id}: {exc}")
    return errors


def _compare_original(
    manifest: dict[str, Any], catalog: list[dict[str, Any]], skill_id: str, filename: str, blob: str
) -> dict[str, Any]:
    """Compare a validated overlay with caller-supplied bytes from its pinned Git blob."""
    item = committed_overlay(manifest, skill_id)
    current = next(entry for entry in catalog if entry["id"] == skill_id)
    source, historical = resolve_entry(ROOT, current, skill_id, item["source_commit"])
    upstream = Path(filename)
    if not upstream.is_file() or upstream.is_symlink():
        raise ValueError("Supply a regular upstream file")
    with upstream.open("rb") as stream:
        raw = stream.read(1024**2 + 1)
    if not 0 < len(raw) <= 1024**2:
        raise ValueError("Upstream skill must contain 1 to 1048576 bytes")
    identity = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw, usedforsecurity=False).hexdigest()
    if identity != blob:
        raise ValueError("Upstream bytes differ from the supplied Git blob ID")
    policy = source.get("credential_policy_version", 1)
    transformed = sha256_normalized_bytes(raw, credential_policy=policy)
    if transformed != source["skill_file_sha256"]:
        raise ValueError("Upstream bytes do not reproduce the pinned catalog digest")
    preserved = inside(ROOT, item["original_path"]).read_bytes()
    if not original_bytes_match(item, preserved):
        raise ValueError("Original provenance changed during comparison")
    saved = hashlib.sha256(preserved).hexdigest()
    if raw != preserved and transformed != saved:
        raise ValueError("Preserved bytes match neither the upstream blob nor the catalog transformation")
    return {
        "skill_id": skill_id,
        "source_url": source["immutable_source_url"],
        "source_commit": source["commit_sha"],
        "historical": historical,
        "credential_policy_version": policy,
        "upstream_blob": identity,
        "upstream_sha256": hashlib.sha256(raw).hexdigest(),
        "catalog_sha256": transformed,
        "preserved_sha256": saved,
        "comparison": "exact" if raw == preserved else "catalog_transform",
    }


def build_parser() -> argparse.ArgumentParser:
    """Declare the maintained package inspection and refresh options.

    Returns
    -------
    argparse.ArgumentParser
        Parser with distinct package inspection and refresh modes.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=ROOT / MANIFEST_PATH)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--compare-original",
        nargs=3,
        metavar=("SKILL_ID", "UPSTREAM_FILE", "GIT_BLOB"),
        help="Check a preserved original against an independently obtained pinned source file and its Git blob ID.",
    )
    mode.add_argument(
        "--refresh-package",
        action="append",
        metavar="SKILL_ID",
        help="Refresh declared maintained file hashes for an exact catalog skill ID. Repeat to select more.",
    )
    mode.add_argument(
        "--package-inventory",
        metavar="SKILL_ID",
        help="Report the committed inventory and provenance of an exact overlay skill ID as JSON.",
    )
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Validate, refresh, or inspect maintained packages.

    Parameters
    ----------
    argv : list[str] or None
        CLI arguments, defaulting to the process arguments.

    Returns
    -------
    int
        Zero for success or one when input or validation errors are reported.

    Raises
    ------
    SystemExit
        If argument parsing exits on invalid usage or help.
    """
    args = build_parser().parse_args(argv)
    try:
        if args.package_inventory is not None:
            result = package_inventory(args.manifest, args.package_inventory, ROOT)
            print(json.dumps({"errors": [], **result}, indent=2, sort_keys=True))
            return 0
        manifest_path = args.manifest
        guard: AbstractContextManager[None] = nullcontext()
        if args.refresh_package is not None:
            manifest_path = manifest_path.resolve()
            staging = checked_path(manifest_path.parent, f".venv/{manifest_path.name}.refresh")
            staging.mkdir(parents=True, exist_ok=True)
            guard = _writer_guard(staging)
        with guard:
            manifest = read_json(manifest_path)
            candidate = (
                manifest if args.refresh_package is None else refresh_packages(manifest, args.refresh_package, ROOT)
            )
            catalog = read_json(ROOT / "data/skills_catalog.json")
            errors = validate(candidate, catalog, ROOT)
            if args.compare_original is not None and not errors:
                report = _compare_original(candidate, catalog, *args.compare_original)
                print(json.dumps({"errors": [], **report}, indent=2, sort_keys=True))
                return 0
            if args.refresh_package is not None and not errors and candidate != manifest:
                # Preserve the manifest's declaration order, including untouched packages.
                write_text(manifest_path, json.dumps(candidate, indent=2, ensure_ascii=False) + "\n")
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        errors = [str(exc)]
    if args.compare_original is not None and not args.json:
        print(f"Original comparison failed. {errors[0]}")
        return 1
    if args.package_inventory is not None and not args.json:
        print(f"Overlay package inventory failed. {errors[0]}")
        return 1
    print(
        json.dumps({"errors": errors}, indent=2) if args.json else f"Improved overlay validation: {len(errors)} errors"
    )
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
